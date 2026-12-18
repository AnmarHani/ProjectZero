---
name: srs
description: Requirements for an internal project management and request platform built on Plane
project: ClickUp
type: spec
status: validated
version: 2.2
---

# Software requirements

## 1. What we are building

One internal tool with two halves that share the same people, permissions and reporting:

- **Projects:** tasks, custom fields, Gantt plans, clients, time, budgets and PDF reports.
- **Requests:** employees ask a department for something, the right people approve it, and a resolver does it.

Dashboards report on both. Terms are defined in [GLOSSARY.md](../GLOSSARY.md).

Since version 2.0 everything sits in **one tree**: the organization, its departments, folders in a department, and in them projects, lists, request types and issue types. Access follows one rule: somebody has a role on a place, and the role holds for everything inside it. The owner's paper is [plans/structure.md](plans/structure.md) and the picture is [mockups/structure.html](mockups/structure.html).

## 2. Who it is for

| Who | Needs |
|---|---|
| Employee | Ask for something and see exactly where it is |
| Approver | Decide quickly, with enough context, from one inbox |
| Resolver | A clear queue, and no work that is not yet approved |
| Manager of a department | Set up their own request types, folders and teams, and see how the department performs |
| Manager of a project | Plan, track and report to clients |
| Team lead | Decide who is in the team |
| Org admin | Control brand, people, roles, email and sign-in, and see who changed what, without reading private content |

Clients do not use the system. They receive PDFs.

## 3. Scope

**In:** the 39 features in section 5.

**Out, unless you decide otherwise:**
- Client logins and live client links
- Selling the tool to other organizations
- Native mobile apps (the website works on phones)
- Chat and whiteboards
- AI that decides on requests, deletes anything, or changes anything without the person confirming it (FR-32, FR-34)
- A built-in knowledge base (request types link to existing articles instead)
- An asset register for laptops, licences and similar

## 4. Constraints

- Built on Plane Community Edition `v1.5.2`, licensed AGPL-3.0. People who use the modified version must be able to get its source code, so the About page links to it.
- Plane's paid features are built from these requirements and never copied from its commercial edition.
- Our code stays in separate modules where possible, so Plane's security updates can still be merged.
- Everything runs with Docker Compose.

## 5. Features

Priorities: **Must** for its milestone to ship; **Should** is important but can slip; **Could** is optional.

