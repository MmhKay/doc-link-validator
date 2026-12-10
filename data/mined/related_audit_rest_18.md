# Parent/child relinks: the other 18 that pass the restructuring filters

The rest of the 38 `related` relinks that pass the filters (`related_audit_20.md` has the first 20, picked as the
most suspicious; 13 were mistakes). Together they give the count. Shuffled (seed 20261201), 1 December 2026.

Was the OLD link a mistake the author fixed? Replace the `?` after **verdict:** with `mistake` (the old target
misled the reader), `preference` (the old target was fine; the author preferred a more/less specific page),
`unsure`, or `drop` (not a real relink). Notes after the verdict are welcome.

## 1. mdn, fixed to the child (more specific)
Page: *Handling common JavaScript problems*, section *Performance issues*

> …tions can be really costly for performance. A lot of JavaScript libraries provide animation capabilities programmed by JavaScript, but it is much more cost effective to do the animations via native browser features like **CSS Animations** (or the nascent Web Animations API) than JavaScript. Read Brian Birtles' Animating like you just don't care with Element.animate for some really useful theory on why animation is expensive, tips on how to improve animat…

- **OLD:** CSS animations  `/en-us/docs/web/css/css_animations`
  > The CSS animations module lets you animate the values of CSS properties, such as background-position and transform, over time by using keyframes. Each keyframe describes how the animated element should render at a given …
- **NEW:** Using CSS animations  `/en-us/docs/web/css/css_animations/using_css_animations`
  > CSS animations make it possible to animate transitions from one CSS style configuration to another. Animations consist of two components, a style describing the CSS animation and a set of keyframes that indicate the star…
- Commit ae59159070 (2023-07-02): "chore: remove references to Modernizr (#27458)"; 0 other relinks in the commit

**verdict:** preference

## 2. gitlab, fixed to the child (more specific)
Page: *GitLab Duo Workflow*, section *Prerequisites*

> **GitLab Duo must be turned on**.

- **OLD:** GitLab Duo  `/user/gitlab_duo`
  > AI-native features and functionality.
- **NEW:** Control GitLab Duo availability  `/user/gitlab_duo/turn_on_off`
  > GitLab Duo features that are generally available are automatically turned on for all users that have access.
- Commit 4846d6b9ad (2025-05-06): "Small link update"; 0 other relinks in the commit

**verdict:** mistake

## 3. kubernetes, fixed to the child (more specific)
Page: *Deprecated API Migration Guide*, section *Migrate to non-deprecated APIs*

> Note that this may use non-ideal default values. To learn more about a specific resource, check the Kubernetes **api reference**.

- **OLD:** Reference → section *API Reference*  `/docs/reference#api-reference`
  > This section of the Kubernetes documentation contains references.
- **NEW:** Kubernetes API  `/docs/reference/kubernetes-api`
  > This page is a stub.
- Commit ec4df0f2cf (2021-02-14): "Address review comments"; 0 other relinks in the commit

**verdict:** unsure, not enough context to know the difference between #api-reference and kubernetes-api

## 4. gitlab, fixed to the grandchild or deeper (more specific)
Page: **, section *Deploy boards (deprecated) (FREE ALL)*

> WARNING: This feature was deprecated in GitLab 14.5. An epic exists to add this functionality to the **agent**.

- **OLD:** Use GitLab (FREE ALL)  `/user`
  > Get to know the GitLab end-to-end workflow. Configure permissions, organize your work, create and secure your application, and analyze its performance. Report on team productivity throughout the process.
- **NEW:** Connecting a Kubernetes cluster with GitLab  `/user/clusters/agent`
  > You can connect your Kubernetes cluster with GitLab to deploy, manage, and monitor your cloud-native solutions.
- Commit ba7c736523 (2023-09-08): "Copy edit top half of jenkins migration doc"; 0 other relinks in the commit

**verdict:** mistake, `[agent](../index.md)` resolves to /user: a relative-path slip for ../clusters/agent/  
(was: mistake; revised 2 December 2026 after the history check)

