# Parent/child relinks: 20 of the 38 that pass the restructuring filters

Mining gives a relink to the old target's parent or child the verdict `related` and never treats it as a mistake.
Of the 102, 64 were removed by the filters that `mislink_*` relinks get (target page edited in the same commit 36,
corrected page newer than the link 13, old target split into 2+ pages in the commit 9, editorial message 3, reverted 3).
These 20 are the most suspicious of the other 38: the 8 whose commit message speaks of fixing a link, and the 12 whose
anchor reads most like the new title rather than the old one. They are picked to look like mistakes, so they show
whether the kind exists, not how common it is. Shuffled (seed 20261201), 1 December 2026.

Was the OLD link a mistake the author fixed? Replace the `?` after **verdict:** with `mistake` (the old target
misled the reader), `preference` (the old target was fine; the author preferred a more/less specific page) or
`unsure`. Notes after the verdict are welcome.

## 1. mdn, fixed to the parent (more general)
Page: *Document: images property* (top of the page)

> The images read-only property of the Document interface returns a collection of the **images** in the current HTML document.

- **OLD:** HTMLImageElement: Image() constructor  `/en-us/docs/web/api/htmlimageelement/image`
  > The Image() constructor creates a new HTMLImageElement instance. It is functionally equivalent to document.createElement('img').
- **NEW:** HTMLImageElement  `/en-us/docs/web/api/htmlimageelement`
  > The HTMLImageElement interface represents an HTML <img> element, providing the properties and methods used to manipulate image elements.
- Commit 0af9a58917 (2024-05-20): "Improve `Web/API/Document/images` (#33659)"; 0 other relinks in the commit

**verdict:** mistake, the anchor should link to a general description for what "images in HTML" are referring to, not a related function

## 2. mdn, fixed to the parent (more general)
Page: *background-repeat*, section *See also*

> **CSS backgrounds and borders** module

- **OLD:** Using multiple backgrounds  `/en-us/docs/web/css/guides/backgrounds_and_borders/using_multiple_backgrounds`
  > You can apply multiple backgrounds to elements. These are layered atop one another with the first background you provide on top and the last background listed in the back. Only the last background can include a backgroun…
- **NEW:** CSS backgrounds and borders  `/en-us/docs/web/css/guides/backgrounds_and_borders`
  > The CSS backgrounds and borders module provides properties for adding backgrounds, borders, rounded corners, and box shadows to elements.
- Commit 1b3165b171 (2025-12-09): "Fix a link target (#42311)"; 0 other relinks in the commit

**verdict:** mistake, the anchor seems to be a section title rather than a sentence in a paragraph and those usually link to more general pages than specific ones

## 3. docker, fixed to the child (more specific)
Page: *Single sign-on overview*, section *What's next?*

> Explore the **FAQs**

- **OLD:** Single sign-on  `/manuals/security/faqs/single-sign-on`
  > This page is a stub.
- **NEW:** General FAQs on SSO  `/manuals/security/faqs/single-sign-on/faqs`
  > Single sign-on FAQs
- Commit 5c6219a3ce (2025-07-09): "fix link"; 0 other relinks in the commit

**verdict:** mistake

## 4. gitlab, fixed to the child (more specific)
Page: *GitLab Duo Agent Platform*, section *Related topics*

> **GitLab Duo Agentic Chat**

- **OLD:** GitLab Duo Chat  `/user/gitlab_duo_chat`
  > GitLab Duo Chat is an AI assistant that accelerates development with contextual, conversational AI. Chat:
- **NEW:** GitLab Duo Agentic Chat  `/user/gitlab_duo_chat/agentic_chat`
  > The availability of this feature is controlled by feature flags. For more information, see the history.
- Commit eafdfda08b (2025-08-12): "Correct link to Agentic Chat"; 0 other relinks in the commit

**verdict:** preference, likely part of removing mention of agentic chat

## 5. gitlab, fixed to the parent (more general)
Page: **, section *Prerequisites*

> Be assigned a **custom role** with the admin_compliance_framework custom permission.