| ID | Feature | Priority | Milestone |
|---|---|---|---|
| [FR-01](specs/FR-01-branding.md) | Branding controlled by admins | Must | M1 |
| [FR-02](specs/FR-02-people.md) | People, managers and invitations | Must | M1 |
| [FR-03](specs/FR-03-groups-departments.md) | Departments and teams | Must | M1, M2 |
| [FR-04](specs/FR-04-access.md) | Roles and access: one rule for every place | Must | M1, M2 |
| [FR-05](specs/FR-05-sign-in.md) | Sign-in, one account per person | Must | M1, M7 |
| [FR-06](specs/FR-06-audit-log.md) | Audit log | Must | M1 |
| [FR-07](specs/FR-07-arabic.md) | Arabic and right-to-left layout | Must | M1 onward |
| [FR-08](specs/FR-08-custom-fields.md) | Custom fields | Must | M2 |
| [FR-09](specs/FR-09-types-forms.md) | Work item types and forms | Must | M2 |
| [FR-10](specs/FR-10-filters-views.md) | Filters and saved views | Must | M2 |
| [FR-11](specs/FR-11-portal.md) | Request portal | Must | M3 |
| [FR-12](specs/FR-12-approvals.md) | Approval chains | Must | M3 |
| [FR-13](specs/FR-13-queue.md) | Department queue and request lifecycle | Must | M3 |
| [FR-14](specs/FR-14-notifications.md) | Notifications and approvals inbox | Must | M3 |
| [FR-15](specs/FR-15-time-targets.md) | Time targets and escalation | Must | M3 |
| [FR-16](specs/FR-16-stand-ins.md) | Approver stand-ins | Must | M3 |
| [FR-17](specs/FR-17-automation.md) | Automation rules | Should | M4 |
| [FR-18](specs/FR-18-help-ratings.md) | Help links and ratings | Should | M3 |
| [FR-19](specs/FR-19-formulas.md) | Formulas | Must | M4 |
| [FR-20](specs/FR-20-dashboards.md) | Dashboards | Must | M4; PDF now |
| [FR-21](specs/FR-21-clients.md) | Clients | Must | M5 |
| [FR-22](specs/FR-22-gantt.md) | Gantt planning | Must | M5 |
| [FR-23](specs/FR-23-pdf.md) | PDF reports | Must | M5 |
| [FR-24](specs/FR-24-templates-recurring.md) | Templates for work items, cycles and projects, and recurring work | Should | M2, M5 |
| [FR-25](specs/FR-25-time-tracking.md) | Time tracking | Should | M6 |
| [FR-26](specs/FR-26-workload.md) | Workload view | Should | M6 |
| [FR-27](specs/FR-27-budgets-health.md) | Budgets and project health | Should | M6 |
| [FR-28](specs/FR-28-csv.md) | CSV and Excel import and export | Should | M5; Excel export now |
| [FR-29](specs/FR-29-personal-tasks.md) | Personal tasks | Should | M2 |
| [FR-30](specs/FR-30-email-delivery.md) | Email delivery through an SMTP relay | Must | M1 |
| [FR-31](specs/FR-31-ai-server.md) | Our own AI server for writing help | Should | M1 |
| [FR-32](specs/FR-32-ai-task-assistant.md) | AI task assistant | Should | M2 |
| [FR-33](specs/FR-33-meetings.md) | Meetings as a work item type, created from Calendly bookings | Should | M2 |
| [FR-34](specs/FR-34-assistant.md) | The assistant: one panel that answers how-to questions, finds work and proposes actions to confirm | Should | M2, M3 |
| [FR-35](specs/FR-35-floating-stickies.md) | Stickies that float over every page | Should | M2 |
| [FR-36](specs/FR-36-places.md) | One tree of places: folders, lists and moving | Must | M2 |
| [FR-37](specs/FR-37-status-sets.md) | Status groups with Blocked, status sets, and what adds up from the organization to a project | Must | M2 |
| [FR-38](specs/FR-38-team-work.md) | Work given to a team: take it, join it | Must | M2 |
| [FR-39](specs/FR-39-department-home.md) | A home page for each department, with quick links and pinned documents | Should | M2 |

## 6. Milestones

| | Contains | Done when |
|---|---|---|
| **M0** Setup | Plane running safely, these requirements | You approve this document |
| **M1** Foundation | FR-01 to FR-07, FR-30, FR-31 | An invited person signs in with Google, in Arabic or English, and sees only what their roles allow |
| **M2** Fields, types and the structure | FR-08 to FR-10, FR-29, FR-32, FR-33, FR-34 (requests through the assistant follow in M3), FR-35 to FR-38, and what version 2.0 changed in FR-03, FR-04, FR-09 and FR-11 to FR-13 | A department manager builds a "New device" form without a developer, and gives a team a role on a folder that holds for every project put into it later |
| **M3** Requests | FR-11 to FR-16, FR-18 | A request passes two steps, is sent back, resubmitted, approved, resolved and rated |
| **M4** Dashboards and automation | FR-17, FR-19, FR-20 | A dashboard shows average resolution time and spend by department |
| **M5** Projects and clients | FR-21 to FR-24, FR-28 | A project manager exports a branded client PDF |
| **M6** Time and money | FR-25 to FR-27 | A manager sees who is overloaded and which projects are over budget |
| **M7** More sign-in | OpenID Connect and SAML in FR-05 | Google, OpenID and SAML all open the same account |

**The structure is built in slices (version 2.0)**, each usable when it is done: words and the tree in the sidebar; teams; the one access rule with "People and roles" and moving; approval steps with alternative and time target, and the department's Requests page; work given to a team; status sets and Blocked; lists; the Dashboards page (with FR-20 in M4); invite links.

**Exports and department homes (version 2.2).** At the owner's request on 2026-12-18, the PDF of a dashboard (FR-20.12, FR-20.18, FR-20.19) and the Excel export of lists and work item tables (FR-28.5 to FR-28.8) are built now, ahead of M4 and M5. The PDF draws the numbers of the widgets once the widget results of M4 exist; until then it draws text widgets and says of the others that their numbers are not available yet. The owner confirmed FR-39 the same day, and it is built now too.

