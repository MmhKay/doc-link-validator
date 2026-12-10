# Re-reading the 38 `preference` rows of the review under the new rule

Rule (2 December 2026): a mislink is a link whose target is not the best-fitting page or section for its anchor
and context among the pages that existed when it was written: it misleads the reader, or a clearly better page
existed. Who or what wrote the link does not matter. Changes made for style, site convention or policy are not
mistakes (the old target was fine); changes because the docs or the product changed are `content_update`.

These 38 were labelled `preference` in the original review (19 validation, 19 test). Replace the `?` after
**verdict:** with `mistake`, `preference` (style, convention or policy; the old target was fine), `content_update`
or `unsure`. One pass. Shuffled (seed 20261202); the number in brackets is the row id in
`data/mined/real_mislink_review.csv`. Each entry shows the page the link is on (its path and a link to it).

## 1. mdn [id 47]
Page: *typeof*, section *Description*
Source page: `/en-us/docs/web/javascript/reference/operators/typeof` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/operators/typeof); path at the time of the fix, may redirect)

> **Boolean**

- **OLD:** Boolean  `/en-us/docs/glossary/boolean`
  > In computer science, a Boolean is a logical data type that can have only the values true or false .
- **NEW:** Boolean  `/en-us/docs/web/javascript/reference/global_objects/boolean`
  > The Boolean object represents a truth value: true or false .
- Commit c336f1baed (2023-02-18): "Fix some broken link flaws (#24555)"

**verdict:** mistake

## 2. mdn [id 38]
Page: *for...of*, section *Difference between for...of and for...in*
Source page: `/en-us/docs/web/javascript/reference/statements/for...of` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/statements/for...of); path at the time of the fix, may redirect)

> The for...of statement iterates over values that the **iterable object** defines to be iterated over.

- **OLD:** Iterators and generators → section *Iterables*  `/en-us/docs/web/javascript/guide/iterators_and_generators#iterables`
  > Iterators and Generators bring the concept of iteration directly into the core language and provide a mechanism for customizing the behavior of for...of loops.
- **NEW:** Iteration protocols → section *The iterable protocol*  `/en-us/docs/web/javascript/reference/iteration_protocols#the_iterable_protocol`
  > Iteration protocols aren't new built-ins or syntax, but protocols . These protocols can be implemented by any object by following some conventions.
- Commit f0648d85c8 (2022-08-25): "Improve for...of description (#19901)"

**verdict:** mistake, the context is a general desciption not a sepcific use case so it should lead to a glossary or reference rather than a guide or tutorial