## 5. gitlab, fixed to the parent (more general)
Page: *Ask GitLab Duo Chat*, section *Explain selected code*

> **Use GitLab Duo Chat in VS Code**.

- **OLD:** GitLab Duo Chat (Agentic) → section *Use GitLab Duo Chat in VS Code*  `/user/gitlab_duo_chat/agentic_chat#use-gitlab-duo-chat-in-vs-code`
  > The availability of this feature is controlled by feature flags. For more information, see the history.
- **NEW:** GitLab Duo Chat (Classic) → section *Use GitLab Duo Chat in VS Code*  `/user/gitlab_duo_chat#use-gitlab-duo-chat-in-vs-code`
  > GitLab Duo Chat (Classic) is an AI assistant that accelerates development with contextual, conversational AI. Chat:
- Commit 5ad6b04e1c (2026-01-21): "Remove Agentic Chat mentions from Examples"; 1 other relink in the commit

**verdict:** content_update, Agentic Chat mentions removed (product change)  
(was: content_update; revised 2 December 2026 after the history check)

## 6. gitlab, fixed to the child (more specific)
Page: **, section *Unsupported features in FIPS mode*

> **Dynamic Application Security Testing (DAST)** supports a reduced set of analyzers. Browser-based and proxy-based analyzers are not available in FIPS mode today, however DAST API and DAST API Fuzzing images are available.

- **OLD:** Dynamic Application Security Testing (DAST) (ULTIMATE)  `/user/application_security/dast`
  > If you deploy your web application into a new environment, your application may become exposed to new types of attacks. For example, misconfigurations of your application server or incorrect assumptions about security co…
- **NEW:** DAST proxy-based analyzer (ULTIMATE)  `/user/application_security/dast/proxy-based`
  > The DAST proxy-based analyzer can be added to your GitLab CI/CD pipeline. This helps you discover vulnerabilities in web applications that do not use JavaScript heavily. For applications that do, see the DAST browser-bas…
- Commit 9d9d388991 (2023-06-27): "Remove DAST from FIPS unsupported features"; 0 other relinks in the commit

**verdict:** content_update, DAST removed from the FIPS unsupported features (product change)  
(was: content_update; revised 2 December 2026 after the history check)

## 7. gitlab, fixed to the parent (more general)
Page: **, section *Elasticsearch*

> Before updating GitLab, confirm advanced search migrations are complete by **checking for pending advanced search migrations**.

- **OLD:** Check for background migrations before upgrading  `/update/background_migrations`
  > Certain releases may require different migrations to be finished before you update to the newer version.
- **NEW:** Upgrading GitLab (FREE SELF) → section *Checking for pending advanced search migrations*  `/update#checking-for-pending-advanced-search-migrations`
  > Upgrading GitLab is a relatively straightforward process, but the complexity can increase based on the installation method you have used, how old your GitLab version is, if you're upgrading to a major version, and so on.
- Commit e8c08e9ca6 (2023-03-22): "Update link for Elasticsearch pending migration check"; 0 other relinks in the commit

**verdict:** mistake, the anchor is the heading of the new section, which existed when the link was written  
(was: mistake; revised 2 December 2026 after the history check)

## 8. kubernetes, fixed to the parent (more general)
Page: *Windows containers in Kubernetes*, section *Getting help and troubleshooting*

> Your main source of help for troubleshooting your Kubernetes cluster should start with the **Troubleshooting** page.

- **OLD:** Troubleshooting Clusters  `/docs/tasks/debug/debug-cluster`
  > Debugging common cluster issues.
- **NEW:** Monitoring, Logging, and Debugging  `/docs/tasks/debug`
  > Set up monitoring and logging to troubleshoot a cluster, or debug a containerized application.
- Commit d1076700c7 (2022-04-27): "Fixed all hyperlinks of the task "Monitoring, Logging, and Debugging" in all pages."; 3 other relinks in the commit