**Templates are built in two parts (version 2.1).** Templates for work items and for cycles, with variables, worked-out dates and many at once (FR-24.4 to FR-24.58, without what is about projects), move forward to M2. They need nothing from M3 or M4, and they are the part people would use every week. M2 is done for them when a person builds "Onboarding a new employee" with three variables, creates it for five new employees from one table, and takes the fifth back. Project templates, schedules and the five examples as a whole (FR-24.1, FR-24.3, FR-24.59 to FR-24.66) stay in M5. This is a suggestion: if M2 must stay small, the whole of FR-24 can stay in M5 without any change to its design.

## 7. Quality requirements

| ID | Area | Requirement |
|---|---|---|
| NFR-01 | Speed | WHILE 250 people have accounts and 50 are active at once, the system shall answer 95% of page requests within 1 second, with 100,000 work items stored. |
| NFR-02 | Speed | The system shall show a dashboard of 12 cards within 3 seconds under the NFR-01 load. |
| NFR-03 | Security | The system shall check permissions on the server for every read and write, including files, search, exports, notifications and dashboard totals. |
| NFR-04 | Security | WHERE the system is reachable by anyone besides its developer, people shall reach it over HTTPS only. HTTPS may end at your load balancer. |
| NFR-05 | Security | The system shall never evaluate text entered by a person as program code. |
| NFR-06 | Privacy | The system shall send no usage data to Plane or any other third party. |
| NFR-07 | Reliability | The system shall back up its database and files every day, and a restore shall be tested before launch and every quarter. |
| NFR-08 | Reliability | IF the server is lost, THEN service shall be restorable within 4 hours with at most 24 hours of data lost. |
| NFR-09 | Reliability | IF a background job fails, THEN the system shall retry it and show repeated failures to org admins. |
| NFR-10 | Usability | An employee shall be able to submit a request on a phone without training. |
| NFR-11 | Accessibility | New screens shall meet WCAG 2.2 level AA. |
| NFR-12 | Maintainability | Every permission rule and approval outcome shall have an automated test. |
| NFR-13 | Compatibility | The system shall support the current and previous versions of Chrome, Edge, Firefox and Safari. |
| NFR-14 | Security | The system shall trust forwarded visitor addresses only from the load balancers named in its settings, and shall enforce sign-in and permissions even when a firewall or IAP sits in front. |
| NFR-15 | Integration | Every feature shall extend Plane's existing pages, navigation and components. A new page or component is allowed only where Plane has none that fits, and the design names the reason. No feature shall duplicate something Plane already has. |

## 8. Must be true before anyone else gets access

1. **Invitation weakness closed.** In Plane `v1.5.2`, somebody who knows an invited email address can register it first with their own password. Newer Plane code requires the invitation link. See FR-02.
2. HTTPS, backups and a tested restore are in place (NFR-04, NFR-07).
3. Google sign-in accepts only your Workspace domain (FR-05).

## 9. Assumptions made for you

Reviewed by you on 2026-12-17. A-03, A-04, A-06 and A-07 carry your answers; you accepted the rest.

| ID | Assumption |
|---|---|
| A-01 | The product name is undecided. "OrgDesk" is only a technical placeholder, and the real name is set in Branding. |
| A-02 | The whole organization shares one workspace. |
| A-03 | **Confirmed.** It runs on one server you control. You restrict who can reach it with firewall rules or an IAP load balancer. |
| A-04 | **Corrected.** Email goes out through an SMTP relay set in the admin page (FR-30). |
| A-05 | Working days, hours, holidays, time zone and currency are settings. Nothing is assumed about your week. |
| A-06 | **Changed.** Org admins see counts, not content, unless they have access (FR-04). |
| A-07 | **Confirmed.** Two people looking at the same dashboard may see different totals, because each sees only items they can open. |
| A-08 | An approver's decision is final. A mistake is corrected by a new request, or by someone with access to it cancelling it. |
| A-09 | Request types link to help articles kept elsewhere. |
| A-10 | Records are kept until an admin deletes them. Deleting a request removes its content and decisions and leaves the audit entry with its number. |

Made on 2026-12-17 for the assistant (FR-34). You asked us to propose and go on, so these are not yet reviewed by you. Each one is a line in the table "Decisions made for you" of FR-34, with its reason.

