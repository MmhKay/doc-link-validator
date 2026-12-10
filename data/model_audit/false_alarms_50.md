# Model audit: 50 false alarms of the comparison model (validation)

Correct links (never changed in the git history) that the model flags with every candidate checked. For each,
is the link really fine? Replace the `?` after **verdict:** with

- `mislink`: the target is wrong for this context, or a clearly better page exists (the definition of 2 December 2026)
- `extraction`: the anchor, context and target do not belong together (a scraping error)
- `fine`: the link is right; the model is wrong
- `unsure`

Notes after the verdict are welcome. MODEL'S PICK is the candidate the model prefers, shown to help judge whether a
better page exists; it can be wrong too. Sampled at random (seed 20261205) on 5 December 2026 from the 1402 correct
validation links flagged at the threshold 0.1815 (`results/comparison_xsmall/val_scored.csv`).

## 1. mdn
Page: *Math.log1p()*, section *Return value*  [/en-us/docs/web/javascript/reference/global_objects/math/log1p](https://developer.mozilla.org/en-us/docs/web/javascript/reference/global_objects/math/log1p)

> The natural logarithm (base e) of x + 1. If x is -1, returns **-Infinity**. If x < -1, returns NaN.

- **LINK:** Number.NEGATIVE_INFINITY  [`/en-us/docs/web/javascript/reference/global_objects/number/negative_infinity`](https://developer.mozilla.org/en-us/docs/web/javascript/reference/global_objects/number/negative_infinity)
  > The Number.NEGATIVE_INFINITY static data property represents the negative Infinity value.
- **MODEL'S PICK:** Infinity  [`/en-us/docs/web/javascript/reference/global_objects/infinity`](https://developer.mozilla.org/en-us/docs/web/javascript/reference/global_objects/infinity)
  > The Infinity global property is a numeric value representing infinity.

**verdict:** fine (was: mislink; revised 5 December 2026, the verdict word was a slip), model likely didn't pick up the signal between the "-" sign and "negative infinity" or it was overridden

## 2. gitlab
Page: *Developing support for a new package format*, section *MVC Checklist*  [/development/packages/new_format_development](https://docs.gitlab.com/development/packages/new_format_development)

> Workhorse route for **accelerated** uploads

- **LINK:** Uploads guide: Adding new uploads  [`/development/uploads/working_with_uploads`](https://docs.gitlab.com/development/uploads/working_with_uploads)
  > CarrierWave Uploaders determine where files get stored. When you create a new Uploader class you are deciding where to store the files of your new feature.
- **MODEL'S PICK:** Uploads development guidelines  [`/development/uploads`](https://docs.gitlab.com/development/uploads)
  > Uploads are an integral part of many GitLab features. To understand how GitLab handles uploads, this page provides an overview of the key mechanisms for transferring files to a storage destination.

**verdict:** unsure

## 3. kubernetes
Page: *Persistent Volumes*, section *Types of Persistent Volumes*  [/docs/concepts/storage/persistent-volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes)

> **vsphereVolume** - vSphere VMDK volume (migration on by default starting v1.25)

- **LINK:** Volumes  [`/docs/concepts/storage/volumes`](https://kubernetes.io/docs/concepts/storage/volumes)
  > Kubernetes volumes provide a way for containers in a Pod to access and share data via the filesystem. There are different kinds of volume that you can use for different purposes, such as:
- **MODEL'S PICK:** Persistent Volumes  [`/docs/concepts/storage/persistent-volumes`](https://kubernetes.io/docs/concepts/storage/persistent-volumes)
  > This document describes persistent volumes in Kubernetes. Familiarity with volumes , StorageClasses and VolumeAttributesClasses is suggested.

**verdict:** unsure, leaning towards mislink; potentially another case where dropping the fragment may have dropped the more detailed signals

## 4. mdn
Page: *<form> HTML form element*, section *Attributes*  [/en-us/docs/web/html/reference/elements/form](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/form)

> : Controls the annotations and what kinds of links the form creates. Annotations include external, nofollow, opener, noopener, and **noreferrer**. Link types include help, prev, next, search, and license. The rel value is a space-separated list of these enumerated values.

- **LINK:** rel HTML attribute  [`/en-us/docs/web/html/reference/attributes/rel`](https://developer.mozilla.org/en-us/docs/web/html/reference/attributes/rel)
  > The rel attribute defines the relationship between a linked resource and the current document. Valid on <link>, <a>, <area>, and <form>, the supported values depend on the element on which the attribute is found.
- **MODEL'S PICK:** rel="noreferrer" HTML attribute value  [`/en-us/docs/web/html/reference/attributes/rel/noreferrer`](https://developer.mozilla.org/en-us/docs/web/html/reference/attributes/rel/noreferrer)
  > The noreferrer keyword for the rel attribute of the <a>, <area>, and <form> elements instructs the browser, when navigating to the target resource, to omit the Referer header and otherwise leak no referrer information — 

**verdict:** unsure, also leaning towards mislink

## 5. kubernetes
Page: *A Closer Look at NSA/CISA Kubernetes Hardening Guidance*, section *"Non-root" containers and "rootless" container engines*  [/blog/2021/10/05/nsa-cisa-kubernetes-hardening-guidance](https://kubernetes.io/blog/2021/10/05/nsa-cisa-kubernetes-hardening-guidance)

> Kubernetes 1.22 introduced an **alpha feature** that specifically reduces the impact of such a control plane component running as root user to a non-root user through user namespaces.

- **LINK:** Running Kubernetes Node Components as a Non-root User  [`/docs/tasks/administer-cluster/kubelet-in-userns`](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-in-userns)
  > This document describes how to run Kubernetes Node components such as kubelet, CRI, OCI, and CNI without root privileges, by using a user namespace.
- **MODEL'S PICK:** Kubernetes 1.25: alpha support for running Pods with user namespaces  [`/blog/2022/10/03/userns-alpha`](https://kubernetes.io/blog/2022/10/03/userns-alpha)
  > Kubernetes v1.25 introduces the support for user namespaces.

**verdict:** fine

## 6. gitlab
Page: *Clone a Git repository to your local computer*, section *Clone and open in Visual Studio Code*  [/topics/git/clone](https://docs.gitlab.com/topics/git/clone)

> From Visual Studio Code, with the extension installed, use the extension's **Git: Clone command**.

- **LINK:** Clone or browse repositories  [`/editor_extensions/visual_studio_code/remote_urls`](https://docs.gitlab.com/editor_extensions/visual_studio_code/remote_urls)
  > In VS Code, you can clone Git repositories or browse them in read-only mode.
- **MODEL'S PICK:** Install and set up the GitLab for VS Code extension  [`/editor_extensions/visual_studio_code/setup`](https://docs.gitlab.com/editor_extensions/visual_studio_code/setup)
  > Use the GitLab for VS Code extension to handle common GitLab tasks directly in VS Code.

**verdict:** fine, model is definitely wrong

## 7. gitlab
Page: *Token information API*, section *Revoke a token*  [/api/admin/token](https://docs.gitlab.com/api/admin/token)

> **Group access tokens**

- **LINK:** GitLab token overview  [`/security/tokens`](https://docs.gitlab.com/security/tokens)
  > Understand different authentication tokens and their security implications.
- **MODEL'S PICK:** Group access tokens  [`/user/group/settings/group_access_tokens`](https://docs.gitlab.com/user/group/settings/group_access_tokens)
  > Group access tokens provide authenticated access to a group and its projects. They are similar to personal access tokens and project access tokens, but are attached to a group rather than a user or project. You cannot us

**verdict:** unsure (was: mislink; revised 5 December 2026: the link went to the *Group access tokens* section of the overview, `#group-access-tokens`, so not a confident mislink)

## 8. gitlab
Page: *Group wikis*, section *Export a group wiki*  [/user/project/wiki/group](https://docs.gitlab.com/user/project/wiki/group)

> Users with the Owner role in a group can **import or export a group wiki** when they import or export a group.

- **LINK:** Migrate GitLab data by using file exports  [`/user/project/settings/import_export`](https://docs.gitlab.com/user/project/settings/import_export)
  > Use file exports to migrate GitLab data.
- **MODEL'S PICK:** Migrate GitLab data by using direct transfer  [`/user/group/import`](https://docs.gitlab.com/user/group/import)
  > Use a direct connection to migrate GitLab data.

**verdict:** fine

## 9. kubernetes
Page: *Extending Kubernetes*, section *Dynamic admission control*  [/docs/concepts/extend-kubernetes](https://kubernetes.io/docs/concepts/extend-kubernetes)

> The **Image Policy webhook** restricts what images can be run in containers.

- **LINK:** Admission Control in Kubernetes  [`/docs/reference/access-authn-authz/admission-controllers`](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers)
  > This page provides an overview of admission controllers .
- **MODEL'S PICK:** Dynamic Admission Control  [`/docs/reference/access-authn-authz/extensible-admission-controllers`](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers)
  > In addition to compiled-in admission plugins , admission plugins can be developed as extensions and run as webhooks configured at runtime. This page describes how to build, configure, use, and monitor admission webhooks.

**verdict:** fine, and checking the current live website it seems the this also lost an important signal from the fragment (https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#imagepolicywebhook)

## 10. mdn
Page: *Backgrounds and borders*, section *Rounded corners*  [/en-us/docs/learn_web_development/core/styling_basics/backgrounds_and_borders](https://developer.mozilla.org/en-us/docs/learn_web_development/core/styling_basics/backgrounds_and_borders)

> Like with the border properties above, these border-radius properties also have mapped **logical border-radius properties**.

- **LINK:** CSS logical properties and values  [`/en-us/docs/web/css/guides/logical_properties_and_values`](https://developer.mozilla.org/en-us/docs/web/css/guides/logical_properties_and_values)
  > The CSS logical properties and values module defines logical properties and values that can control layout through logical rather than physical direction and dimension mappings. Logical properties define direction‐relati
- **MODEL'S PICK:** Basic concepts of logical properties and values  [`/en-us/docs/web/css/guides/logical_properties_and_values/basic_concepts`](https://developer.mozilla.org/en-us/docs/web/css/guides/logical_properties_and_values/basic_concepts)
  > The CSS logical properties and values module defines flow-relative mappings for many of the physical properties and values in CSS. This article discusses this module, and explains flow relative values and properties.

**verdict:** fine, but closer to borderline

## 11. kubernetes
Page: *Declarative API Validation*, (top of the page)  [/docs/reference/using-api/declarative-validation](https://kubernetes.io/docs/reference/using-api/declarative-validation)

> This mainly affects Kubernetes contributors and authors of **extension API servers**, but cluster administrators should know how it behaves while existing hand-written validation is being migrated.

- **LINK:** Kubernetes API Aggregation Layer  [`/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation`](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation)
  > The aggregation layer allows Kubernetes to be extended with additional APIs, beyond what is offered by the core Kubernetes APIs. The additional APIs can either be ready-made solutions such as a metrics server , or APIs t
- **MODEL'S PICK:** Set up an Extension API Server  [`/docs/tasks/extend-kubernetes/setup-extension-api-server`](https://kubernetes.io/docs/tasks/extend-kubernetes/setup-extension-api-server)
  > Setting up an extension API server to work with the aggregation layer allows the Kubernetes apiserver to be extended with additional APIs, which are not part of the core Kubernetes APIs.

**verdict:** fine, the model likely did not have access to domain knowledge that the extension API server is done through the API aggregation layer

## 12. mdn
Page: *for...of*, section *Iterating over a string*  [/en-us/docs/web/javascript/reference/statements/for...of](https://developer.mozilla.org/en-us/docs/web/javascript/reference/statements/for...of)

> Strings are **iterated by Unicode code points**.

- **LINK:** String.prototype[Symbol.iterator]()  [`/en-us/docs/web/javascript/reference/global_objects/string/symbol.iterator`](https://developer.mozilla.org/en-us/docs/web/javascript/reference/global_objects/string/symbol.iterator)
  > The [Symbol.iterator]() method of String values implements the iterable protocol and allows strings to be consumed by most syntaxes expecting iterables, such as the spread syntax and for...of loops. It returns a string i
- **MODEL'S PICK:** Iteration protocols  [`/en-us/docs/web/javascript/reference/iteration_protocols`](https://developer.mozilla.org/en-us/docs/web/javascript/reference/iteration_protocols)
  > Iteration protocols aren't new built-ins or syntax, but protocols . These protocols can be implemented by any object by following some conventions.

**verdict:** fine

## 13. gitlab
Page: *Reading GraphQL logs*, section *See error responses for mutations or queries*  [/development/graphql_guide/monitoring](https://docs.gitlab.com/development/graphql_guide/monitoring)

> You can see logs of the **top-level errors** returned by mutations and queries.

- **LINK:** Backend GraphQL API guide  [`/development/api_graphql_styleguide`](https://docs.gitlab.com/development/api_graphql_styleguide)
  > This document contains style and technical guidance for engineers implementing the backend of the GitLab GraphQL API .
- **MODEL'S PICK:** GraphQL API resources  [`/api/graphql/reference`](https://docs.gitlab.com/api/graphql/reference)
  > This documentation is self-generated based on GitLab current GraphQL schema.

**verdict:** fine

## 14. mdn
Page: *<del> HTML deleted text element*, section *Technical summary*  [/en-us/docs/web/html/reference/elements/del](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/del)

> **deletion**

- **LINK:** ARIA: document structural roles  [`/en-us/docs/web/accessibility/aria/reference/roles/structural_roles`](https://developer.mozilla.org/en-us/docs/web/accessibility/aria/reference/roles/structural_roles)
  > ARIA document-structure roles are used to provide a structural description for a section of content.
- **MODEL'S PICK:** WAI-ARIA Roles  [`/en-us/docs/web/accessibility/aria/reference/roles`](https://developer.mozilla.org/en-us/docs/web/accessibility/aria/reference/roles)
  > ARIA roles provide semantic meaning to content, allowing screen readers and other tools to present and support interaction with an object in a way that is consistent with user expectations of that type of object. ARIA ro

**verdict:** fine

## 15. mdn
Page: *overflow CSS property*, section *The clip value*  [/en-us/docs/web/css/reference/properties/overflow](https://developer.mozilla.org/en-us/docs/web/css/reference/properties/overflow)

> With clip, content that overflows is by default hidden, there are no scroll bars, and programmatic scrolling is not possible. The element is not a scroll container and no new **formatting context** is created. If the clipped content includes interactive content, hidden focusable content still receives keyboard focus, but that content will not scroll into view, making it inaccessible to keyboard users.

- **LINK:** Block formatting context  [`/en-us/docs/web/css/guides/display/block_formatting_context`](https://developer.mozilla.org/en-us/docs/web/css/guides/display/block_formatting_context)
  > A block formatting context (BFC) is a part of a visual CSS rendering of a web page. It's the region in which the layout of block boxes occurs and in which floats interact with other elements.
- **MODEL'S PICK:** Introduction to formatting contexts  [`/en-us/docs/web/css/guides/display/formatting_contexts`](https://developer.mozilla.org/en-us/docs/web/css/guides/display/formatting_contexts)
  > This article introduces the concept of formatting contexts, of which there are several types, including block formatting contexts, inline formatting contexts, and flex formatting contexts. The basics of how they behave a

**verdict:** fine

## 16. mdn
Page: *timeline-trigger-active-range-start CSS property*, section *Values*  [/en-us/docs/web/css/reference/properties/timeline-trigger-active-range-start](https://developer.mozilla.org/en-us/docs/web/css/reference/properties/timeline-trigger-active-range-start)

> : Specifies the start, or 0%, of the normal range. Equivalent to cover 0% for a **view progress timeline** timeline-trigger-source, and scroll 0% for a scroll progress timeline.

- **LINK:** Scroll-driven animation timelines  [`/en-us/docs/web/css/guides/scroll-driven_animations/timelines`](https://developer.mozilla.org/en-us/docs/web/css/guides/scroll-driven_animations/timelines)
  > A common UI pattern involves elements that animate as the user scrolls vertically or horizontally across a page. These scroll-driven animations occur in direct response to page scrolling or an overflowing scroll containe
- **MODEL'S PICK:** ViewTimeline  [`/en-us/docs/web/api/viewtimeline`](https://developer.mozilla.org/en-us/docs/web/api/viewtimeline)
  > The ViewTimeline interface of the Web Animations API represents a view progress timeline (see CSS scroll-driven animations for more details).

**verdict:** fine

## 17. mdn
Page: *<input type="image"> HTML attribute value*, section *Overriding default form behaviors*  [/en-us/docs/web/html/reference/elements/input/image](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input/image)

> : A Boolean attribute specifying that the form is not to be validated when it is submitted. If this attribute is specified, it overrides the **novalidate** attribute of the element's form owner.

- **LINK:** <form> HTML form element  [`/en-us/docs/web/html/reference/elements/form`](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/form)
  > The <form> HTML element represents a document section containing interactive controls for submitting information.
- **MODEL'S PICK:** <input> HTML input element  [`/en-us/docs/web/html/reference/elements/input`](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input)
  > The <input> HTML element is used to create interactive controls for web-based forms in order to accept data from the user; a wide variety of types of input data and control widgets are available, depending on the device 

**verdict:** fine

## 18. kubernetes
Page: *Assigning Pods to Nodes*, section *Node isolation/restriction*  [/docs/concepts/scheduling-eviction/assign-pod-node](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node)

> The **NodeRestriction admission plugin** prevents the kubelet from setting or modifying labels with a node-restriction.kubernetes.io/ prefix.

- **LINK:** Admission Control in Kubernetes  [`/docs/reference/access-authn-authz/admission-controllers`](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers)
  > This page provides an overview of admission controllers .
- **MODEL'S PICK:** Dynamic Admission Control  [`/docs/reference/access-authn-authz/extensible-admission-controllers`](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers)
  > In addition to compiled-in admission plugins , admission plugins can be developed as extensions and run as webhooks configured at runtime. This page describes how to build, configure, use, and monitor admission webhooks.

**verdict:** fine, also suspect fragment mentioning "NodeRestriction" directly

## 19. kubernetes
Page: *Kubernetes v1.33: New features in DRA*, section *New alpha features*  [/blog/2025/05/01/kubernetes-v1-33-dra-updates](https://kubernetes.io/blog/2025/05/01/kubernetes-v1-33-dra-updates)

> **Prioritized List** lets users specify a list of acceptable devices for their workloads, rather than just a single type of device. So while the workload might run best on a single high-performance GPU, it might also be able to run on 2 mid-level GPUs. The scheduler wil…

- **LINK:** DRA API Objects  [`/docs/concepts/resource-management/dynamic-resource-allocation/dra-api`](https://kubernetes.io/docs/concepts/resource-management/dynamic-resource-allocation/dra-api)
  > This page describes the Kubernetes API kinds that dynamic resource allocation (DRA) uses to categorize, request, and allocate devices.
- **MODEL'S PICK:** DRA Features  [`/docs/concepts/resource-management/dynamic-resource-allocation/dra-features`](https://kubernetes.io/docs/concepts/resource-management/dynamic-resource-allocation/dra-features)
  > This page describes optional DRA features for advanced use cases. Some of these features require support from the DRA driver. Each feature notes its maturity and the feature gate that enables it.

**verdict:** fine

## 20. mdn
Page: *path() CSS function*, section *Parameters*  [/en-us/docs/web/css/reference/values/basic-shape/path](https://developer.mozilla.org/en-us/docs/web/css/reference/values/basic-shape/path)

> : A **data string**, contained in quotes, which defines an SVG path. The SVG path data string contains path commands that implicitly use pixel units. An empty path is considered invalid.

- **LINK:** d  [`/en-us/docs/web/svg/reference/attribute/d`](https://developer.mozilla.org/en-us/docs/web/svg/reference/attribute/d)
  > The d attribute defines a path to be drawn.
- **MODEL'S PICK:** d CSS property  [`/en-us/docs/web/css/reference/properties/d`](https://developer.mozilla.org/en-us/docs/web/css/reference/properties/d)
  > The d CSS property defines a path to be drawn by the SVG <path> element. If present, it overrides the element's d attribute.

**verdict:** fine

## 21. gitlab
Page: *Troubleshooting Jira issues integration*, section *GitLab cannot comment on a Jira issue*  [/integration/jira/troubleshooting](https://docs.gitlab.com/integration/jira/troubleshooting)

> When the GitLab issue tracker is turned off, Jira issue references and comments do not work. If you restrict IP addresses for Jira access, ensure you add your GitLab Self-Managed IP addresses or **GitLab IP addresses** to the allowlist in Jira.

- **LINK:** GitLab.com settings  [`/user/gitlab_com`](https://docs.gitlab.com/user/gitlab_com)
  > Configuration for the GitLab.com instance.
- **MODEL'S PICK:** Integrate your server with GitLab.com  [`/integration/gitlab`](https://docs.gitlab.com/integration/gitlab)
  > Import projects from GitLab.com and sign in to your GitLab instance with your GitLab.com account.

**verdict:** fine

## 22. mdn
Page: *SVGFEBlendElement: result property*, (top of the page)  [/en-us/docs/web/api/svgfeblendelement/result](https://developer.mozilla.org/en-us/docs/web/api/svgfeblendelement/result)

> It reflects the <feBlend> element's result attribute. The <feBlend> SVG filter blends two input images together using commonly used imaging software **blending modes**.

- **LINK:** <blend-mode> CSS type  [`/en-us/docs/web/css/reference/values/blend-mode`](https://developer.mozilla.org/en-us/docs/web/css/reference/values/blend-mode)
  > The <blend-mode> CSS data type describes how colors should appear when elements overlap. It is used in the background-blend-mode and mix-blend-mode properties.
- **MODEL'S PICK:** <feBlend>  [`/en-us/docs/web/svg/reference/element/feblend`](https://developer.mozilla.org/en-us/docs/web/svg/reference/element/feblend)
  > The <feBlend> SVG filter primitive composes two objects together ruled by a certain blending mode. This is similar to what is known from image editing software when blending two layers. The mode is defined by the mode at

**verdict:** fine

## 23. kubernetes
Page: *Create a Windows HostProcess Pod*, section *HostProcess Pod configuration requirements*  [/docs/tasks/configure-pod-container/create-hostprocess-pod](https://kubernetes.io/docs/tasks/configure-pod-container/create-hostprocess-pod)

> **securityContext.windowsOptions.hostProcess**

- **LINK:** Pod Security Standards  [`/docs/concepts/security/pod-security-standards`](https://kubernetes.io/docs/concepts/security/pod-security-standards)
  > A detailed look at the different policy levels defined in the Pod Security Standards.
- **MODEL'S PICK:** Security For Windows Nodes  [`/docs/concepts/security/windows-security`](https://kubernetes.io/docs/concepts/security/windows-security)
  > This page describes security considerations and best practices specific to the Windows operating system.

**verdict:** fine

## 24. gitlab
Page: *Resolve vulnerabilities with AI*, section *Resolve a vulnerability from the vulnerability report*  [/user/application_security/remediate/duo](https://docs.gitlab.com/user/application_security/remediate/duo)

> Any **GitLab-supported analyzer**.

- **LINK:** SAST analyzers  [`/user/application_security/sast/analyzers`](https://docs.gitlab.com/user/application_security/sast/analyzers)
  > Static application security testing (SAST) uses analyzers to detect vulnerabilities in source code. Each analyzer is a wrapper around a scanner , a third-party code analysis tool.
- **MODEL'S PICK:** Static application security testing (SAST)  [`/user/application_security/sast`](https://docs.gitlab.com/user/application_security/sast)
  > Scanning, configuration, analyzers, vulnerabilities, reporting, customization, and integration.

**verdict:** fine

## 25. kubernetes
Page: *Persistent Volumes*, (top of the page)  [/docs/concepts/storage/persistent-volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes)

> Learn more about **Creating a PersistentVolumeClaim**.

- **LINK:** Configure a Pod to Use a PersistentVolume for Storage  [`/docs/tutorials/configuration/configure-persistent-volume-storage`](https://kubernetes.io/docs/tutorials/configuration/configure-persistent-volume-storage)
  > This page shows you how to configure a Pod to use a PersistentVolumeClaim for storage. Here is a summary of the process:
- **MODEL'S PICK:** Ephemeral Volumes  [`/docs/concepts/storage/ephemeral-volumes`](https://kubernetes.io/docs/concepts/storage/ephemeral-volumes)
  > This document describes ephemeral volumes in Kubernetes. Familiarity with volumes is suggested, in particular PersistentVolumeClaim and PersistentVolume.

**verdict:** fine

## 26. kubernetes
Page: *Kubernetes 1.27: Query Node Logs Using The Kubelet API*, section *How do I use it?*  [/blog/2023/04/21/node-log-query-alpha](https://kubernetes.io/blog/2023/04/21/node-log-query-alpha)

> You can read the **documentation** for all the available options.

- **LINK:** System Logs  [`/docs/concepts/cluster-administration/system-logs`](https://kubernetes.io/docs/concepts/cluster-administration/system-logs)
  > System component logs record events happening in cluster, which can be very useful for debugging. You can configure log verbosity to see more or less detail. Logs can be as coarse-grained as showing errors within a compo
- **MODEL'S PICK:** Traces For Kubernetes System Components  [`/docs/concepts/cluster-administration/system-traces`](https://kubernetes.io/docs/concepts/cluster-administration/system-traces)
  > System component traces record the latency of and relationships between operations in the cluster.

**verdict:** fine

## 27. kubernetes
Page: *Extending Kubernetes*, section *Authorization*  [/docs/concepts/extend-kubernetes](https://kubernetes.io/docs/concepts/extend-kubernetes)

> If the built-in authorization options don't meet your needs, an **authorization webhook** allows calling out to custom code that makes an authorization decision.

- **LINK:** Webhook Mode  [`/docs/reference/access-authn-authz/webhook`](https://kubernetes.io/docs/reference/access-authn-authz/webhook)
  > A WebHook is an HTTP callback: an HTTP POST that occurs when something happens; a simple event-notification via HTTP POST. A web application implementing WebHooks will POST a message to a URL when certain things happen.
- **MODEL'S PICK:** Dynamic Admission Control  [`/docs/reference/access-authn-authz/extensible-admission-controllers`](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers)
  > In addition to compiled-in admission plugins , admission plugins can be developed as extensions and run as webhooks configured at runtime. This page describes how to build, configure, use, and monitor admission webhooks.

**verdict:** unsure

## 28. docker
Page: *OpenTelemetry support*, (top of the page)  [/manuals/build/debug/opentelemetry](https://docs.docker.com/manuals/build/debug/opentelemetry)

> Then **create a docker-container builder** that will use the Jaeger instance via the JAEGER_TRACE environment variable:

- **LINK:** Docker container driver  [`/manuals/build/builders/drivers/docker-container`](https://docs.docker.com/manuals/build/builders/drivers/docker-container)
  > The Docker container driver runs BuildKit in a container image.
- **MODEL'S PICK:** Docker driver  [`/manuals/build/builders/drivers/docker`](https://docs.docker.com/manuals/build/builders/drivers/docker)
  > The Docker driver is the default driver. It uses the BuildKit bundled with the Docker Engine.

**verdict:** fine

## 29. mdn
Page: *ARIA: gridcell role*, section *See also*  [/en-us/docs/web/accessibility/aria/reference/roles/gridcell_role](https://developer.mozilla.org/en-us/docs/web/accessibility/aria/reference/roles/gridcell_role)

> **The Table element**

- **LINK:** <table> HTML table element  [`/en-us/docs/web/html/reference/elements/table`](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/table)
  > The <table> HTML element represents tabular data—that is, information presented in a two-dimensional table comprised of rows and columns of cells containing data.
- **MODEL'S PICK:** <td> HTML table data cell element  [`/en-us/docs/web/html/reference/elements/td`](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/td)
  > The <td> HTML element defines a cell of a table that contains data and may be used as a child of the <tr> element.

**verdict:** fine

## 30. mdn
Page: *contentScripts.register()*, section *Parameters*  [/en-us/docs/mozilla/add-ons/webextensions/api/contentscripts/register](https://developer.mozilla.org/en-us/docs/mozilla/add-ons/webextensions/api/contentscripts/register)

> : Same as **include_globs in the content_scripts** key.

- **LINK:** content_scripts  [`/en-us/docs/mozilla/add-ons/webextensions/manifest.json/content_scripts`](https://developer.mozilla.org/en-us/docs/mozilla/add-ons/webextensions/manifest.json/content_scripts)
  > Instructs the browser to load content scripts into web pages whose URL matches a pattern.
- **MODEL'S PICK:** Content scripts  [`/en-us/docs/mozilla/add-ons/webextensions/content_scripts`](https://developer.mozilla.org/en-us/docs/mozilla/add-ons/webextensions/content_scripts)
  > A content script is a part of your extension that runs in the context of a web page. It can read and modify page content using the standard Web APIs . Content script behavior is similar to scripts that are part of a webs

**verdict:** fine, but this and several others I could only tell by visiting the corresponding section in the live website and looking for other context or in the case of APIs, checking if the function/api/element/etc the context referred to was present in the page

## 31. mdn
Page: *JavaScript data types and data structures*, section *Properties*  [/en-us/docs/web/javascript/guide/data_structures](https://developer.mozilla.org/en-us/docs/web/javascript/guide/data_structures)

> In JavaScript, objects can be seen as a collection of properties. With the **object literal syntax**, a limited set of properties are initialized; then properties can be added and removed. Object properties are equivalent to key-value pairs. Property keys are either strings or symbols. When other types (such as numbers) are used to index objects, t…

- **LINK:** Grammar and types  [`/en-us/docs/web/javascript/guide/grammar_and_types`](https://developer.mozilla.org/en-us/docs/web/javascript/guide/grammar_and_types)
  > This chapter discusses JavaScript's basic grammar, variable declarations, data types and literals.
- **MODEL'S PICK:** JavaScript data types and data structures  [`/en-us/docs/web/javascript/guide/data_structures`](https://developer.mozilla.org/en-us/docs/web/javascript/guide/data_structures)
  > Programming languages all have built-in data structures, but these often differ from one language to another. This article attempts to list the built-in data structures available in JavaScript and what properties they ha

**verdict:** fine

## 32. kubernetes
Page: *Extending Kubernetes*, section *API aggregation layer*  [/docs/concepts/extend-kubernetes](https://kubernetes.io/docs/concepts/extend-kubernetes)

> You can use Kubernetes' API Aggregation Layer to integrate the Kubernetes API with additional services such as the **Metrics API**.

- **LINK:** Observability  [`/docs/concepts/cluster-administration/observability`](https://kubernetes.io/docs/concepts/cluster-administration/observability)
  > Understand how to gain end-to-end visibility of a Kubernetes cluster through the collection of metrics, logs, and traces.
- **MODEL'S PICK:** Kubernetes API Aggregation Layer  [`/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation`](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation)
  > The aggregation layer allows Kubernetes to be extended with additional APIs, beyond what is offered by the core Kubernetes APIs. The additional APIs can either be ready-made solutions such as a metrics server , or APIs t

**verdict:** fine

## 33. kubernetes
Page: *Reference*, section *Config APIs*  [/docs/reference](https://kubernetes.io/docs/reference)

> **AuthorizationConfiguration**

- **LINK:** kube-apiserver Configuration (v1beta1)  [`/docs/reference/config-api/apiserver-config.v1beta1`](https://kubernetes.io/docs/reference/config-api/apiserver-config.v1beta1)
  > Package v1beta1 is the v1beta1 version of the API.
- **MODEL'S PICK:** kube-apiserver Configuration (v1alpha1)  [`/docs/reference/config-api/apiserver-config.v1alpha1`](https://kubernetes.io/docs/reference/config-api/apiserver-config.v1alpha1)
  > Package v1alpha1 is the v1alpha1 version of the API.

**verdict:** fine, but the model essentially needed to know what alpha and beta meant to chose the correct one

## 34. kubernetes
Page: *Reference*, section *Config APIs*  [/docs/reference](https://kubernetes.io/docs/reference)

> **AuthenticationConfiguration**

- **LINK:** kube-apiserver Configuration (v1alpha1)  [`/docs/reference/config-api/apiserver-config.v1alpha1`](https://kubernetes.io/docs/reference/config-api/apiserver-config.v1alpha1)
  > Package v1alpha1 is the v1alpha1 version of the API.
- **MODEL'S PICK:** kube-apiserver Configuration (v1beta1)  [`/docs/reference/config-api/apiserver-config.v1beta1`](https://kubernetes.io/docs/reference/config-api/apiserver-config.v1beta1)
  > Package v1beta1 is the v1beta1 version of the API.

**verdict:** unsure, the oposite of the above error? How did this slip in?

## 35. kubernetes
Page: *Certificates and Certificate Signing Requests*, section *PodCertificateRequests*  [/docs/reference/access-authn-authz/certificate-signing-requests](https://kubernetes.io/docs/reference/access-authn-authz/certificate-signing-requests)

> unverifiedUserAnnotations: A map that allows the user to pass additional information to the signer implementation. It is copied verbatim from the userAnnotations field of the **podCertificate projected volume source**. Entries are subject to the same validation as object metadata annotations, with the addition that all keys must be domain-prefixed. No restrictions are placed on values, except an overall size limitation on the entire field. Other than these basic …

- **LINK:** Projected Volumes  [`/docs/concepts/storage/projected-volumes`](https://kubernetes.io/docs/concepts/storage/projected-volumes)
  > This document describes projected volumes in Kubernetes. Familiarity with volumes is suggested.
- **MODEL'S PICK:** Volumes  [`/docs/concepts/storage/volumes`](https://kubernetes.io/docs/concepts/storage/volumes)
  > Kubernetes volumes provide a way for containers in a Pod to access and share data via the filesystem. There are different kinds of volume that you can use for different purposes, such as:

**verdict:** fine

## 36. mdn
Page: *<input> HTML input element*, section *Client-side validation*  [/en-us/docs/web/html/reference/elements/input](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input)

> Client-side validation is useful, but it does not guarantee that the server will receive valid data. If the data must be in a specific format, always verify it also on the server-side, and return a **400 HTTP response** if the format is invalid.

- **LINK:** 400 Bad Request  [`/en-us/docs/web/http/reference/status/400`](https://developer.mozilla.org/en-us/docs/web/http/reference/status/400)
  > The HTTP 400 Bad Request client error response status code indicates that the server would not process the request due to something the server considered to be a client error. The reason for a 400 response is typically d
- **MODEL'S PICK:** HTTP response status codes  [`/en-us/docs/web/http/reference/status`](https://developer.mozilla.org/en-us/docs/web/http/reference/status)
  > HTTP response status codes indicate whether a specific HTTP request has been successfully completed. Responses are grouped in five classes:

**verdict:** fine

## 37. kubernetes
Page: *DIY: Create Your Own Cloud with Kubernetes (Part 3)*, (top of the page)  [/blog/2024/04/05/diy-create-your-own-cloud-with-kubernetes-part-3](https://kubernetes.io/blog/2024/04/05/diy-create-your-own-cloud-with-kubernetes-part-3)

> Previous discussions have covered preparing Kubernetes on bare metal and **how to turn Kubernetes into virtual machines management system**. This article concludes the series by explaining how, using all of the above, you can build a full-fledged managed Kubernetes and run virtual Kubernetes clusters with just a click.

- **LINK:** DIY: Create Your Own Cloud with Kubernetes (Part 2)  [`/blog/2024/04/05/diy-create-your-own-cloud-with-kubernetes-part-2`](https://kubernetes.io/blog/2024/04/05/diy-create-your-own-cloud-with-kubernetes-part-2)
  > Continuing our series of posts on how to build your own cloud using just the Kubernetes ecosystem. In the previous article , we explained how we prepare a basic Kubernetes distribution based on Talos Linux and Flux CD. I
- **MODEL'S PICK:** DIY: Create Your Own Cloud with Kubernetes (Part 3)  [`/blog/2024/04/05/diy-create-your-own-cloud-with-kubernetes-part-3`](https://kubernetes.io/blog/2024/04/05/diy-create-your-own-cloud-with-kubernetes-part-3)
  > Approaching the most interesting phase, this article delves into running Kubernetes within Kubernetes. Technologies such as Kamaji and Cluster API are highlighted, along with their integration with KubeVirt.

**verdict:** fine

## 38. gitlab
Page: *Troubleshooting SSH*, section *Error: Permission denied (publickey)*  [/user/ssh_troubleshooting](https://docs.gitlab.com/user/ssh_troubleshooting)

> Wrong private key being used: If you have **multiple local SSH keys**, verify the correct key is being used. SSH defaults to ~/.ssh/id_rsa or id_ed25519. You might need to define which key to use.

- **LINK:** Use SSH keys with GitLab  [`/user/ssh`](https://docs.gitlab.com/user/ssh)
  > Use SSH keys for secure authentication and communication with GitLab repositories.
- **MODEL'S PICK:** Advanced SSH key configuration  [`/user/ssh_advanced`](https://docs.gitlab.com/user/ssh_advanced)
  > Use SSH keys for secure authentication and communication with GitLab repositories.

**verdict:** fine

## 39. mdn
Page: *Basic native form controls*, section *Radio button*  [/en-us/docs/learn_web_development/extensions/forms/basic_native_form_controls](https://developer.mozilla.org/en-us/docs/learn_web_development/extensions/forms/basic_native_form_controls)

> Several radio buttons can be tied together. If they share the same value for their **name** attribute, they will be considered to be in the same group of buttons. Only one button in a given group may be checked at a time; this means that when one of them is checked all the others automatically get unchecked. When the form is sent, only the…

- **LINK:** <input> HTML input element  [`/en-us/docs/web/html/reference/elements/input`](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input)
  > The <input> HTML element is used to create interactive controls for web-based forms in order to accept data from the user; a wide variety of types of input data and control widgets are available, depending on the device 
- **MODEL'S PICK:** <input type="button"> HTML attribute value  [`/en-us/docs/web/html/reference/elements/input/button`](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input/button)
  > <input> elements of type button are rendered as push buttons, which can be programmed to control custom functionality anywhere on a webpage as required when assigned an event handler function (typically for the click eve

**verdict:** fine

## 40. mdn
Page: *clip-path CSS property*, section *Values*  [/en-us/docs/web/css/reference/properties/clip-path](https://developer.mozilla.org/en-us/docs/web/css/reference/properties/clip-path)

> : Uses the **border box** as the reference box.

- **LINK:** Shapes from box values  [`/en-us/docs/web/css/guides/shapes/from_box_values`](https://developer.mozilla.org/en-us/docs/web/css/guides/shapes/from_box_values)
  > A straightforward way to create a shape is to use a value from the CSS box model module. This article explains how to do this.
- **MODEL'S PICK:** CSS box model  [`/en-us/docs/web/css/guides/box_model`](https://developer.mozilla.org/en-us/docs/web/css/guides/box_model)
  > The CSS box model module defines the margin and padding properties, which along with the height , width and border properties , make up the CSS box model .

**verdict:** fine

## 41. mdn
Page: *CSS transitions*, section *Guides*  [/en-us/docs/web/css/guides/transitions](https://developer.mozilla.org/en-us/docs/web/css/guides/transitions)

> **Transitioning a popover** and transitioning a <dialog>

- **LINK:** overlay CSS property  [`/en-us/docs/web/css/reference/properties/overlay`](https://developer.mozilla.org/en-us/docs/web/css/reference/properties/overlay)
  > The overlay CSS property specifies whether an element appearing in the top layer (for example, a shown popover or modal <dialog> element) is actually rendered in the top layer. This property is only relevant within a lis
- **MODEL'S PICK:** Using the Popover API  [`/en-us/docs/web/api/popover_api/using`](https://developer.mozilla.org/en-us/docs/web/api/popover_api/using)
  > The Popover API provides developers with a standard, consistent, flexible mechanism for displaying popover content on top of other page content. Popover content can be controlled either declaratively using HTML attribute

**verdict:** fine

## 42. gitlab
Page: *GitLab container registry administration*, section *Container registry garbage collection*  [/administration/packages/container_registry](https://docs.gitlab.com/administration/packages/container_registry)

> If you use GitLab Geo, see **Garbage collection on Geo sites**.

- **LINK:** Container registry for a secondary site  [`/administration/geo/replication/container_registry`](https://docs.gitlab.com/administration/geo/replication/container_registry)
  > You can set up a container registry on your secondary Geo site that replicates container images from the one on the primary Geo site. This container image replication is used only for disaster recovery purposes.
- **MODEL'S PICK:** Geo  [`/administration/geo`](https://docs.gitlab.com/administration/geo)
  > Geographically distribute GitLab.

**verdict:** fine

## 43. mdn
Page: *<input type="search"> HTML attribute value*, section *Search form labels and accessibility*  [/en-us/docs/web/html/reference/elements/input/search](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input/search)

> This could, however, cause confusion for screen reader users, as they will not receive any verbal indication of what the search input is. One way around this that won't impact your visual design is to use **landmark elements**.

- **LINK:** ARIA: landmark role  [`/en-us/docs/web/accessibility/aria/reference/roles/landmark_role`](https://developer.mozilla.org/en-us/docs/web/accessibility/aria/reference/roles/landmark_role)
  > A landmark is an important subsection of a page. The landmark role is an abstract superclass for the aria role values for sections of content that are important enough that users will likely want to be able to navigate d
- **MODEL'S PICK:** <input> HTML input element  [`/en-us/docs/web/html/reference/elements/input`](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input)
  > The <input> HTML element is used to create interactive controls for web-based forms in order to accept data from the user; a wide variety of types of input data and control widgets are available, depending on the device 

**verdict:** fine

## 44. mdn
Page: *log.entryAdded event*, section *Common fields*  [/en-us/docs/web/webdriver/reference/bidi/modules/log/entryadded](https://developer.mozilla.org/en-us/docs/web/webdriver/reference/bidi/modules/log/entryadded)

> : An object that identifies the **realm** where the log entry was created. It contains the following fields:

- **LINK:** script module  [`/en-us/docs/web/webdriver/reference/bidi/modules/script`](https://developer.mozilla.org/en-us/docs/web/webdriver/reference/bidi/modules/script)
  > The script module contains commands and events for executing JavaScript and managing realms in the browser.
- **MODEL'S PICK:** WebDriver BiDi modules  [`/en-us/docs/web/webdriver/reference/bidi/modules`](https://developer.mozilla.org/en-us/docs/web/webdriver/reference/bidi/modules)
  > The WebDriver BiDi protocol is organized into modules. Each module represents a collection of related commands and events used in specific browser automation cases.

**verdict:** fine

## 45. mdn
Page: *<input type="image"> HTML attribute value*, section *Using the x and y data points*  [/en-us/docs/web/html/reference/elements/input/image](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input/image)

> When you click on the image to submit the form, you'll see the data appended to the URL as parameters, such as ?x=52&y=55. If the image input has a **name** attribute, then the specified name is prefixed to each coordinate entry's name with a dot separator. For example, if the name were position, then the returned coordinates would be formatted in the URL as ?position.x=52&position.y=55.

- **LINK:** <input> HTML input element  [`/en-us/docs/web/html/reference/elements/input`](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input)
  > The <input> HTML element is used to create interactive controls for web-based forms in order to accept data from the user; a wide variety of types of input data and control widgets are available, depending on the device 
- **MODEL'S PICK:** <form> HTML form element  [`/en-us/docs/web/html/reference/elements/form`](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/form)
  > The <form> HTML element represents a document section containing interactive controls for submitting information.

**verdict:** fine

## 46. mdn
Page: *prefers-color-scheme CSS media feature*, (top of the page)  [/en-us/docs/web/css/reference/at-rules/@media/prefers-color-scheme](https://developer.mozilla.org/en-us/docs/web/css/reference/at-rules/@media/prefers-color-scheme)

> The prefers-color-scheme CSS **media feature** is used to detect if a user has requested light or dark color themes. A user indicates their preference through an operating system setting (e.g., light or dark mode) or a user agent setting.

- **LINK:** Using media queries  [`/en-us/docs/web/css/guides/media_queries/using`](https://developer.mozilla.org/en-us/docs/web/css/guides/media_queries/using)
  > Media queries allow you to apply CSS styles depending on a device's media type (such as print vs. screen) or other features or characteristics such as screen resolution or orientation, aspect ratio, browser viewport widt
- **MODEL'S PICK:** @media CSS at-rule  [`/en-us/docs/web/css/reference/at-rules/@media`](https://developer.mozilla.org/en-us/docs/web/css/reference/at-rules/@media)
  > The @media CSS at-rule can be used to apply part of a style sheet based on the result of one or more media queries . With it, you specify a media query and a block of CSS to apply to the document if and only if the media

**verdict:** unsure, either could be fine

## 47. gitlab
Page: *Testing best practices*, section *Test slowness*  [/development/testing_guide/best_practices](https://docs.gitlab.com/development/testing_guide/best_practices)

> GitLab has a massive test suite that, without **parallelization**, can take hours to run. It's important that we make an effort to write tests that are accurate and effective as well as fast.

- **LINK:** Pipelines for the GitLab project  [`/development/pipelines`](https://docs.gitlab.com/development/pipelines)
  > Pipelines for gitlab-org/gitlab (as well as the dev instance's) are configured in the usual .gitlab-ci.yml which itself includes files under .gitlab/ci/ for easier maintenance.
- **MODEL'S PICK:** CI/CD pipelines  [`/ci/pipelines`](https://docs.gitlab.com/ci/pipelines)
  > Configuration, automation, stages, schedules, and efficiency.

**verdict:** fine, no mention of parallelization in the model's pick

## 48. mdn
Page: *CSS error handling*, section *See also*  [/en-us/docs/web/css/guides/syntax/error_handling](https://developer.mozilla.org/en-us/docs/web/css/guides/syntax/error_handling)

> **Syntax** guide

- **LINK:** Introduction to CSS syntax: declarations, rulesets, and statements  [`/en-us/docs/web/css/guides/syntax/introduction`](https://developer.mozilla.org/en-us/docs/web/css/guides/syntax/introduction)
  > The basic goal of the Cascading Stylesheet ( CSS ) language is to allow a browser engine to paint elements of the page with specific features, like colors, positioning, or decorations. The CSS syntax reflects this goal a
- **MODEL'S PICK:** CSS syntax  [`/en-us/docs/web/css/guides/syntax`](https://developer.mozilla.org/en-us/docs/web/css/guides/syntax)
  > The CSS syntax module describes, in general terms, the structure and syntax of cascading stylesheets, or CSS. It defines CSS as the language for describing the rendering of structured documents (such as HTML and XML), on

**verdict:** unsure, either could be fine

## 49. mdn
Page: *<input> HTML input element*, section *Individual attributes*  [/en-us/docs/web/html/reference/elements/input](https://developer.mozilla.org/en-us/docs/web/html/reference/elements/input)

> …kbox type, it indicates that the checkbox is checked by default (when the page loads). It does not indicate whether this checkbox is currently checked: if the checkbox's state is changed, this content attribute does not reflect the change. (Only the **HTMLInputElement's checked IDL attribute** is updated.)

- **LINK:** HTMLInputElement  [`/en-us/docs/web/api/htmlinputelement`](https://developer.mozilla.org/en-us/docs/web/api/htmlinputelement)
  > The HTMLInputElement interface provides special properties and methods for manipulating the options, layout, and presentation of <input> elements.
- **MODEL'S PICK:** HTMLInputElement: checked property  [`/en-us/docs/web/api/htmlinputelement/checked`](https://developer.mozilla.org/en-us/docs/web/api/htmlinputelement/checked)
  > The checked property of the HTMLInputElement interface specifies the current checkedness of the element; that is, whether the form control is checked or not.

**verdict:** unsure, leaning towards mislink

## 50. gitlab
Page: *AI features based on 3rd-party integrations*, section *Help*  [/development/ai_features](https://docs.gitlab.com/development/ai_features)

> Learn how to **add foundational chat agents** to GitLab Duo.

- **LINK:** Managing foundational agents  [`/development/ai_features/foundational_chat_agents`](https://docs.gitlab.com/development/ai_features/foundational_chat_agents)
  > Foundational agents are specialized agents that are created and maintained by GitLab, providing more accurate responses for specific use cases. These agents are available by default on any place chat and GitLab Duo chat 
- **MODEL'S PICK:** Foundational agents  [`/user/duo_agent_platform/agents/foundational_agents`](https://docs.gitlab.com/user/duo_agent_platform/agents/foundational_agents)
  > Foundational agents are specialized AI assistants that extend the capabilities of GitLab Duo Chat with domain-specific expertise and context awareness.

**verdict:** unsure, isn't this leaked from the change in gitlab where they got rid of all mentions of agents?