- **OLD:** Available custom permissions  `/user/custom_roles/abilities`
  > The following permissions are available. You can add these permissions in any combination to a base role to create a custom role.
- **NEW:** Custom roles  `/user/custom_roles`
  > DETAILS: Tier: Ultimate Offering: GitLab.com, Self-managed, GitLab Dedicated
- Commit aac75d2f7e (2024-06-12): "Remove unneeded path from links"; 0 other relinks in the commit

**verdict:** mistake

## 6. kubernetes, fixed to the parent (more general)
Page: *Contribute to Kubernetes docs*, section *Getting started*

> Make sure you understand the basic processes for **opening a pull request** and reviewing changes.

- **OLD:** Opening a pull request  `/docs/contribute/new-content/open-a-pr`
  > Code developers : If you are documenting a new feature for an upcoming Kubernetes release, see Document a new feature .
- **NEW:** Contributing new content  `/docs/contribute/new-content`
  > This page is a stub.
- Commit 4846167e7f (2020-04-14): "Fix link to new PR page"; 0 other relinks in the commit

**verdict:** drop it, pretty sure the new link is a redirect stub

## 7. mdn, fixed to the child (more specific)
Page: *Equality comparisons and sameness*, section *When to use Object.is() versus triple equals*

> …ially regarding property descriptors, when it is desirable for your work to mirror some of the characteristics of Object.defineProperty. If your use case does not require this, it is suggested to avoid Object.is and use **===** instead. Even if your requirements involve having comparisons between two NaN values evaluate to true, generally it is easier to special-case the NaN checks (using the isNaN method available from previous versions of EC…

- **OLD:** Expressions and operators  `/en-us/docs/web/javascript/reference/operators`
  > This chapter documents all the JavaScript language operators, expressions and keywords.
- **NEW:** Strict equality (===)  `/en-us/docs/web/javascript/reference/operators/strict_equality`
  > The strict equality ( === ) operator checks whether its two operands are equal, returning a Boolean result. Unlike the equality operator, the strict equality operator always considers operands of different types to be di…
- Commit 8e11849243 (2023-10-08): "Fix linking `===` to `Strict_equality` operator page (#29526)"; 0 other relinks in the commit

**verdict:** mistake

## 8. gitlab, fixed to the child (more specific)
Page: **, section *The .gitlab-ci.yml file*

> View all the possible keywords that you can use in the .gitlab-ci.yml file in the **CI/CD YAML syntax reference**.

- **OLD:** GitLab Docs  `/`
  > Learn how to use and administer GitLab, the most scalable Git-based fully integrated platform for software development.
- **NEW:** CI/CD YAML syntax reference (FREE ALL)  `/ci/yaml`
  > This document lists the configuration options for the GitLab .gitlab-ci.yml file. This file is where you define the CI/CD jobs that make up your pipeline.
- Commit 0ad3a3af44 (2024-01-10): "Updates link to reference doc"; 0 other relinks in the commit

**verdict:** mistake, the docs home page as a placeholder misleads the reader  
(was: mistake; revised 2 December 2026 after the history check)

## 9. docker, fixed to the parent (more general)
Page: *Networking with standalone containers* (top of the page)

> …s series of tutorials deals with networking for standalone Docker containers. For networking with swarm services, see Networking with swarm services. If you need to learn more about Docker networking in general, see the **overview**.

- **OLD:** Tutorials  `/manuals/engine/network/tutorials`
  > This page is a stub.
- **NEW:** Networking overview  `/manuals/engine/network`
  > Learn how networking works from the container's point of view
- Commit 458ca8b842 (2025-04-15): "network link"; 0 other relinks in the commit

**verdict:** preference, the wording of the sentence makes either option acceptable

## 10. mdn, fixed to the parent (more general)
Page: *Build your own function*, section *The basic function*

> The first line selects the <body> element by using the DOM API to get the body property of the global **document** object, and assigning that to a constant called body, so we can do things to it later on:

- **OLD:** Document: body property  `/en-us/docs/web/api/document/body`
  > The Document.body property represents the <body> or <frameset> node of the current document, or null if no such element exists.
- **NEW:** Document  `/en-us/docs/web/api/document`
  > The Document interface represents any web page loaded in the browser and serves as an entry point into the web page's content, which is the DOM tree .
- Commit c529f2672b (2026-10-06): "Remove unneeded learning-area refs from js materials (#45084)"; 0 other relinks in the commit

**verdict:** mistake, while <body> is mentioned in the context, the anchor text is referring to a global document object

## 11. docker, fixed to the child (more specific)
Page: *Docker Model Runner*, section *Run a model*

> Use the **docker model run command**.

- **OLD:** About these files  `/reference/cli/docker`
  > The files in this directory are stub files which include the file /_includes/cli.md , which parses YAML files generated from the docker/cli repository. The YAML files are parsed into output files like </reference/cli/doc…
- **NEW:** docker model run  `/reference/cli/docker/model/run`
  > This page is a stub.
- Commit c789f6dae6 (2025-06-17): "fix: link to model commands"; 1 other relink in the commit

**verdict:** mistake

## 12. mdn, fixed to the child (more specific)
Page: *::part()* (top of the page)

> The ::part CSS pseudo-element represents any element within a shadow tree that has a matching **part** attribute.

- **OLD:** Global attributes → section *part*  `/en-us/docs/web/html/global_attributes#part`
  > Global attributes are attributes common to all HTML elements; they can be used on all elements, though they may have no effect on some elements.
- **NEW:** part  `/en-us/docs/web/html/global_attributes/part`
  > The part global attribute contains a space-separated list of the part names of the element. Part names allows CSS to select and style specific elements in a shadow tree via the ::part pseudo-element.
- Commit 3a970f7ba1 (2024-09-13): "fix(css): add more info to the ::part() page (#35509)"; 0 other relinks in the commit

**verdict:** preference

## 13. docker, fixed to the child (more specific)
Page: *Set up SCIM provisioning*, section *Set up role mapping*

> You can assign **Docker roles** to users by adding optional SCIM attributes in your IdP. These attributes override default role and team values set in your SSO configuration.

- **OLD:** Docker organization roles and permissions  `/manuals/security/roles-and-permissions`
  > Choose core or custom roles to control access to repositories, teams, and organization settings
- **NEW:** Docker core roles and permissions  `/manuals/security/roles-and-permissions/core-roles`
  > Compare Member, Editor, and Owner permissions across Docker products
- Commit 7d21e44b01 (2026-10-05): "Refresh provisioning overview page (#26172)"; 2 other relinks in the commit

**verdict:** mistake

## 14. gitlab, fixed to the child (more specific)
Page: *Data residency and high availability*, section *Related topics*

> **Create your GitLab Dedicated instance**

- **OLD:** Administer GitLab Dedicated  `/administration/dedicated`
  > Get started with GitLab Dedicated.
- **NEW:** Create your GitLab Dedicated instance  `/administration/dedicated/create_instance`
  > Complete the Switchboard onboarding process to create and access your GitLab Dedicated instance.
- Commit 66978d1989 (2026-03-12): "Mark Middle East regions unavailable due to infrastructure disruptions"; 0 other relinks in the commit

**verdict:** mistake

## 15. mdn, fixed to the child (more specific)
Page: *Video player styling basics* (top of the page)

> In the previous **Cross browser video player article** we described how to build a cross-browser HTML video player using the Media and Fullscreen APIs. This follow-up article looks at how to style this custom player, including making it responsive.

- **OLD:** Web media technologies  `/en-us/docs/web/media`
  > Over the years, the Web's ability to present, create, and manage audio, video, and other media has grown at an increasing pace. Today, there are a large number of APIs available, as well as HTML elements, DOM interfaces,…
- **NEW:** Creating a cross-browser video player  `/en-us/docs/web/media/audio_and_video_delivery/cross_browser_video_player`
  > This article describes a simple HTML video player that uses the Media and Fullscreen APIs and works across most major desktop and mobile browsers. As well as working fullscreen, the player features custom controls rather…
- Commit edd12a268c (2024-04-23): "Fix incorrect link (#33222)"; 0 other relinks in the commit

**verdict:** mistake

## 16. mdn, fixed to the child (more specific)
Page: *Element.animate()*, section *Parameters*

> : Either an integer representing the animation's duration (in milliseconds), or an Object containing one or more timing properties described in the **KeyframeEffect() options parameter** and/or the following options:

- **OLD:** KeyframeEffect  `/en-us/docs/web/api/keyframeeffect`
  > The KeyframeEffect interface of the Web Animations API lets us create sets of animatable properties and values, called keyframes. These can then be played using the Animation() constructor.
- **NEW:** KeyframeEffect() → section *Parameters*  `/en-us/docs/web/api/keyframeeffect/keyframeeffect#parameters`
  > The KeyframeEffect() constructor of the Web Animations API returns a new KeyframeEffect object instance, and also allows you to clone an existing keyframe effect object instance.
- Commit bd7d994f30 (2022-03-04): "Fix Element.animate hyperlink (#13480) (#13481)"; 0 other relinks in the commit

**verdict:** mistake

## 17. gitlab, fixed to the child (more specific)
Page: **, section *Create a Jira issue for a vulnerability*

> **Enable Jira integration**. The Enable Jira issue creation from vulnerabilities option must be selected as part of the configuration.

- **OLD:** Jira (FREE ALL)  `/integration/jira`
  > If your organization uses Jira , you can migrate your issues from Jira to GitLab . If you want to continue to use Jira, you can integrate Jira with GitLab instead.
- **NEW:** Jira issue integration (FREE ALL)  `/integration/jira/configure`
  > The Jira issue integration connects one or more GitLab projects to a Jira instance. You can host the Jira instance yourself or in Jira Cloud . The supported Jira versions are 6.x , 7.x , 8.x , and 9.x .
- Commit 3e5f8a4166 (2023-11-03): "Docs change from index.md to configure.md"; 0 other relinks in the commit

**verdict:** mistake

## 18. mdn, fixed to the child (more specific)
Page: *ARIA: tabpanel role*, section *See Also*

> **ARIA tablist role**

- **OLD:** WAI-ARIA Roles  `/en-us/docs/web/accessibility/aria/roles`
  > ARIA roles provide semantic meaning to content, allowing screen readers and other tools to present and support interaction with an object in a way that is consistent with user expectations of that type of object. ARIA ro…
- **NEW:** ARIA: tablist role  `/en-us/docs/web/accessibility/aria/roles/tablist_role`
  > The tablist role identifies the element that serves as the container for a set of tabs . The tab content are referred to as tabpanel elements.
- Commit f32e5de60e (2023-09-12): "Fix tablist link on ARIA: tabpanel page (#29042)"; 0 other relinks in the commit

**verdict:** mistake

## 19. docker, fixed to the child (more specific)
Page: *Docker Model Runner*, section *Pull a model*

> Use the **docker model pull command**.

- **OLD:** About these files  `/reference/cli/docker`
  > The files in this directory are stub files which include the file /_includes/cli.md , which parses YAML files generated from the docker/cli repository. The YAML files are parsed into output files like </reference/cli/doc…
- **NEW:** docker model run  `/reference/cli/docker/model/run`
  > This page is a stub.
- Commit c789f6dae6 (2025-06-17): "fix: link to model commands"; 1 other relink in the commit

**verdict:** mistake

## 20. mdn, fixed to the child (more specific)
Page: *WebSocket: WebSocket() constructor*, section *Exceptions*

> url has a **fragment**

- **OLD:** URIs → section *Fragment*  `/en-us/docs/web/uri#fragment`
  > Uniform Resource Identifiers (URI) are used to identify "resources" on the web. They are commonly used as targets of HTTP requests, in which case the URI represents a location for a physical resource, such as a document,…
- **NEW:** URI fragment  `/en-us/docs/web/uri/fragment`
  > The fragment of a URI is the last part of the URI, starting with the # character. It is used to identify a specific part of the resource, such as a section of a document or a position in a video. The fragment is not sent…
- Commit c69e36924e (2024-09-09): "HTTP Sec-WebSocket-* headers (#35606)"; 1 other relink in the commit

**verdict:** preference