| ID | Assumption |
|---|---|
| A-11 | There is one assistant. The AI entries that FR-32 put into the New work item window, the item page, list headers and the request catalogue are not built. |
| A-12 | The assistant's button is in the bottom corner at the end side, as you asked. Toasts, which Plane shows in that corner, appear above it. |
| A-13 | New tasks go into the project that is open. With no project open they become personal tasks, which only you can see. |
| A-14 | Stickies that became tasks stay. The assistant never deletes. |
| A-15 | A work item cannot change its project in this app, so "move" means a new status, cycle, module or parent, or a personal task into a project. |
| A-16 | The assistant sends a request only when you check "Send the request", which starts unchecked. It never takes, resolves, cancels or comments on a request. |
| A-17 | A conversation is gone when the page is reloaded. For 24 hours the server keeps which actions of a confirmed plan ran, without any text. |
| A-18 | Emergency access gives the assistant nothing, and the text of a request never reaches the AI server. |
| A-19 | One plan has at most 50 actions. On a server that reads 4,096 tokens the assistant reads at most 20 short lines per sentence. |
| A-20 | How-to questions are answered from help texts that we write. On a slow AI server the help text is the whole answer. |
| A-21 | A confirmed change is marked "made with AI help" in the audit log, not in the item's own activity. |

Made on 2026-12-17 for the structure (version 2.0). You confirmed the structure and the answers to the gaps that were put to you; the points below came up while writing it out and are **not yet reviewed by you**. Each took the simplest safe answer.

| ID | Assumption |
|---|---|
| A-S1 | Whoever creates a project or a list becomes its Manager. Whoever creates a folder does not: a Maintainer who became Manager of a folder could build request types there and read what is sent to them. |
| A-S2 | Resolver, Maintainer and Manager are given on a department or below, never on the organization. So nothing that is given on the organization can open a request. |
| A-S3 | A Maintainer archives and restores a project. Deleting it, its people and roles, automation rules, other people's time and money are the Manager's. Fields, CSV import, baselines and reports are the Maintainer's too. |
| A-S4 | A Reader's comment is text, mentions and emoji. Attaching a file needs the Editor role. |
| A-S5 | Taking a project out of a department needs Maintainer or Manager in that department; taking it out of the shared projects needs that role on the project; making a project shared needs an Admin. |
| A-S6 | A folder that holds request types stays in its department. |
| A-S7 | A Manager of a department may take requests of every type in it. Before, they had to be on the type's list, but could read and assign all of them. |
| A-S8 | Groups that exist become teams of the organization without a lead. |
| A-S9 | When the new rule arrives, a project that somebody already put into a department goes back among the shared projects if staying would open it to anybody new. Its managers are told and can move it in again, seeing who gains first. Every department then gets "members are Readers". |
| A-S10 | Every existing project keeps its statuses as a set of its own, which its Maintainers go on changing. Nobody's work changes status. Putting projects onto a shared set is done by people afterwards, with the mapping shown first. New projects and lists choose a shared set. |
| A-S11 | Blocked is kept beside Plane's group "In progress". Our pages, filters and dashboards show it as its own group; Plane's own cycle and module charts count blocked work as in progress. |
| A-S12 | The Team field offers teams that can do the work there: Editor or more in a project, Resolver or Manager for a request type. A team that only reads is not offered. |
| A-S13 | "People can ask to join" is on for a new team of a department and off for a new team of the organization. |
| A-S14 | An invite link gives an account only after the lead approved the person, and org admins are told. |
| A-S15 | A step is handed over once. In a step where all must approve, one decision by the person it was handed to counts for everybody who has not decided. |
| A-S16 | The goal widget is a number with a target that a person types in. There is no separate feature "Goals". |
| A-S17 | A list becomes a project at any time. A project becomes a list only while it has no cycle and no module. |
| A-S18 | The timeline and workload widgets arrive with the Gantt (M5) and the workload view (M6). |

**Added with version 2.1 for templates (FR-24). Not yet reviewed by you.** The reasons are in the table "Decisions made for you" of [FR-24](specs/FR-24-templates-recurring.md), under the number in the last column.

