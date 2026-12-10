#!/bin/bash
# Queue an experiment step on a Compute Engine L4 GPU: the request waits in Google's queue (Dynamic Workload
# Scheduler, flex-start) until an L4 is free, then a VM runs the step with cloud/startup.sh, saves results/ to the
# bucket and deletes itself. Why and how: 02_model_finetuning.ipynb, *Queued runs on Compute Engine*.
#
#   cloud/queue.sh setup                      once: permissions of the VM's service account
#   cloud/queue.sh bundle                     upload code, configs and data/processed (after they change)
#   cloud/queue.sh submit CONFIG [ARGS...]    queue `python -m url2vec.archive.pairwise.train --config CONFIG <GPU settings> ARGS`
#   cloud/queue.sh submit JOB.sh [ARGS...]    queue a job script of several commands (ex. url2vec/archive/pairwise/configs/jobs/; it sets its own
#                                             GPU settings), run as `bash JOB.sh ARGS`
#   cloud/queue.sh status [NAME]              queued requests, VMs and training progress
#   cloud/queue.sh log NAME                   end of the training log (the whole log: --all)
#   cloud/queue.sh download                   get url2vec_results.tar.gz, unpack it and rebuild results/summary.csv
#   cloud/queue.sh models RUN [RUN...]        download trained models into models/ (the VM uploads every model it trained)
#   cloud/queue.sh delete NAME                cancel requests / stop a VM and remove its groups and templates
#
# NAME is the config's or job's file name (url2vec/archive/pairwise/configs/steps/2_finetune.yaml -> 2_finetune) unless URL2VEC_NAME is set at submit
# (ex. to queue one config twice with different --set values).
# A step waits in every region of URL2VEC_REGIONS at once; the first VM to start cancels the other requests.
# Submitting a step that is already waiting adds the new regions and updates the waiting ones in place.
# Settings come from the environment: URL2VEC_PROJECT (default: gcloud's project), URL2VEC_BUCKET, URL2VEC_REGIONS
# (space-separated), URL2VEC_MACHINE, URL2VEC_MAX_RUN, URL2VEC_IMAGE_FAMILY.
# The trainer is the archived one-pair model's (url2vec.archive.pairwise.train, archived 4 November 2026) until the
# candidate-comparison model has its own (02_model_finetuning.ipynb).
set -euo pipefail