**verdict:** drop, written during the follow-up of the 2022-04-26 debug section reorganisation (#32823); the commit also rewrites _redirects  
(was: drop; revised 2 December 2026 after the history check)

## 9. docker, fixed to the grandchild or deeper (more specific)
Page: *Single sign-on overview*, section *Next steps*

> Read the FAQs **FAQs**.

- **OLD:** FAQs  `/manuals/security/faqs`
  > This page is a stub.
- **NEW:** General SSO FAQs  `/manuals/security/faqs/single-sign-on/faqs`
  > Frequently asked questions about Docker single sign-on
- Commit 09af49ea6b (2025-09-17): "faq fix (#23416)"; 0 other relinks in the commit

**verdict:** mistake

## 10. gitlab, fixed to the parent (more general)
Page: *Ask GitLab Duo Chat*, section *Write tests in the IDE*

> For more information, see **Use GitLab Duo Chat in VS Code**.

- **OLD:** GitLab Duo Chat (Agentic) → section *Use GitLab Duo Chat in VS Code*  `/user/gitlab_duo_chat/agentic_chat#use-gitlab-duo-chat-in-vs-code`
  > The availability of this feature is controlled by feature flags. For more information, see the history.
- **NEW:** GitLab Duo Chat (Classic) → section *Use GitLab Duo Chat in VS Code*  `/user/gitlab_duo_chat#use-gitlab-duo-chat-in-vs-code`
  > GitLab Duo Chat (Classic) is an AI assistant that accelerates development with contextual, conversational AI. Chat:
- Commit 5ad6b04e1c (2026-01-21): "Remove Agentic Chat mentions from Examples"; 1 other relink in the commit

**verdict:** content_update, same commit as 5  
(was: content_update; revised 2 December 2026 after the history check)

## 11. kubernetes, fixed to the child (more specific)
Page: *Example: Deploying WordPress and MySQL with Persistent Volumes* (top of the page)

> Learn more about **Introspection and Debugging**

- **OLD:** Troubleshooting Applications  `/docs/tasks/debug/debug-application`
  > Debugging common containerized application issues.
- **NEW:** Debug Running Pods  `/docs/tasks/debug/debug-application/debug-running-pod`
  > This page explains how to debug Pods running (or crashing) on a Node.
- Commit d1076700c7 (2022-04-27): "Fixed all hyperlinks of the task "Monitoring, Logging, and Debugging" in all pages."; 3 other relinks in the commit

**verdict:** drop, same commit and reorganisation as 8  
(was: drop; revised 2 December 2026 after the history check)

## 12. gitlab, fixed to the child (more specific)
Page: **, section *Objects are not included in GitLab backups*

> As noted in **the backup documentation**, objects are not included in GitLab backups. You can enable backups with your object storage provider instead.

- **OLD:** Back up and restore GitLab  `/administration/backup_restore`
  > DETAILS: Tier: Free, Premium, Ultimate Offering: Self-managed
- **NEW:** Back up GitLab → section *Object storage*  `/administration/backup_restore/backup_gitlab#object-storage`
  > DETAILS: Tier: Free, Premium, Ultimate Offering: Self-managed
- Commit 5f47e11c29 (2024-06-07): "Update link to backup documentation in object storage docs"; 0 other relinks in the commit

**verdict:** mistake  
(was: mistake; revised 2 December 2026 after the history check)

## 13. mdn, fixed to the child (more specific)
Page: *try...catch*, section *Description*

> You can also use the try statement to handle JavaScript exceptions. See the **JavaScript Guide** for more information on JavaScript exceptions.

- **OLD:** JavaScript Guide  `/en-us/docs/web/javascript/guide`
  > The JavaScript Guide shows you how to use JavaScript and gives an overview of the language. If you need exhaustive information about a language feature, have a look at the JavaScript reference .
- **NEW:** Control flow and error handling → section *Exception handling statements*  `/en-us/docs/web/javascript/guide/control_flow_and_error_handling#exception_handling_statements`
  > JavaScript supports a compact set of statements, specifically control flow statements, that you can use to incorporate a great deal of interactivity in your application. This chapter provides an overview of these stateme…
- Commit f3a1d16249 (2023-05-24): "More clearly explain catch binding scope (#20428)"; 0 other relinks in the commit

**verdict:** mistake

## 14. mdn, fixed to the child (more specific)
Page: *CSS: Cascading Style Sheets*, section *Reference*

> Animation, **transitions**, and transforms

- **OLD:** CSS transitions  `/en-us/docs/web/css/guides/transitions`
  > The CSS transitions module specifies functionality for creating gradual transitions between different CSS property values. The behavior of these transitions can be controlled by specifying their easing function, duration…
- **NEW:** Using CSS transitions  `/en-us/docs/web/css/guides/transitions/using`
  > CSS transitions provide a way to control animation speed when changing CSS properties. Instead of having property changes take effect immediately, you can cause the changes in a property to take place over a period of ti…
- Commit d1f3f17917 (2025-12-21): "Fix CSS, HTML, and HTTP landing pages to match sidebar content and order (#42460)"; 1 other relink in the commit

**verdict:** preference, commit message says it is reorganizing to match sidebar

## 15. mdn, fixed to the child (more specific)
Page: *CSS: Cascading Style Sheets*, section *Reference*

> Animation, transitions, and **transforms**

- **OLD:** CSS transforms  `/en-us/docs/web/css/guides/transforms`
  > The CSS transforms module defines how elements styled with CSS can be transformed in two-dimensional or three-dimensional space.
- **NEW:** Using CSS transforms  `/en-us/docs/web/css/guides/transforms/using`
  > By modifying the coordinate space, CSS transforms change the shape and position of the affected content without disrupting the normal document flow. This guide provides an introduction to using transforms.
- Commit d1f3f17917 (2025-12-21): "Fix CSS, HTML, and HTTP landing pages to match sidebar content and order (#42460)"; 1 other relink in the commit

**verdict:** preference

## 16. gitlab, fixed to the child (more specific)
Page: **, section *Use a GitLab.com component in a self-managed instance*

> **Create a mirror of the component project** in the new group.

- **OLD:** Repository mirroring  `/user/project/repository/mirror`
  > Use repository mirroring to push or pull the contents of a Git repository into another repository.
- **NEW:** Pull from a remote repository  `/user/project/repository/mirror/pull`
  > Create a pull mirror to pull changes from a remote repository into GitLab, and keep your copy of it up-to-date.
- Commit e5c8f35d3e (2024-05-03): "Update self-hosted component usage docs"; 0 other relinks in the commit

**verdict:** mistake

## 17. docker, fixed to the child (more specific)
Page: *Advanced configuration options for ECI*, section *Docker socket mount permissions*

> This can be done via the Docker Socket mount permissions section in the **admin-settings.json** file. For example:

- **OLD:** What is Settings Management?  `/manuals/security/for-admins/hardened-desktop/settings-management`
  > Understand how Settings Management works, who it is for, and what the benefits are
- **NEW:** Configure Settings Management with a JSON file  `/manuals/security/for-admins/hardened-desktop/settings-management/configure-json-file`
  > How to configure Settings Management for Docker Desktop
- Commit b26161d3f2 (2024-11-28): "ENGDOCS-2324 (#21475)"; 0 other relinks in the commit

**verdict:** mistake, since the context was refering to a specific task the user can perform, so it should link to a guide or function/element description

## 18. kubernetes, fixed to the child (more specific)
Page: *Controllers* (top of the page)

> Discover some of the basic **Kubernetes objects**

- **OLD:** Working with Kubernetes Objects  `/docs/concepts/overview/working-with-objects`
  > Kubernetes objects are persistent entities in the Kubernetes system. Kubernetes uses these entities to represent the state of your cluster. Learn about the Kubernetes object model and how to work with these objects.
- **NEW:** Understanding Kubernetes Objects  `/docs/concepts/overview/working-with-objects/kubernetes-objects`
  > This page explains how Kubernetes objects are represented in the Kubernetes API, and how you can express them in .yaml format.
- Commit 4caacbaf6b (2020-08-21): "Update links to k8s control plane and k8s objects on controller page"; 1 other relink in the commit

**verdict:** unsure