| ID | Assumption | In FR-24 |
|---|---|---|
| A-24.1 | "Templates" is one entry in the sidebar's section "More", for everyone who may create work items or projects. Project settings get no list of templates. | D-1 |
| A-24.2 | There are three kinds of template: Work item, Cycle and Project. Personal tasks, pages and requests have none. | D-2 |
| A-24.3 | A variable is one of eight types, and a person variable holds one person. | D-3 |
| A-24.4 | A template is changed as a draft and published as a numbered version. | D-4 |
| A-24.5 | Anyone may share their own template with people, groups, departments, everyone, or the members of a project. Nobody approves it. | D-5 |
| A-24.6 | Saving something as a template never keeps people by name, and never keeps values of custom fields that are restricted by role. | D-6, D-7 |
| A-24.7 | Saving a project as a template needs the right to manage the project. Its managers are told when that template is shared outside the project. | D-8 |
| A-24.8 | What a run made can be taken back for 24 hours by the person who started it. Whatever somebody changed since stays. | D-9 |
| A-24.9 | Until an org admin sets it, the working week is Sunday to Thursday and starts on Sunday. This narrows A-05 for one setting, and the Templates page asks an org admin to confirm it. | D-10 |
| A-24.10 | A run sends each person one notice for all the work it assigned to them. | D-11 |
| A-24.11 | In a project that is set up differently, a missing label is created only with the right and a tick, a missing state becomes the default of its group, and a person who cannot be assigned is left out. | D-12 |
| A-24.12 | The texts inside a template have one language. The five examples come as an English and an Arabic template each. | D-13 |
| A-24.13 | A schedule creates with the rights of its owner and pauses when the owner leaves. | D-14 |
| A-24.14 | Work item and Cycle templates move to M2. Project templates and schedules stay in M5. | D-15 |
| A-24.15 | People chosen in a Project template get the Editor role on the new project, after the preview has said so. | D-16 |
| A-24.16 | Building a template and filling the table for many need a window of 768 px. Using a template once works on a phone. | D-17 |
| A-24.17 | A run holds at most 100 work item rows, 50 cycles or 20 projects, and 5,000 work items. A template holds at most 500 work items and 40 variables. | FR-24.13, FR-24.34 |

**Added with version 2.2 for exports and the department home. Not yet reviewed by you.** The reasons are in the tables "Decisions made for you" of [FR-28](specs/FR-28-csv.md) and [FR-39](specs/FR-39-department-home.md).

| ID | Assumption | Where |
|---|---|---|
| A-28.1 | An export of a list or a view downloads at once and keeps no copy on the server. Plane's Exports page keeps exporting whole projects in the background | FR-28 D-1 |
| A-28.2 | An export holds at most 20,000 rows | FR-28 D-2 |
| A-20.1 | A dashboard's PDF is A4 landscape unless the person chooses Letter or portrait | FR-20.19 |
| A-39.1 | A department's name in the sidebar opens its home page | FR-39 D-1 |
| A-39.2 | "Docs" on a department's home are pins to existing Pages; no knowledge base is built | FR-39 D-2 |
| A-39.3 | Quick links take only `https` addresses, at most 12 per department | FR-39 D-3 |
| A-39.4 | Department managers change the home page; nobody else does | FR-39 D-5 |

## 10. Traceability

Design decisions, tickets, tests and commits name the FR or NFR they serve.

## Changelog