## 3. gitlab [id 139]
Page: *Pipeline secret detection*, section *Coverage*
Source page: `/user/application_security/secret_detection/pipeline` ([open](https://docs.gitlab.com/user/application_security/secret_detection/pipeline); path at the time of the fix, may redirect)

> To scan all commits from the branch divergence point every time, enable **merge request pipelines**.

- **OLD:** Security configuration → section *Use security scanning tools with merge request pipelines*  `/user/application_security/detect/security_configuration#use-security-scanning-tools-with-merge-request-pipelines`
  > Configuration, testing, compliance, scanning, and enablement.
- **NEW:** Merge request pipelines  `/ci/pipelines/merge_request_pipelines`
  > Learn how to use merge request pipelines in GitLab CI/CD to test changes efficiently, run targeted jobs, and improve code quality before merging.
- Commit 123e2702e3 (2026-06-09): "Update pipeline SD branch coverage"

**verdict:** mistake

## 4. kubernetes [id 10]
Page: *Storage Capacity*, section *Scheduling*
Source page: `/docs/concepts/storage/storage-capacity` ([open](https://kubernetes.io/docs/concepts/storage/storage-capacity); path at the time of the fix, may redirect)

> For **CSI ephemeral volumes**, scheduling always happens without considering storage capacity. This is based on the assumption that this volume type is only used by special CSI drivers which are local to a node and do not need significant resources …

- **OLD:** Volumes → section *csi*  `/docs/concepts/storage/volumes#csi`
  > On-disk files in a container are ephemeral, which presents some problems for non-trivial applications when running in containers. One problem is the loss of files when a container crashes. The kubelet restarts the contai…
- **NEW:** Ephemeral Volumes → section *CSI ephemeral volumes*  `/docs/concepts/storage/ephemeral-volumes#csi-ephemeral-volumes`
  > This document describes ephemeral volumes in Kubernetes. Familiarity with volumes is suggested, in particular PersistentVolumeClaim and PersistentVolume.
- Commit fe1d65ba61 (2022-09-05): "Update content/en/docs/concepts/storage/storage-capacity.md"

**verdict:** mistake

## 5. docker [id 144]
Page: *Builder settings*, section *Build cache space*
Source page: `/manuals/build-cloud/builder-settings` ([open](https://docs.docker.com/manuals/build-cloud/builder-settings); path at the time of the fix, may redirect)

> To get more Build cache space, **upgrade your subscription**.

- **OLD:** Change your subscription  `/manuals/subscription/change`
  > Learn how to change your Docker subscription
- **NEW:** Scale your subscription  `/manuals/subscription/scale`
  > Learn how to scale your Docker subscription
- Commit c959344ff0 (2025-06-17): "Merge pull request #22849 from sarahsanders-docker/build-storage"

**verdict:** mistake

## 6. mdn [id 93]
Page: *Set() constructor*, section *Parameters*
Source page: `/en-us/docs/web/javascript/reference/global_objects/set/set` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/global_objects/set/set); path at the time of the fix, may redirect)

> : If an **iterable object** is passed, all of its elements will be added to the new Set.

- **OLD:** for...of  `/en-us/docs/web/javascript/reference/statements/for...of`
  > The for...of statement executes a loop that operates on a sequence of values sourced from an iterable object . Iterable objects include instances of built-ins such as Array, String, TypedArray, Map, Set, NodeList (and ot…
- **NEW:** Iteration protocols  `/en-us/docs/web/javascript/reference/iteration_protocols`
  > Iteration protocols aren't new built-ins or syntax, but protocols . These protocols can be implemented by any object by following some conventions.
- Commit 1d905454be (2025-09-13): "Mention `new Set()` accepts `undefined` (#41106)"

**verdict:** mistake

## 7. mdn [id 84]
Page: *color-scheme* (top of the page)
Source page: `/en-us/docs/web/css/color-scheme` ([open](https://developer.mozilla.org/en-us/docs/web/css/color-scheme); path at the time of the fix, may redirect)

> …" and "dark", or "day mode" and "night mode". When a user selects one of these color schemes, the operating system makes adjustments to the user interface. This includes form controls, scrollbars, and the used values of **CSS system colors**.

- **OLD:** CSS colors  `/en-us/docs/web/css/css_colors`
  > The CSS colors module defines colors, color types, color blending, opacity, and how you can apply these colors and effects to HTML content.
- **NEW:** <system-color>  `/en-us/docs/web/css/system-color`
  > The <system-color> CSS data type usually reflects the default color choices used for the different parts of a web page.
- Commit d37a7b2767 (2024-10-07): "fix: replace link (#36239)"

**verdict:** mistake

## 8. kubernetes [id 11]
Page: *Kubernetes 1.26: Windows HostProcess Containers Are Going Stable*, section *How do I use it?*
Source page: `/blog/2022/12/12/host-process-containers-stable` ([open](https://kubernetes.io/blog/2022/12/12/host-process-containers-stable); path at the time of the fix, may redirect)

> HostProcess containers can be run from within a **HostProcess Pod**. With the feature enabled on Kubernetes version 1.22, a containerd container runtime of 1.7 or higher, and the latest version of hcsshim, deploying a pod spec with the correct HostProcess configuration will enable you t…

- **OLD:** Create a Windows HostProcess Pod  `/docs/tasks/configure-pod-container/create-hostprocess-pod`
  > Windows HostProcess containers enable you to run containerized workloads on a Windows host. These containers operate as normal processes but have access to the host network namespace, storage, and devices when given the …
- **NEW:** Pods → section *Privileged mode for containers*  `/docs/concepts/workloads/pods#privileged-mode-for-containers`
  > Pods are the smallest deployable units of computing that you can create and manage in Kubernetes.
- Commit a42cbf3a70 (2022-12-05): "Apply suggestions from code review"

**verdict:** preference, the old target (Create a Windows HostProcess Pod) fits the anchor exactly; a reviewer chose a conceptual section  
(was: unsure; revised 2 December 2026 after a second reading)

## 9. mdn [id 54]
Page: *What went wrong? Troubleshooting JavaScript*, section *Syntax errors round two*
Source page: `/en-us/docs/learn/javascript/first_steps/what_went_wrong` ([open](https://developer.mozilla.org/en-us/docs/learn/javascript/first_steps/what_went_wrong); path at the time of the fix, may redirect)

> Note: **Null** is a special value that means "nothing", or "no value". So lowOrHi has been declared and initialized, but not with any meaningful value — it has no type or value.

- **OLD:** Null  `/en-us/docs/glossary/null`
  > In computer science, a null value represents a reference that points, generally intentionally, to a nonexistent or invalid object or address. The meaning of a null reference varies among language implementations.
- **NEW:** null  `/en-us/docs/web/javascript/reference/operators/null`
  > The null value represents the intentional absence of any object value. It is one of JavaScript's primitive values and is treated as falsy for boolean operations.
- Commit 0ee4434431 (2023-03-23): "Fix 23891: clarify that error messages are browser-specific (#25583)"

**verdict:** mistake

## 10. kubernetes [id 18]
Page: *Kubernetes Configuration Best Practices*, section *Avoid hostPort and hostNetwork unless absolutely necessary*
Source page: `/blog/2025/11/11/kubernetes-configuration-best-practices` ([open](https://kubernetes.io/blog/2025/11/11/kubernetes-configuration-best-practices); path at the time of the fix, may redirect)

> …licitly, Kubernetes will use 0.0.0.0 as the default hostIP and TCP as the default protocol. Unless you're debugging or building something like a network plugin, avoid them. If you just need local access for testing, try **kubectl port-forward** :

- **OLD:** Use Port Forwarding to Access Applications in a Cluster  `/docs/tasks/access-application-cluster/port-forward-access-application-cluster`
  > This page shows how to use kubectl port-forward to connect to a MongoDB server running in a Kubernetes cluster. This type of connection can be useful for database debugging.
- **NEW:** kubectl port-forward  `/docs/reference/kubectl/generated/kubectl_port-forward`
  > Forward one or more local ports to a pod.
- Commit 6713b4b7ba (2025-11-11): "Write hyperlinks per style guide"

**verdict:** preference, the commit applies the style guide (link a command name to its reference)  
(was: mistake, though curious how it originated?; revised 2 December 2026 after a second reading)

## 11. kubernetes [id 2], same page, other section
Page: *Nodes* (top of the page)
Source page: `/docs/concepts/architecture/nodes` ([open](https://kubernetes.io/docs/concepts/architecture/nodes); path at the time of the fix, may redirect)

> …usly known as a minion. A node may be a VM or physical machine, depending on the cluster. Each node contains the services necessary to run pods and is managed by the master components. The services on a node include the **container runtime**, kubelet and kube-proxy. See The Kubernetes Node section in the architecture design doc for more details.

- **OLD:** Kubernetes Components → section *Node Components*  `/docs/concepts/overview/components#node-components`
  > When you deploy Kubernetes, you get a cluster.
- **NEW:** Kubernetes Components → section *Container Runtime*  `/docs/concepts/overview/components#container-runtime`
  > When you deploy Kubernetes, you get a cluster.
- Commit 20694c79a9 (2019-10-30): "change the contianer runtime link to the correct id (#17245)"

**verdict:** mistake

## 12. mdn [id 51]
Page: *typeof*, section *Description*
Source page: `/en-us/docs/web/javascript/reference/operators/typeof` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/operators/typeof); path at the time of the fix, may redirect)

> **Function** (implements [[Call]] in ECMA-262 terms; classes are functions as well)

- **OLD:** Function  `/en-us/docs/glossary/function`
  > A function is a code snippet that can be called by other code or by itself, or a variable that refers to the function. When a function is called, arguments are passed to the function as input, and the function can option…
- **NEW:** Function  `/en-us/docs/web/javascript/reference/global_objects/function`
  > The Function object provides methods for functions . In JavaScript, every function is actually a Function object.
- Commit c336f1baed (2023-02-18): "Fix some broken link flaws (#24555)"

**verdict:** mistake

## 13. mdn [id 72]
Page: *Handling different text directions*, section *Writing modes and block and inline layout*
Source page: `/en-us/docs/learn/css/building_blocks/handling_different_text_directions` ([open](https://developer.mozilla.org/en-us/docs/learn/css/building_blocks/handling_different_text_directions); path at the time of the fix, may redirect)

> We have already discussed **block and inline layout**, and the fact that some things display as block elements and others as inline elements. As we have seen described above, block and inline is tied to the writing mode of the document, and not the physical screen. Blocks …

- **OLD:** The box model → section *Block and inline boxes*  `/en-us/docs/learn/css/building_blocks/the_box_model#block_and_inline_boxes`
  > Everything in CSS has a box around it, and understanding these boxes is key to being able to create more complex layouts with CSS, or to align items with other items. In this lesson, we will take a look at the CSS Box Mo…
- **NEW:** Block and inline layout in normal flow  `/en-us/docs/web/css/css_flow_layout/block_and_inline_layout_in_normal_flow`
  > In this guide, we will explore the basics of how Block and Inline elements behave when they are part of the normal flow.
- Commit d14c72d2b8 (2023-11-14): "fix(css): a broken link (#30260)"

**verdict:** preference, "we have already discussed" points back to the earlier lesson of the same course, the old target  
(was: unsure, maybe proof that there will be some cases where the logical directory of a page can have less content and be less helpful than an existing page or section; revised 2 December 2026 after a second reading)

## 14. mdn [id 79]
Page: *Signaling and video calling*, section *Ending the call*
Source page: `/en-us/docs/web/api/webrtc_api/signaling_and_video_calling` ([open](https://developer.mozilla.org/en-us/docs/web/api/webrtc_api/signaling_and_video_calling); path at the time of the fix, may redirect)

> Then for both the incoming and outgoing <video> elements, we remove their **src** and srcObject attributes using their removeAttribute() methods. This completes the disassociation of the streams from the video elements.

- **OLD:** <video>: The Video Embed element → section *src*  `/en-us/docs/web/html/element/video#src`
  > The <video> HTML element embeds a media player which supports video playback into the document. You can use <video> for audio content as well, but the <audio> element may provide a more appropriate user experience.
- **NEW:** HTMLMediaElement: src property  `/en-us/docs/web/api/htmlmediaelement/src`
  > The HTMLMediaElement.src property reflects the value of the HTML media element's src attribute, which indicates the URL of a media resource to use in the element.
- Commit 839b5e82a1 (2024-07-02): "Fix anchors, API w-z (#34564)"

**verdict:** preference, the sentence is about removing the src attribute; the old target (the attribute) fits  
(was: mistake; revised 2 December 2026 after a second reading)

## 15. gitlab [id 108], same page, other section
Page: **, section *Workspaces and projects*
Source page: `/user/workspace` ([open](https://docs.gitlab.com/user/workspace); path at the time of the fix, may redirect)

> Workspaces are scoped to a project. When you **create a workspace**, you must:

- **OLD:** Workspace configuration (Beta) (PREMIUM) → section *Create a workspace*  `/user/workspace/configuration#create-a-workspace`
  > FLAG: On self-managed GitLab, by default this feature is available. To hide the feature, an administrator can disable the feature flag named remote_development_feature_flag . On GitLab.com, this feature is available. The…
- **NEW:** Workspace configuration (Beta) (PREMIUM) → section *Set up a workspace*  `/user/workspace/configuration#set-up-a-workspace`
  > FLAG: On self-managed GitLab, by default this feature is available. To hide the feature, an administrator can disable the feature flag named remote_development_feature_flag . On GitLab.com, this feature is available. The…
- Commit 23dde0c0b0 (2023-08-16): "Use title case for Container Registry"

**verdict:** preference, the anchor is the old section heading; the new target is its parent section; both fit  
(was: unsure and rather confusing; revised 2 December 2026 after a second reading)

## 16. mdn [id 55]
Page: *<color>*, section *Accessibility considerations*
Source page: `/en-us/docs/web/css/color_value` ([open](https://developer.mozilla.org/en-us/docs/web/css/color_value); path at the time of the fix, may redirect)

> Some people have difficulty distinguishing colors. The WCAG 2.0 recommendation strongly advises against using color as the only means of conveying a specific message, action, or result. See **Color and color contrast** for more information.

- **OLD:** CSS and JavaScript accessibility best practices → section *Color and color contrast*  `/en-us/docs/learn/accessibility/css_and_javascript#color_and_color_contrast`
  > CSS and JavaScript, when used properly, also have the potential to allow for accessible web experiences, or they can significantly harm accessibility if misused. This article outlines some CSS and JavaScript best practic…
- **NEW:** Color contrast  `/en-us/docs/web/accessibility/understanding_wcag/perceivable/color_contrast`
  > The color contrast between background and foreground content (that is, usually text) should be great enough to ensure legibility.
- Commit 27bce5711b (2023-03-27): "docs(CSS): add examples of hue interpolation methods, add hue page (#25350)"

**verdict:** preference

## 17. kubernetes [id 3], same page, other section
Page: *Nodes*, section *Node capacity*
Source page: `/docs/concepts/architecture/nodes` ([open](https://kubernetes.io/docs/concepts/architecture/nodes); path at the time of the fix, may redirect)

> …It includes all containers started by the kubelet, but not containers started directly by the **container runtime** nor any process running outside of the containers.

- **OLD:** Kubernetes Components → section *Node Components*  `/docs/concepts/overview/components#node-components`
  > When you deploy Kubernetes, you get a cluster.
- **NEW:** Kubernetes Components → section *Container Runtime*  `/docs/concepts/overview/components#container-runtime`
  > When you deploy Kubernetes, you get a cluster.
- Commit 20694c79a9 (2019-10-30): "change the contianer runtime link to the correct id (#17245)"

**verdict:** mistake  
(the paragraph shown here was wrong until 2 December 2026: it repeated the other copy of this link; corrected)

## 18. kubernetes [id 5]
Page: *Authorization Overview*, section *Review Your Request Attributes*
Source page: `/docs/reference/access-authn-authz/authorization` ([open](https://kubernetes.io/docs/reference/access-authn-authz/authorization); path at the time of the fix, may redirect)

> API group - The API Group being accessed (for resource requests only). An empty string designates the **core API group**.

- **OLD:** The Kubernetes API  `/docs/concepts/overview/kubernetes-api`
  > The Kubernetes API lets you query and manipulate the state of objects in Kubernetes. The core of Kubernetes' control plane is the API server and the HTTP API that it exposes. Users, the different parts of your cluster, a…
- **NEW:** Kubernetes API Overview → section *API groups*  `/docs/reference/using-api/api-overview#api-groups`
  > This page provides an overview of the Kubernetes API.
- Commit 4688a3679c (2020-10-09): "Update API group url"

**verdict:** mistake

## 19. mdn [id 50]
Page: *typeof*, section *Description*
Source page: `/en-us/docs/web/javascript/reference/operators/typeof` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/operators/typeof); path at the time of the fix, may redirect)

> **String**

- **OLD:** String  `/en-us/docs/glossary/string`
  > In any computer programming language, a string is a sequence of characters used to represent text.
- **NEW:** String  `/en-us/docs/web/javascript/reference/global_objects/string`
  > The String object is used to represent and manipulate a sequence of characters.
- Commit c336f1baed (2023-02-18): "Fix some broken link flaws (#24555)"

**verdict:** mistake

## 20. mdn [id 99]
Page: *`gap` CSS property*, section *Description*
Source page: `/en-us/docs/web/css/reference/properties/gap` ([open](https://developer.mozilla.org/en-us/docs/web/css/reference/properties/gap); path at the time of the fix, may redirect)

> Percentage gap values are always calculated against the **content box** size of the container element. The behavior is well-defined and consistent across layout modes when the container size is definite. As these three layout modes (multi-column, flex, and grid) treat cyclic percentage size…

- **OLD:** The box model → section *Parts of a box*  `/en-us/docs/learn_web_development/core/styling_basics/box_model#parts_of_a_box`
  > Everything in CSS has a box around it, and understanding these boxes is key to being able to create more complex layouts with CSS, or to align items with other items. In this lesson, we will take a look at the CSS Box mo…
- **NEW:** Introduction to the CSS box model → section *Content area*  `/en-us/docs/web/css/guides/box_model/introduction#content_area`
  > When laying out a document, the browser's rendering engine represents each element as a rectangular box according to the standard CSS basic box model . CSS determines the size, position, and properties (color, background…
- Commit 53745a2089 (2026-06-18): "New module: CSS gaps (#44447)"

**verdict:** mistake, the reference guide section *Content area* is the narrower fit than a beginner lesson  
(was: unsure and similar to id 72; revised 2 December 2026 after a second reading)

## 21. kubernetes [id 16]
Page: *Kubernetes Removals and Major Changes In v1.31*, section *Removal of Ceph RBD volume plugin*
Source page: `/blog/2024/07/18/kubernetes-1-31-upcoming-changes` ([open](https://kubernetes.io/blog/2024/07/18/kubernetes-1-31-upcoming-changes); path at the time of the fix, may redirect)

> **Ceph RBD volume plugin** was removed in this release together with its CSI migration support and the ceph RBD volume type became non-functional.

- **OLD:** Storage Classes → section *Ceph RBD (deprecated)*  `/docs/concepts/storage/storage-classes#ceph-rbd`
  > This document describes the concept of a StorageClass in Kubernetes. Familiarity with volumes and persistent volumes is suggested.
- **NEW:** Volumes → section *rbd*  `/docs/concepts/storage/volumes#rbd`
  > On-disk files in a container are ephemeral, which presents some problems for non-trivial applications when running in containers. One problem occurs when a container crashes or is stopped. Container state is not saved so…
- Commit 125577195f (2024-07-11): "Apply suggestions from code review"

**verdict:** content_update

## 22. kubernetes [id 8], same page, other section
Page: *Using RBAC Authorization*, section *Other component roles*
Source page: `/docs/reference/access-authn-authz/rbac` ([open](https://kubernetes.io/docs/reference/access-authn-authz/rbac); path at the time of the fix, may redirect)

> Allows access to the resources required by most **dynamic volume provisioners**.

- **OLD:** Persistent Volumes → section *Provisioning*  `/docs/concepts/storage/persistent-volumes#provisioning`
  > This document describes the current state of persistent volumes in Kubernetes. Familiarity with volumes is suggested.
- **NEW:** Persistent Volumes → section *Dynamic*  `/docs/concepts/storage/persistent-volumes#dynamic`
  > This document describes the current state of persistent volumes in Kubernetes. Familiarity with volumes is suggested.
- Commit 2642b12efc (2021-10-23): "made requested changes"

**verdict:** mistake, *Dynamic* is the subsection of *Provisioning* about exactly dynamic provisioning  
(was: unsure, seemingly requies domain knowledge to understand what the anchor text is referring to; revised 2 December 2026 after a second reading)

## 23. gitlab [id 120]
Page: **, section *Hosted runners for GitLab.com*
Source page: `/ci/runners` ([open](https://docs.gitlab.com/ci/runners); path at the time of the fix, may redirect)

> **Untagged** jobs automatically run in containers on the small Linux runners.

- **OLD:** Configuring runners → section *Control jobs that a runner can run*  `/ci/runners/configure_runners#control-jobs-that-a-runner-can-run`
  > DETAILS: Tier: Free, Premium, Ultimate Offering: GitLab.com, Self-managed, GitLab Dedicated
- **NEW:** CI/CD YAML syntax reference → section *tags*  `/ci/yaml#tags`
  > DETAILS: Tier: Free, Premium, Ultimate Offering: GitLab.com, Self-managed, GitLab Dedicated
- Commit a179ec90e3 (2024-05-08): "Update 2 files"

**verdict:** mistake

## 24. mdn [id 48]
Page: *typeof*, section *Description*
Source page: `/en-us/docs/web/javascript/reference/operators/typeof` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/operators/typeof); path at the time of the fix, may redirect)

> **Number**

- **OLD:** Number  `/en-us/docs/glossary/number`
  > In JavaScript, Number is a numeric data type in the double-precision 64-bit floating point format (IEEE 754) . In other programming languages different numeric types exist; for example, Integers, Floats, Doubles, or Bign…
- **NEW:** Number  `/en-us/docs/web/javascript/reference/global_objects/number`
  > Number values represent floating-point numbers like 37 or -9.25 .
- Commit c336f1baed (2023-02-18): "Fix some broken link flaws (#24555)"

**verdict:** mistake, a little worried there are too many similar examples of this

## 25. mdn [id 37]
Page: *for...of*, section *Iterating over generators*
Source page: `/en-us/docs/web/javascript/reference/statements/for...of` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/statements/for...of); path at the time of the fix, may redirect)

> You can also iterate over **generators**, i.e. functions generating an iterable object:

- **OLD:** function*  `/en-us/docs/web/javascript/reference/statements/function*`
  > The function* declaration ( function keyword followed by an asterisk) defines a generator function , which returns a Generator object.
- **NEW:** Generator  `/en-us/docs/web/javascript/reference/global_objects/generator`
  > The Generator object is returned by a generator function and it conforms to both the iterable protocol and the iterator protocol .
- Commit 9b06a13f93 (2022-08-22): "Disginguish a generator function from its output (#19847)"

**verdict:** mistake

## 26. gitlab [id 106], same page, other section
Page: **, section *Topic title guidelines*
Source page: `/development/documentation/topic_types` ([open](https://docs.gitlab.com/development/documentation/topic_types); path at the time of the fix, may redirect)

> Follow **capitalization** guidelines.

- **OLD:** Documentation Style Guide → section *Capitalization*  `/development/documentation/styleguide#capitalization`
  > Writing styles, markup, formatting, and other standards for GitLab Documentation.
- **NEW:** Documentation Style Guide → section *Topic titles*  `/development/documentation/styleguide#topic-titles`
  > Writing styles, markup, formatting, and other standards for GitLab Documentation.
- Commit acfc89e770 (2023-07-19): "Add guideline for hyphens in titles"

**verdict:** preference

## 27. gitlab [id 133], same page, other section
Page: *Static reachability analysis*, section *Enable static reachability analysis*
Source page: `/user/application_security/dependency_scanning/static_reachability` ([open](https://docs.gitlab.com/user/application_security/dependency_scanning/static_reachability); path at the time of the fix, may redirect)

> Enable **Dependency Scanning by using SBOM**.

- **OLD:** Dependency scanning by using SBOM → section *Getting started*  `/user/application_security/dependency_scanning/dependency_scanning_sbom#getting-started`
  > Dependency scanning using CycloneDX SBOM analyzes your application's dependencies for known vulnerabilities. All dependencies are scanned, including transitive dependencies .
- **NEW:** Dependency scanning by using SBOM → section *Configuration*  `/user/application_security/dependency_scanning/dependency_scanning_sbom#configuration`
  > Dependency scanning using CycloneDX SBOM analyzes your application's dependencies for known vulnerabilities. All dependencies are scanned, including transitive dependencies .
- Commit 44016fb037 (2025-06-26): "Polish SRA documentation"

**verdict:** preference, the old section *Getting started* opens with how to enable the feature: an exact fit  
(was: unsure; revised 2 December 2026 after a second reading)

## 28. kubernetes [id 1], same page, other section
Page: *Services*, section *Network Load Balancer support on AWS [alpha]*
Source page: `/docs/concepts/services-networking/service` ([open](https://kubernetes.io/docs/concepts/services-networking/service); path at the time of the fix, may redirect)

> In order to achieve even traffic, either use a DaemonSet, or specify a **pod anti-affinity** to not locate pods on the same node.

- **OLD:** Assigning Pods to Nodes → section *Inter-pod affinity and anti-affinity (beta feature)*  `/docs/concepts/configuration/assign-pod-node#inter-pod-affinity-and-anti-affinity-beta-feature`
  > You can constrain a pod to only be able to run on particular nodes or to prefer to run on particular nodes. There are several ways to do this, and the recommended approaches all use label selectors to make the selection.…
- **NEW:** Assigning Pods to Nodes → section *Affinity and anti-affinity*  `/docs/concepts/configuration/assign-pod-node#affinity-and-anti-affinity`
  > You can constrain a pod to only be able to run on particular nodes or to prefer to run on particular nodes. There are several ways to do this, and the recommended approaches all use label selectors to make the selection.…
- Commit 62ae33b4a9 (2019-06-05): "Reword documentation for Service concept (#14526)"

**verdict:** content_update,  goes from beta feature to official

## 29. mdn [id 49]
Page: *typeof*, section *Description*
Source page: `/en-us/docs/web/javascript/reference/operators/typeof` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/operators/typeof); path at the time of the fix, may redirect)

> **BigInt**

- **OLD:** BigInt  `/en-us/docs/glossary/bigint`
  > In JavaScript, BigInt is a numeric data type that can represent integers in the arbitrary precision format . In other programming languages different numeric types can exist, for examples: Integers, Floats, Doubles, or B…
- **NEW:** BigInt  `/en-us/docs/web/javascript/reference/global_objects/bigint`
  > BigInt values represent numeric values which are too large to be represented by the number primitive.
- Commit c336f1baed (2023-02-18): "Fix some broken link flaws (#24555)"

**verdict:** mistake

## 30. mdn [id 45]
Page: *typeof*, section *Description*
Source page: `/en-us/docs/web/javascript/reference/operators/typeof` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/operators/typeof); path at the time of the fix, may redirect)

> **Undefined**

- **OLD:** Undefined  `/en-us/docs/glossary/undefined`
  > undefined is a primitive value automatically assigned to variables that have just been declared, or to formal arguments for which there are no actual arguments.
- **NEW:** undefined  `/en-us/docs/web/javascript/reference/global_objects/undefined`
  > The global undefined property represents the primitive value undefined . It is one of JavaScript's primitive types.
- Commit c336f1baed (2023-02-18): "Fix some broken link flaws (#24555)"

**verdict:** mistake

## 31. gitlab [id 109], same page, other section
Page: **, section *Private repositories*
Source page: `/user/workspace` ([open](https://docs.gitlab.com/user/workspace); path at the time of the fix, may redirect)

> You cannot create a workspace for a private repository because GitLab does not inject any credentials into the workspace. You can only **create a workspace** for public repositories that have a devfile.

- **OLD:** Workspace configuration (Beta) (PREMIUM) → section *Create a workspace*  `/user/workspace/configuration#create-a-workspace`
  > FLAG: On self-managed GitLab, by default this feature is available. To hide the feature, an administrator can disable the feature flag named remote_development_feature_flag . On GitLab.com, this feature is available. The…
- **NEW:** Workspace configuration (Beta) (PREMIUM) → section *Set up a workspace*  `/user/workspace/configuration#set-up-a-workspace`
  > FLAG: On self-managed GitLab, by default this feature is available. To hide the feature, an administrator can disable the feature flag named remote_development_feature_flag . On GitLab.com, this feature is available. The…
- Commit 23dde0c0b0 (2023-08-16): "Use title case for Container Registry"

**verdict:** preference, the anchor is the old section heading; both fit  
(was: unsure, also very similar to id 108; revised 2 December 2026 after a second reading)
(the paragraph shown here was wrong until 2 December 2026: it repeated the other copy of this link; corrected)

## 32. mdn [id 82]
Page: *runtime.getBackgroundPage()* (top of the page)
Source page: `/en-us/docs/mozilla/add-ons/webextensions/api/runtime/getbackgroundpage` ([open](https://developer.mozilla.org/en-us/docs/mozilla/add-ons/webextensions/api/runtime/getbackgroundpage); path at the time of the fix, may redirect)

> …bles them to access variables or call functions defined in that scope. "Privileged script" here includes scripts running in options pages, or scripts running in browser action or page action popups, but does not include **content scripts**.

- **OLD:** Anatomy of an extension → section *Content scripts*  `/en-us/docs/mozilla/add-ons/webextensions/anatomy_of_a_webextension#content_scripts`
  > An extension consists of a collection of files, packaged for distribution and installation. In this article, we will quickly go through the files that might be present in an extension.
- **NEW:** Content scripts  `/en-us/docs/mozilla/add-ons/webextensions/content_scripts`
  > A content script is a part of your extension that runs in the context of a web page (as opposed to background scripts that are part of the extension, or scripts that are part of the website itself, such as those loaded u…
- Commit d82c19fea9 (2024-09-20): "fix anchors (#35863)"

**verdict:** mistake

## 33. mdn [id 46]
Page: *typeof*, section *Description*
Source page: `/en-us/docs/web/javascript/reference/operators/typeof` ([open](https://developer.mozilla.org/en-us/docs/web/javascript/reference/operators/typeof); path at the time of the fix, may redirect)

> **Null**

- **OLD:** Null  `/en-us/docs/glossary/null`
  > In computer science, a null value represents a reference that points, generally intentionally, to a nonexistent or invalid object or address. The meaning of a null reference varies among language implementations.
- **NEW:** null  `/en-us/docs/web/javascript/reference/operators/null`
  > The null value represents the intentional absence of any object value. It is one of JavaScript's primitive values and is treated as falsy for boolean operations.
- Commit c336f1baed (2023-02-18): "Fix some broken link flaws (#24555)"

**verdict:** mistake

## 34. mdn [id 53]
Page: *Function return values*, section *What are return values?*
Source page: `/en-us/docs/learn/javascript/building_blocks/return_values` ([open](https://developer.mozilla.org/en-us/docs/learn/javascript/building_blocks/return_values); path at the time of the fix, may redirect)

> Some functions don't return any value. (In these cases, our reference pages list the return value as void or **undefined**.) For example, in the displayMessage() function we built in the previous article, no specific value is returned when the function is invoked. It just makes a box appear somewhere on the screen — that's it!

- **OLD:** Undefined  `/en-us/docs/glossary/undefined`
  > undefined is a primitive value automatically assigned to variables that have just been declared, or to formal arguments for which there are no actual arguments.
- **NEW:** undefined  `/en-us/docs/web/javascript/reference/global_objects/undefined`
  > The global undefined property represents the primitive value undefined . It is one of JavaScript's primitive types.
- Commit 9d55ec4ee2 (2023-02-26): "Fix link to `undefined` (#24893)"

**verdict:** mistake

## 35. gitlab [id 115]
Page: **, section *Choose how you want to contribute*
Source page: `/development/contributing/first_contribution` ([open](https://docs.gitlab.com/development/contributing/first_contribution); path at the time of the fix, may redirect)

> Use the **Web IDE** to adjust code or language from your browser.

- **OLD:** Web IDE  `/user/project/web_ide`
  > DETAILS: Tier: Free, Premium, Ultimate Offering: GitLab.com, Self-managed, GitLab Dedicated
- **NEW:** Contribute code with the Web IDE  `/development/contributing/first_contribution/contribute-web-ide`
  > The GitLab Web IDE is a built-in advanced editor with commit staging.
- Commit a3a3459695 (2024-02-29): "Funnel more readers to choose how they want to contribute."

**verdict:** mistake

## 36. kubernetes [id 149]
Page: *Coordinated Leader Election*, section *Leader selection for Kubernetes components*
Source page: `/docs/concepts/cluster-administration/coordinated-leader-election` ([open](https://kubernetes.io/docs/concepts/cluster-administration/coordinated-leader-election); path at the time of the fix, may redirect)

> A **Lease** object in the coordination.k8s.io/v1 API group acts as a lightweight distributed lock stored in the Kubernetes API server. All running instances of a component watch or periodically read the same Lease object to determi…

- **OLD:** Lease  `/docs/reference/kubernetes-api/cluster-resources/lease-v1`
  > Lease defines a lease concept.
- **NEW:** Leases  `/docs/concepts/architecture/leases`
  > Distributed systems often have a need for leases , which provide a mechanism to lock shared resources and coordinate activity between members of a set. In Kubernetes, the lease concept is represented by Lease objects in …
- Commit f725523afb (2026-03-09): "Update content/en/docs/concepts/cluster-administration/coordinated-leader-election.md"

**verdict:** preference, the sentence describes the Lease object and its API group: the API reference fits; neither misleads  
(was: unsure; revised 2 December 2026 after a second reading)

## 37. kubernetes [id 13]
Page: *Extending the Kubernetes API* (top of the page)
Source page: `/docs/concepts/extend-kubernetes/api-extension` ([open](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension); path at the time of the fix, may redirect)

> The **CustomResourceDefinition** API resource allows you to define a CRD object creates a new custom resource with a name and schema that you specify. The Kubernetes API serves and handles the storage of your custom resource. CRDs allow users to create…

- **OLD:** Extend the Kubernetes API with CustomResourceDefinitions  `/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions`
  > This page shows how to install a custom resource into the Kubernetes API by creating a CustomResourceDefinition .
- **NEW:** Custom Resources  `/docs/concepts/extend-kubernetes/api-extension/custom-resources`
  > Custom resources are extensions of the Kubernetes API. This page discusses when to add a custom resource to your Kubernetes cluster and when to use a standalone service. It describes the two methods for adding custom res…
- Commit 9ded8f2492 (2023-09-22): "Update content/en/docs/concepts/extend-kubernetes/api-extension/_index.md"

**verdict:** mistake

## 38. mdn [id 88]
Page: *HTMLFormElement*, section *Instance properties*
Source page: `/en-us/docs/web/api/htmlformelement` ([open](https://developer.mozilla.org/en-us/docs/web/api/htmlformelement); path at the time of the fix, may redirect)

> : A string reflecting the value of the form's **autocomplete** HTML attribute, indicating whether the controls in this form can have their values automatically populated by the browser.

- **OLD:** <form>: The Form element → section *autocomplete*  `/en-us/docs/web/html/element/form#autocomplete`
  > The <form> HTML element represents a document section containing interactive controls for submitting information.
- **NEW:** HTML attribute: autocomplete  `/en-us/docs/web/html/attributes/autocomplete`
  > The HTML autocomplete attribute lets web developers specify what if any permission the user agent has to provide automated assistance in filling out form field values, as well as guidance to the browser as to the type of…
- Commit b6a1290ec6 (2025-04-05): "New pages: HTMLFormElement.rel and .relList (#38900)"

**verdict:** mistake