PROJECT=${URL2VEC_PROJECT:-$(gcloud config get-value project 2>/dev/null)}
BUCKET=${URL2VEC_BUCKET:-gs://small-test}
REGIONS=${URL2VEC_REGIONS:-us-central1 us-east1 us-west1}   # each needs preemptible L4 quota (PREEMPTIBLE_NVIDIA_L4_GPUS)
MACHINE=${URL2VEC_MACHINE:-g2-standard-4}   # one NVIDIA L4; keep one GPU type for every step (precision is fingerprinted)
MAX_RUN=${URL2VEC_MAX_RUN:-16h}             # the VM is deleted after this whatever happens (at most 7 days)
IMAGE_FAMILY=${URL2VEC_IMAGE_FAMILY:-common-cu129-ubuntu-2204-nvidia-580}   # Deep Learning VM image with the NVIDIA driver
GPU_ARGS=(--set batch_size=32 --set grad_accum=1 --set max_train_samples=null)
RESULTS=$BUCKET/url2vec_results.tar.gz
ROLE=url2vecSelfDelete
ROOT=$(cd "$(dirname "$0")/.." && pwd)
# every built dataset (data/processed and variants such as data/processed_fit), what candidate scoring reads (the
# site's links and pages and the review of the mined mislinks, url2vec.candidates), and the candidate lists of the
# comparison model (data/candidates)
BUNDLE_PARTS=(url2vec configs requirements.txt $(cd "$ROOT" && ls -d data/processed* data/candidates data/*_links.csv \
              data/*_pages.csv) data/mined/real_mislink_review.csv)

g() { gcloud --project "$PROJECT" --quiet "$@"; }
die() { echo "error: $*" >&2; exit 1; }
quiet() { local out; out=$("$@" 2>&1) || { echo "$out" >&2; return 1; }; }   # shows the output only on failure
service_account() { echo "$(g projects describe "$PROJECT" --format='value(projectNumber)')-compute@developer.gserviceaccount.com"; }

# group (MIG) name: url2vec-<config name>, lowercase with dashes; one group of that name per region
group_of() {
  local n=${1%.yaml}
  n=${n%.sh}
  n=$(basename "$n")
  n=${n#url2vec-}
  echo "url2vec-$(echo "$n" | tr '[:upper:]_' '[:lower:]-')"
}
out_of() { echo "$BUCKET/runs/${1#url2vec-}"; }
group_regions() { g compute instance-groups managed list --filter="name=$1" --format='value(region.basename())' 2>/dev/null; }
group_vms() { g compute instances list --filter="name~^$1-[a-z0-9]{4}\$" --format='value(name,zone.basename(),status)' 2>/dev/null; }
waiting_requests() {   # GROUP REGION
  g compute instance-groups managed resize-requests list "$1" --region "$2" \
    --filter='state=ACCEPTED OR state=CREATING' --format='value(name)' 2>/dev/null || true
}

cmd_setup() {
  local sa; sa=$(service_account)
  echo "service account: $sa"
  # read the bundle and write results and logs, in this bucket only
  g storage buckets add-iam-policy-binding "$BUCKET" --member="serviceAccount:$sa" \
    --role=roles/storage.objectAdmin --format='value(etag)' >/dev/null
  # delete its own VM (and disk) when training ends, so the GPU stops billing, and cancel the other regions' requests
  local perms=compute.instances.get,compute.instances.delete,compute.disks.delete,compute.instanceGroupManagers.get
  perms=$perms,compute.instanceGroupManagers.update,compute.zoneOperations.get,compute.regionOperations.get
  if g iam roles describe "$ROLE" --project "$PROJECT" >/dev/null 2>&1; then
    g iam roles update "$ROLE" --project "$PROJECT" --permissions="$perms" --format='value(name)' >/dev/null
  else
    g iam roles create "$ROLE" --project "$PROJECT" --title="url2vec VM self-delete" --stage=GA \
      --description="Lets a training VM delete itself (and its disk) when done" --permissions="$perms" \
      --format='value(name)' >/dev/null
  fi
  g projects add-iam-policy-binding "$PROJECT" --member="serviceAccount:$sa" \
    --role="projects/$PROJECT/roles/$ROLE" --condition=None --format='value(etag)' >/dev/null
  echo "done: $sa can use $BUCKET and delete its own VM"
}

cmd_bundle() {
  cd "$ROOT"
  COPYFILE_DISABLE=1 tar czf url2vec_bundle.tar.gz --uid 0 --gid 0 --uname "" --gname "" \
    --exclude __pycache__ --exclude .DS_Store "${BUNDLE_PARTS[@]}"
  g storage cp url2vec_bundle.tar.gz "$BUCKET/url2vec_bundle.tar.gz"
}

# refuses to queue code that differs from the local files: a GPU run on an old bundle is wasted
check_bundle() {
  cd "$ROOT"
  [ -f url2vec_bundle.tar.gz ] || die "no url2vec_bundle.tar.gz: run 'cloud/queue.sh bundle'"
  local newer
  newer=$(find "${BUNDLE_PARTS[@]}" -newer url2vec_bundle.tar.gz -type f -not -path '*__pycache__*' -not -name .DS_Store)
  [ -z "$newer" ] || die "changed since the last bundle (run 'cloud/queue.sh bundle'):"$'\n'"$newer"
  local here there
  here=$(g storage hash url2vec_bundle.tar.gz --skip-crc32c --format='value(md5_hash)')
  there=$(g storage hash "$BUCKET/url2vec_bundle.tar.gz" --skip-crc32c --format='value(md5_hash)' 2>/dev/null || true)
  [ "$here" = "$there" ] || die "the bucket's bundle differs from the local one: run 'cloud/queue.sh bundle'"
}

cmd_submit() {
  [ $# -ge 1 ] || die "usage: cloud/queue.sh submit CONFIG [ARGS...]"
  local config=$1; shift
  [ -f "$ROOT/$config" ] || die "no such config: $config (give it relative to the repository root)"
  check_bundle
  local group; group=$(group_of "${URL2VEC_NAME:-$config}")
  [ -z "$(group_vms "$group")" ] || die "$group already has a VM ('cloud/queue.sh status')"
  local region waiting=""
  for region in $(group_regions "$group"); do
    [ -n "$(waiting_requests "$group" "$region")" ] && waiting="$waiting $region"
  done
  # a new submission: the previous run's exit code would make the VMs think the step is already done
  [ -z "$waiting" ] && g storage rm "$(out_of "$group")/exit_code" >/dev/null 2>&1 || true

  local stamp args_file regions_file sa job="" command
  stamp=$(date +%Y%m%d-%H%M%S)
  sa=$(service_account)
  args_file=$(mktemp); regions_file=$(mktemp)
  if [[ "$config" == *.sh ]]; then
    job=$config
    [ $# -eq 0 ] || printf '%q ' "$@" > "$args_file"   # no arguments: an empty file, not one empty argument
    command="bash $job $(cat "$args_file")"
  else
    printf '%q ' --config "$config" "${GPU_ARGS[@]}" "$@" > "$args_file"
    command="python -m url2vec.archive.pairwise.train $(cat "$args_file")"
  fi
  echo "$REGIONS" > "$regions_file"
  echo "queueing $group ($MACHINE, at most $MAX_RUN): $command"

  for region in $REGIONS; do
    local template="$group-$stamp" template_url
    template_url="projects/$PROJECT/regions/$region/instanceTemplates/$template"
    quiet g compute instance-templates create "$template" --instance-template-region="$region" \
      --machine-type="$MACHINE" \
      --provisioning-model=FLEX_START --max-run-duration="$MAX_RUN" --instance-termination-action=DELETE \
      --maintenance-policy=TERMINATE --reservation-affinity=none \
      --image-project=deeplearning-platform-release --image-family="$IMAGE_FAMILY" \
      --boot-disk-size=100GB --boot-disk-type=pd-balanced --network=default \
      --service-account="$sa" --scopes=cloud-platform --labels=purpose=url2vec-train \
      --metadata-from-file=startup-script="$ROOT/cloud/startup.sh",url2vec-args="$args_file",url2vec-regions="$regions_file" \
      --metadata=url2vec-bucket="$BUCKET",url2vec-out="$(out_of "$group")",url2vec-results="$RESULTS",url2vec-mig="$group",url2vec-job="$job" \
      --format='value(name)' || die "could not create the template in $region"
    if [[ " $waiting " == *" $region "* ]]; then
      # already waiting here: keep the request (and its place in the queue), its VM will use the new template
      quiet g compute instance-groups managed set-instance-template "$group" --region "$region" --template="$template_url" \
        --format='value(name)' || die "could not update $group in $region"
      echo "  $region: already waiting, updated in place"
      continue
    fi
    if [ -n "$(group_regions "$group" | grep -x "$region" || true)" ]; then
      quiet g compute instance-groups managed set-instance-template "$group" --region "$region" --template="$template_url" \
        --format='value(name)' || die "could not update $group in $region"
    else
      local zones
      zones=$(g compute accelerator-types list --filter="name=nvidia-l4 AND zone~/$region-[a-z]$" \
        --format='value(zone.basename())' 2>/dev/null | sort -u | paste -sd, -)
      [ -n "$zones" ] || die "no zone of $region offers L4 GPUs"
      quiet g compute instance-groups managed create "$group" --region "$region" --zones="$zones" --size=0 \
        --template="$template_url" --target-distribution-shape=any-single-zone --instance-redistribution-type=none \
        --default-action-on-vm-failure=do_nothing --format='value(name)' || die "could not create $group in $region"
    fi
    quiet g compute instance-groups managed resize-requests create "$group" --region "$region" \
      --resize-request="r-$stamp" --resize-by=1 --format='value(name)' || die "could not queue $group in $region"
    echo "  $region: queued"
  done
  rm -f "$args_file" "$regions_file"
  echo "log: $(out_of "$group")/train.log; check with 'cloud/queue.sh status'"
  echo "while it waits, don't start other GPU VMs or Colab runtimes: the project's GPU quota may allow only one"
}

progress() {
  g storage cat "$(out_of "$1")/train.log" 2>/dev/null | tr '\r' '\n' \
    | grep -E '^== |^=== |it/s\]|s/it\]' | tail -n 2 || true
}

cmd_status() {
  local groups
  if [ $# -ge 1 ]; then groups=$(group_of "$1")
  else groups=$(g compute instance-groups managed list --filter="name~^url2vec-" --format='value(name)' 2>/dev/null | sort -u); fi
  [ -n "$groups" ] || { echo "nothing queued"; return; }
  local group region
  for group in $groups; do
    echo "== $group"
    for region in $(group_regions "$group"); do
      g compute instance-groups managed resize-requests list "$group" --region "$region" \
        --sort-by=~creationTimestamp --limit=1 --format='value(name,state)' 2>/dev/null \
        | sed "s/^/  $region request /"
    done
    group_vms "$group" | sed 's/^/  vm      /'
    if g storage cat "$(out_of "$group")/exit_code" >/dev/null 2>&1; then
      echo "  finished with exit code $(g storage cat "$(out_of "$group")/exit_code")"
    fi
    progress "$group" | sed 's/^/  log     /'
  done
}

cmd_log() {
  [ $# -ge 1 ] || die "usage: cloud/queue.sh log NAME [--all]"
  local log; log=$(out_of "$(group_of "$1")")/train.log
  if [ "${2:-}" = --all ]; then g storage cat "$log"
  else g storage cat "$log" | tr '\r' '\n' | grep -vE '^ \+ |^ Downloaded ' | tail -n 40; fi
}

cmd_download() {
  cd "$ROOT"
  g storage cp "$RESULTS" url2vec_results.tar.gz
  tar xzf url2vec_results.tar.gz
  local python=python3; [ -x .venv/bin/python ] && python=.venv/bin/python
  "$python" -c "from url2vec.archive.pairwise.train import rebuild_summary; rebuild_summary()"
  echo "results/ updated from $RESULTS"
}

cmd_models() {
  [ $# -ge 1 ] || die "usage: cloud/queue.sh models RUN [RUN...]   (runs in the bucket: gcloud storage ls $BUCKET/models/)"
  cd "$ROOT"
  local run
  for run in "$@"; do
    mkdir -p "models/$run"
    g storage rsync -r "$BUCKET/models/$run" "models/$run"
    echo "models/$run updated from $BUCKET/models/$run"
  done
}

cmd_delete() {
  [ $# -ge 1 ] || die "usage: cloud/queue.sh delete NAME"
  local group region request template; group=$(group_of "$1")
  for region in $(group_regions "$group"); do
    for request in $(waiting_requests "$group" "$region"); do
      g compute instance-groups managed resize-requests cancel "$group" --region "$region" --resize-requests="$request"
    done
    # deleting the group deletes its VM; results already in the bucket are kept
    g compute instance-groups managed delete "$group" --region "$region"
  done
  for region in $REGIONS; do
    for template in $(g compute instance-templates list --regions="$region" \
        --filter="name~^$group-[0-9]{8}-[0-9]{6}\$" --format='value(name)' 2>/dev/null); do
      g compute instance-templates delete "$template" --region="$region"
    done
  done
  echo "deleted $group"
}

[ -n "$PROJECT" ] || die "no project: set URL2VEC_PROJECT or run 'gcloud config set project ...'"
command=${1:-}; shift || true
case "$command" in
  setup) cmd_setup "$@" ;;
  bundle) cmd_bundle "$@" ;;
  submit) cmd_submit "$@" ;;
  status) cmd_status "$@" ;;
  log) cmd_log "$@" ;;
  download) cmd_download "$@" ;;
  models) cmd_models "$@" ;;
  delete) cmd_delete "$@" ;;
  *) awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; exit 1 ;;
esac