| Version | Date | Change |
|---|---|---|
| 2.2 | 2026-12-18 | At the owner's request: a dashboard exports to PDF with the person's own numbers, in their language, on A4 or Letter (FR-20.18, FR-20.19, which detail FR-20.12); lists, project work items, cycles, modules and saved views export to Excel and CSV as they are shown (FR-28.5 to FR-28.8; FR-28 is renamed "CSV and Excel import and export"). Both are built now, ahead of their milestones. Proposed for the owner to confirm: a home page for each department with "About", quick links, pinned documents, what a person can ask for and the department's places (FR-39), which the owner confirmed the same day. Assumptions A-28.1, A-28.2, A-20.1 and A-39.1 to A-39.4 wait for the owner's review. No privacy rule was loosened: every export and every pin shows only what the person may open, and an export keeps no copy on the server. |
| 2.1 | 2026-12-17 | The templates plan, written as version 1.7 before the structure and brought in after it: sharing with teams and with places so that templates add up (FR-24.47), lists, status sets and the Team field (FR-24.66 to FR-24.69). At the owner's request: FR-24 is rewritten. Templates for work items, cycles and projects on one Templates page, with variables, dates that are worked out, a preview, many at once from a table, taking a run back, sharing by audience, versions, and schedules that use the same templates. FR-24.1 to FR-24.3 keep their numbers; FR-24.4 to FR-24.66 are new. The first part is suggested for M2 (section 6). Assumptions A-24.1 to A-24.17 wait for the owner's review. A-05 is narrowed by A-24.9. No privacy rule was loosened: a template gives no access, and saving one keeps no people and no restricted values. |
| 2.0 | 2026-12-17 | At the owner's request, confirmed the same day from a clickable picture and a paper: one tree of places (FR-36), one access rule with seven roles that are the same everywhere (FR-04 rewritten), teams instead of groups, with leads and invite links (FR-03 rewritten), approval steps with an alternative, a time target and handing over as a separate switch, never automatic (FR-12.14 to FR-12.17, FR-15.6), one Requests page per department (FR-13.9, FR-13.10), work given to a team (FR-38), six status groups with Blocked and status sets, and labels, types and fields that add up (FR-37), one Dashboards page with widgets (FR-20.13 to FR-20.17), "Your work" as the start page (FR-29.4, FR-29.6, FR-29.7), stickies that float (FR-35). FR-09.6, FR-09.7 and FR-11.1 follow the roles. Assumptions A-S1 to A-S18 are new and not yet reviewed. |
| 1.6 | 2026-12-17 | At the owner's request: one assistant in the bottom corner that answers how-to questions, finds work and proposes actions which the person checks and confirms (FR-34, M2; requests in M3). Accepted as proposed, assumptions A-11 to A-21. Four criteria of FR-32 change with it. **FR-32.5** was "suggest the right request type from a plain sentence and fill in its form as a draft"; it now adds that the request is sent only as FR-34.25 says. **FR-32.7** now names the confirmation window of FR-34.12 as the one list. **FR-32.9** was "shall not approve, reject, send back or submit requests, delete anything, or change people, roles, access or settings"; sending is now allowed when the person checks it in the window, and reading the audit log is added to what is forbidden. **FR-32.11** was "shall open inside Plane's existing places: the command menu, the new work item window, the work item page, the page editor, the header of a work item list and the request catalogue"; it is now one panel, opened from its button, the command menu and the keyboard. One privacy rule is loosened on purpose: the assistant may send a request. Every other change tightens: emergency access gives the assistant nothing, and no request's text reaches the AI server. |
| 1.5 | 2026-12-17 | At the owner's request: a work item type "Meeting", and meetings booked in Calendly become such work items by themselves (FR-33, M2). Accepted as proposed. The system reads Calendly's API for this, which is one more connection to the outside; it sends no data about people, projects or work (NFR-06). |
| 1.4 | 2026-12-17 | Design review 2: FR-02.6 shows totals only, FR-17.4 keeps request text out of linked tasks, FR-32.10 records nothing about personal tasks, FR-32.11 names two more places. Each change tightens privacy or names what the design already does. |
| 1.3 | 2026-12-17 | Design review 1: conflicts between criteria resolved by rewording FR-02.6, FR-04.6, FR-04.13, FR-04.14, FR-06.3, FR-09.6, FR-13.3, FR-13.6, FR-14.1, FR-16.1, FR-17.4, FR-20.10, FR-29.3 and A-10. No privacy rule was loosened and no owner decision changed. |
| 1.2 | 2026-12-17 | At the owner's request: features are built into Plane's existing pages (NFR-15, FR-29.4), Plane's promotions are removed (FR-01.6 to 01.8), and an AI task assistant is added (FR-32). Review findings added FR-31.12 to 31.14. |
| 1.1 | 2026-12-17 | Added our own AI server for writing help (FR-31, M1), asked for by the owner. AI was out of scope before. |
| 1.0 | 2026-12-17 | Approved by the owner, including emergency access. |
| 0.2 | 2026-12-17 | Org admins no longer read content by default (FR-04, FR-06). Added personal tasks (FR-29) and SMTP settings (FR-30). Hosting sits behind the owner's firewall or IAP. |
| 0.1 | 2026-12-17 | First draft. Time tracking, workload and budgets form their own milestone, which moves OpenID and SAML from M6 to M7. |
