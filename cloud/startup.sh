#!/bin/bash
# Startup script of a one-shot url2vec training VM, set by cloud/queue.sh (also works on a plain test VM).
# Reads its settings from instance metadata, runs one training command (or a job script), saves results/ and the
# trained models/ to the bucket and deletes the VM (flex-start VMs are billed until deleted and can't be stopped).
#
# Metadata keys (queue.sh sets them):
#   url2vec-bucket    gs://... holding url2vec_bundle.tar.gz (and url2vec_results.tar.gz from earlier steps)
#   url2vec-out       gs://... folder for the log and partial results while training
#   url2vec-results   gs://... path of the results tarball written at the end
#   url2vec-args      arguments for `python -m url2vec.archive.pairwise.train` (with url2vec-job: arguments of the job script)
#   url2vec-job       a job script of the bundle (ex. url2vec/archive/pairwise/configs/jobs/xsmall_scored.sh), run with bash instead of
#                     url2vec.archive.pairwise.train, for steps of several commands; it finds the Python of the VM in $PY and
#                     the bucket in $BUCKET
#   url2vec-mig       managed instance group name (empty: a standalone VM)
#   url2vec-regions   regions where the same step waits (space-separated); this VM cancels their requests
set -u
export HOME=/root
MD=http://metadata.google.internal/computeMetadata/v1/instance
md() { curl -sf -H "Metadata-Flavor: Google" "$MD/$1"; }
NAME=$(md name)
ZONE=$(md zone | awk -F/ '{print $NF}')
REGION=${ZONE%-*}
BUCKET=$(md attributes/url2vec-bucket)
OUT=$(md attributes/url2vec-out)
RESULTS=$(md attributes/url2vec-results)
ARGS=$(md attributes/url2vec-args)
JOB=$(md attributes/url2vec-job || true)
MIG=$(md attributes/url2vec-mig || true)
SIBLINGS=$(md attributes/url2vec-regions || true)
WORK=/opt/url2vec
LOG=/var/log/url2vec.log

delete_self() {
  if [ -n "$MIG" ]; then
    gcloud compute instance-groups managed delete-instances "$MIG" --instances="$NAME" --region="$REGION" --quiet
  else
    gcloud compute instances delete "$NAME" --zone="$ZONE" --quiet
  fi
}

# runs once: flex-start VMs are never restarted, but a test VM could be
[ -f /opt/url2vec.started ] && exit 0
touch /opt/url2vec.started
# output goes to the log file only: Google's script runner reads it line by line and, at a line over 64 KB (tqdm's
# progress bars rewrite one line with \r, so after a few minutes of training), closes the pipe, which froze training
echo "url2vec: output in $LOG, uploaded to $OUT/train.log"
exec >>"$LOG" 2>&1
if [ -n "$JOB" ]; then COMMAND="bash $JOB $ARGS"; else COMMAND="python -m url2vec.archive.pairwise.train $ARGS"; fi
echo "=== $(date -u) $NAME in $ZONE: $COMMAND"

# the step already ran in another region (its request was not cancelled in time): stop without touching its log
if gcloud storage cat "$OUT/exit_code" >/dev/null 2>&1; then
  echo "=== already finished in another region, deleting this VM"
  delete_self
  exit 0
fi
# this VM runs the step: cancel the requests still waiting for it in the other regions
for r in $SIBLINGS; do
  [ "$r" = "$REGION" ] && continue
  for q in $(gcloud compute instance-groups managed resize-requests list "$MIG" --region "$r" \
      --filter='state=ACCEPTED' --format='value(name)' 2>/dev/null); do
    gcloud compute instance-groups managed resize-requests cancel "$MIG" --region "$r" --resize-requests="$q" --quiet \
      && echo "cancelled the request $q in $r"
  done
done

sync_out() {
  gcloud storage cp "$LOG" "$OUT/train.log" --quiet >/dev/null 2>&1
  [ -d "$WORK/results" ] && gcloud storage rsync -r "$WORK/results" "$OUT/results_partial" --quiet >/dev/null 2>&1
}

finish() {
  status=$?
  echo "=== $(date -u) finished with exit code $status"
  if [ -d "$WORK/results" ]; then
    (cd "$WORK" && tar czf url2vec_results.tar.gz results && gcloud storage cp url2vec_results.tar.gz "$RESULTS")
  fi
  # the trained models, one folder per run (cloud/queue.sh models RUN downloads one)
  if [ -d "$WORK/models" ]; then
    gcloud storage rsync -r "$WORK/models" "$BUCKET/models" --quiet && echo "models uploaded to $BUCKET/models"
  fi
  echo "$status" > /tmp/exit_code && gcloud storage cp /tmp/exit_code "$OUT/exit_code" --quiet
  sync_out
  sleep 5
  delete_self
}
trap finish EXIT

# upload the log and finished runs every 5 minutes, so progress is visible and survives a crash
( while true; do sleep 300; sync_out; done ) &

nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv || echo "(no GPU)"

mkdir -p "$WORK" && cd "$WORK" || exit 1
gcloud storage cp "$BUCKET/url2vec_bundle.tar.gz" . && tar xzf url2vec_bundle.tar.gz || exit 1
# results of earlier steps, so finished runs are skipped and the summary keeps them
if gcloud storage cp "$BUCKET/url2vec_results.tar.gz" . 2>/dev/null; then tar xzf url2vec_results.tar.gz; fi

curl -LsSf https://astral.sh/uv/install.sh | sh || exit 1
export PATH="$HOME/.local/bin:$PATH"
uv venv --python 3.11 .venv || exit 1
uv pip install --python .venv torch -r requirements.txt || exit 1
.venv/bin/python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"

sync_out
if [ -n "$JOB" ]; then
  eval "PY=.venv/bin/python BUCKET=$BUCKET bash $JOB $ARGS"
else
  eval ".venv/bin/python -m url2vec.archive.pairwise.train $ARGS"
fi
