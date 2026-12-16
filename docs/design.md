---
name: design
description: System design for the internal project management and request platform built on Plane CE v1.5.2
project: ClickUp
type: design
status: proposed
version: 1.0
---

# System design

This document answers [SRS.md](SRS.md) and the 30 feature specs in [specs/](specs/). Terms follow [GLOSSARY.md](../GLOSSARY.md). Look and layout are in `design-ui.md` and are not decided here. Each significant decision has an ADR in the vault under `50 Decisions/ClickUp/`.

Citations such as `plane/app/permissions/base.py:79-93` are relative to `apps/api/` unless they start with `apps/` or `packages/`. They were read in the `v1.5.2` tree on 2026-12-17.

## 1. Overview

We keep Plane as the engine for projects and tasks, and we add one new Python package beside it, called `orgdesk`, which holds everything the requirements add: people and departments, access, requests and approvals, custom fields, formulas, dashboards, clients, reports, and the settings pages for org admins.

Five ideas carry the design.

1. **Grants decide access, and Plane's roles only copy them.** A grant gives an audience a role in a place. Our access module answers every "may this person do this here?" question. It also writes Plane's own membership tables, so Plane's existing screens keep working, but nobody edits those tables by hand any more.

2. **Nobody is a Plane workspace admin.** In Plane `v1.5.2` a workspace admin can list every project and add himself to any of them, including secret ones (`plane/app/views/project/invite.py:144-186`). We remove that power for everyone instead of trying to fence it. Org admins get their powers from our own endpoints, which let them run the system without reading content.

3. **A request is a work item that nobody can reach through Plane.** Each department owns one queue project that has no members at all. Plane's screens and endpoints only show a project's items to its members, so they show nothing from a queue. Requests are read and changed only through our request endpoints, which check the six kinds of people the requirements allow. Personal tasks go further: they live in their own table that Plane's code does not know exists.

4. **Routes are denied unless somebody decided otherwise.** Every address the server answers must have a written access decision. An address without one returns "not found". After a Plane update, any new address stays closed until we classify it, and a test fails until we do.

5. **Our code sits beside Plane's, not inside it.** New Django apps, new tables with an `od_` prefix, our own settings file and our own route file. Plane's files are changed only in the 26 registered places listed in section 12. That keeps Plane's security updates mergeable.

What stays the same: Docker Compose, PostgreSQL, Valkey, RabbitMQ with Celery, the S3-compatible file store, the React web app and the live server. We add one small container that makes backups. We remove Plane's public "space" app, because clients never sign in.

## 2. System view

```mermaid
flowchart LR
  user([Person's browser]) -->|HTTPS| lb[Load balancer or IAP<br/>owner's, ends HTTPS]
  lb -->|HTTP, forwarded headers| proxy[proxy: Caddy<br/>trusts only named load balancers]

  proxy -->|"/"| web[web: React app<br/>Plane screens + orgdesk screens]
  proxy -->|"/god-mode"| admin[admin: emergency console]
  proxy -->|"/api, /auth"| api[api: Django<br/>plane + orgdesk]
  proxy -->|"/live"| live[live: Node<br/>page editing + PDF renderer]
  proxy -->|"signed file links"| s3[(plane-minio<br/>files)]

  api --> gate{{Route gate<br/>deny unless decided}}
  gate --> planeviews[Plane endpoints<br/>projects and tasks]
  gate --> odviews[orgdesk endpoints<br/>/api/od/...]
  odviews --> access[[access module]]
  planeviews -. membership rows written by .-> access

  api --> db[(plane-db: PostgreSQL)]
  api --> cache[(plane-redis: Valkey)]
  api --> mq[(plane-mq: RabbitMQ)]
  mq --> worker[worker: Celery]
  beat[beat-worker] --> mq
  worker --> db
  worker -->|report model, shared secret| live
  worker -->|SMTP| relay[(owner's SMTP relay)]
  worker --> s3
  backup[backup: daily dump + file copy] --> db
  backup --> s3
  backup --> offsite[(off-server backup target)]
  api -->|sign-in only| google[(Google)]
```

Outbound connections are limited to the SMTP relay, the sign-in provider and the backup target. Plane's telemetry and version check are switched off (section 11.9).

## 3. Decisions at a glance

| # | Question | Decision | ADR |
|---|---|---|---|
| 1 | Where requests live | Plane `Issue` row in a memberless department queue project, plus a one-to-one `od_req_request` row. Personal tasks in their own table. | ADR-001 |
| 2 | Access model | Grants are the only source. Plane's integer roles are written from grants. No workspace admins. | ADR-002 |
| — | Fail-closed guard | Route gate with default deny, six database guards, a canary sweep test. | ADR-003 |
| 3 | Approvals | Immutable published versions, one row lock per request, append-only decisions. | ADR-004 |
| 4 | Custom field values | One typed value table with per-type indexes. | ADR-005 |
| 5 | Formulas | Our own parser and interpreter, results stored as ordinary values. | ADR-006 |
| 6 | Dashboards | Card specs compiled through the ORM over a queryset the access module has already scoped. Cache per viewer. | ADR-007 |
| 7 | Code placement | `orgdesk` package, own settings and URL files, patch register, scripted merge routine. | ADR-008 |
| 8 | Languages | Arabic added as a Plane locale; our own strings in a separate English and Arabic catalogue; right-to-left by converting compiled CSS to logical properties. | ADR-009 |
| 9 | Branding | One branding record read at run time by web, admin, emails and PDFs. | ADR-010 |
| 10 | PDF | `@react-pdf/renderer` in the live server, fed a finished report model by Django. | ADR-011 |
| 11 | Scheduled work | One durable job table in PostgreSQL, run by Celery. | ADR-012 |
| 12 | Audit log | Append-only table guarded by a database trigger, content hidden at read time. | ADR-013 |
| 13 | Deployment | Own compose file and Caddyfile, one trusted-proxy setting, backup container. | ADR-014 |
| — | Identity | Match the provider's permanent ID first. Emergency sign-in is the admin console with a second factor. | ADR-015 |

### 3.1 Additions to the stack

The stack is Plane's and is not reopened. These are the only additions, each tied to a requirement.

| Addition | Where | Needed by | Alternative weighed |
|---|---|---|---|
| `pyotp` | API | FR-05.7 second factor | Writing the algorithm ourselves: small, but security code we would then own |
| Logical-property PostCSS plugin (our own, about 60 lines) | Web build | FR-07.2 | Editing 550 classes in Plane's source: conflicts at every merge |
| Noto Sans Arabic font | Web and live | FR-07.5, FR-23 | None: no Arabic font is bundled |
| `backup` container (PostgreSQL client and an S3 copy tool) | Compose | NFR-07, NFR-08 | Host cron: breaks "everything runs with Docker Compose" |
| Playwright with `axe` | Development only | NFR-10, NFR-11, FR-07.2 | Manual checks: not repeatable |
| `python3-saml` | API, M7 | FR-05.1 | None that validates signed XML safely |

Nothing else is added: no search engine, no second database, no new queue, no PDF service.

## 4. Modules

`orgdesk` is one Python package at `apps/api/orgdesk/` with seven Django apps. Dependencies point downward only: an app may import the ones above it in this table and never the ones below.

| App (table prefix) | Responsibility | Public interface | Must not |
|---|---|---|---|
| `core` (`od_core_`) | Organization settings, branding, working calendars, audit log, durable jobs, email sending and its failure list, bilingual text helper, health checks | `audit.record()`, `jobs.enqueue()`, `mail.send()`, `calendar.add_working_time()`, `branding.current()` | Know about requests or projects |
| `org` (`od_org_`) | People, managers, groups, departments, audiences, roles, grants, invitations, identities, the route gate, the projector that writes Plane's membership tables | `access.can()`, `access.permissions()`, `access.explain()`, `access.visible_*()`, `access.grant()`, `audience.members()` | Be bypassed: no other app queries grant tables directly |
| `items` (`od_items_`) | Work item types, custom fields and values, formulas, filter/sort/group extension, saved views, personal tasks, recurrence, CSV | `fields.visible_fields()`, `values.set()`, `formulas.check()`, `query.items()` | Decide who may open an item (asks `org.access`) |
| `req` (`od_req_`) | Request types and versions, portal, approval engine, queue lifecycle, time targets, stand-ins, ratings, help links | `service.submit()`, `service.decide()`, `service.transition()`, `service.take()` | Let anything but `service` change a request's status |
| `ins` (`od_ins_`) | Dashboards and cards, the card compiler, the org admin overview | `cards.compute()`, `overview.counts()` | Build a queryset itself: it receives scoped ones |
| `auto` (`od_auto_`) | Automation rules and runs | `rules.on_event()` | Call `req.service.decide()` |
| `proj` (`od_proj_`) | Clients, Gantt dependencies and baselines, templates, time entries, rates, budgets, health, PDF report jobs | `reports.request()`, `schedule.preview_move()` | Read money fields without `project.money.read` |

Two boundaries matter most.

- **`org.access` is a deep module.** Its interface is the handful of functions above. Everything about audiences, roles, grants, request visibility, emergency access and the projection into Plane's tables is hidden behind it.
- **`req.service` is the only writer of request state.** Endpoints, automation rules and scheduled jobs all call the same commands, so the rules of the approval engine cannot be skipped by choosing another door.

On the web side our code lives in `apps/web/orgdesk/` (components, stores, services, catalogues) and `apps/web/app/(orgdesk)/` (route files), registered through the empty extension point `apps/web/app/routes/extended.ts:9`, which `apps/web/app/routes.ts:20` already merges. The PDF renderer lives in `apps/live/src/orgdesk/`.

## 5. Requests and personal tasks: storage and isolation

### 5.1 Options

| | A. Issue rows in a queue project whose members are the department | B. Separate request tables | C. Chosen: Issue row in a memberless queue project + extension row |
|---|---|---|---|
| Reuse of comments, files, history, statuses, filters, fields, dashboards | Full | None; everything is built twice | Full for storage; our endpoints serve it |
| One work-item engine (owner's decision) | Yes | No | Yes |
| Per-request visibility (FR-04.6) | **Impossible.** Plane has no per-item rule: every member with role 15 or 20 sees every item (`plane/app/views/issue/base.py:209`), so a resolver would see drafts and other types | By construction | By construction: Plane has no member to show anything to |
| What happens when a check is forgotten | Leaks to the whole department | Nothing leaks | Plane paths: nothing leaks, because the membership filter matches no one. Our paths: the model manager raises an error (5.3) |
| Cost at an upstream merge | Low | Low | Low, plus classifying new routes |

A fails FR-04.6 and FR-13.3 outright. B satisfies isolation but contradicts the owner's one-engine decision and doubles the work for fields, formulas, dashboards, time tracking and automation. C keeps one engine and gets B's isolation for everything Plane serves.

**Personal tasks use B.** FR-29.1 asks for seven fixed fields and FR-29.2 asks for the strongest secrecy in the system. A table of their own (`od_items_personal_task`) cannot be reached by any Plane query, count, search or export. Moving a task into a project (FR-29.5) creates an ordinary task from it and deletes the personal row, which is one-way as the spec requires.

### 5.2 How a queue is sealed

1. Each department has one Plane project, the **queue project**. Its identifier is the department code, so requests are numbered `IT-142` by Plane's own sequence logic (`plane/db/models/issue.py:186-214`).
2. The queue project has **no `ProjectMember` rows**. A database trigger refuses any (guard G3).
3. Every project has `network = 0` (secret). A check constraint refuses anything else (guard G2). Plane's default is 2, public (`plane/db/models/project.py:76`).
4. No `WorkspaceMember` row has role 20. A check constraint refuses it (guard G1). The workspace is owned by a system bot account, and bots cannot sign in (`plane/authentication/adapter/base.py:337-342`).
5. The route gate answers 404 to any Plane endpoint whose `project_id` is a queue project, whatever the caller's membership.
6. Publishing is impossible: the gate disables the deploy-board routes and all of `/api/public/`, and a trigger refuses `deploy_boards` rows (guard G4).

### 5.3 Our own paths fail closed too

`Request.objects` and `PersonalTask.objects` are managers whose plain `get_queryset()` raises `UnscopedAccess`. The only ways to get rows are `Request.objects.visible_to(person)`, `PersonalTask.objects.owned_by(person)` and `Request.objects.system(reason)`. A test compares every `.system(` call site with a short allowlist (overview counts, the job runner, the projector), so an unscoped read cannot be added quietly.

`visible_to(person)` is one SQL predicate. A request is visible when any line is true:

| Reason shown by "why" | Condition |
|---|---|
| Requester | `requester = me` or `submitted_by = me` |
| Approver | an `od_req_assignment` for this request has `approver = me`, in any state except `removed` (so an approver keeps access after deciding) |
| Stand-in | an assignment has `stand_in = me` and is waiting, or I decided it |
| Resolver | status is Open or later, and I am in the type's resolver audience or hold `dept.requests.resolve` in the department |
| Listed viewer | I am in the type's viewer audience |
| Department manager | I hold `dept.requests.read_all` in the department |
| Org admin, switch on | `admins_can_read` was true when the request was submitted, and I hold `org.admin` |
| Org admin, shared | `shared_with_admins_at` is set, and I hold `org.admin` |
| Emergency or fallback | an unexpired `od_org_item_access` row for me and this item |

The person's audiences (self, groups, departments, everyone) and permission sets are loaded once per HTTP request and kept on the request object. Nothing is cached across requests, so a membership change takes effect on the next call (FR-03.6).

### 5.4 Every Plane read path, and how it is closed

The inventory was made by reading all view classes, background tasks and serializers that touch `Issue` and its child tables. "No member" means the path filters by project membership and a queue project has none.

| Plane path | Citation | Why a request cannot appear | Why a personal task cannot appear |
|---|---|---|---|
| Project-scoped issue endpoints: list, detail, sub-items, comments, activity, links, reactions, attachments, versions, archive, cycles, modules, intake, project views, project analytics | `plane/app/views/issue/base.py:81-1203` and siblings | No member, and the gate returns 404 for a queue `project_id` | Not an `Issue` |
| Item by identifier (`IT-142`) | `plane/app/views/issue/base.py:1203-1232` | Manual member check; no member | Not an `Issue` |
| Workspace "all items", profile items, activity, "my" stats | `plane/app/views/view/base.py:182-197`, `plane/app/views/workspace/user.py:68-82` | Filter requires an active project member row | Not an `Issue` |
| Global search, entity search, item search | `plane/app/views/search/base.py:98-108, 449-459`, `plane/app/views/search/issue.py:112-121` | Membership filter | Not an `Issue` |
| Analytics and charts | `plane/app/views/analytic/base.py:268-274`, `plane/utils/date_utils.py:154-160` | Membership filter | Not an `Issue` |
| Project statistics for workspace admins | `plane/app/views/analytic/base.py:410-487` | No workspace admins exist (G1); route disabled | Not a project |
| CSV and zip exports | `plane/bgtasks/export_task.py:150-161` | Task re-filters by membership; route disabled in favour of ours (FR-28) | Not an `Issue` |
| Files | `plane/db/models/asset.py:107-180` | Request files carry the queue project, and access needs an active member. Our file endpoint checks `visible_to` and signs a link for 60 seconds | Personal tasks have no files |
| Relations and "expand relations" | `plane/app/views/issue/relation.py:81-83, 195-210, 265-314`, `plane/app/serializers/issue.py:886-936` | **Leak in Plane:** returns name, state and assignees of items in projects the caller cannot open, and accepts any item ID. Closed by patch P8 (filter through `access`), and guard G6 refuses relation rows that touch a queue project | Not an `Issue` |
| Notifications and notification emails | `plane/bgtasks/notification_task.py:191-675`, `plane/bgtasks/email_notification_task.py:159-290` | Plane's tasks start only from Plane's views, which requests never pass through (`Issue.save()` sends nothing, `plane/db/models/issue.py:180-222`). Request notices are written by `core.notify()`, which checks access when writing and again when sending | Reminders go to the owner only |
| Webhooks and webhook logs | `plane/app/views/webhook/base.py:20-39`, `plane/bgtasks/webhook_task.py:444-477` | **Leak in Plane:** ignores project membership. Needs a workspace admin, of which there are none (G1). Routes disabled as well | Not an `Issue` |
| Public boards and public intake | `plane/space/views/issue.py:107-122, 694-873`, `plane/space/views/intake.py:57` | `/api/public/` disabled at the gate and absent from the proxy; no deploy boards (G4) | Not an `Issue` |
| Token API `/api/v1/` | `plane/api/views/issue.py`, `plane/api/views/project.py:735-769` | Whole prefix disabled. No requirement needs API tokens | Same |
| Live server | `apps/live/src/lib/auth.ts:18, 70` | Serves project pages only, and asks the API for page access | Not a page |
| Recent visits, favourites | `plane/app/serializers/workspace.py:325-350`, `plane/app/serializers/favorite.py:70-99` | Entity re-checked by membership | Not an entity Plane knows |
| Project lists and counts | `plane/app/views/project/base.py:102-224` | Lists show member projects only once nobody is a workspace admin. A queue's name is the department's name, which is not private | No project exists for them |
| Self-join | `plane/app/views/project/invite.py:144-201` | Needs a workspace admin for secret projects; route disabled; trigger G3 | — |
| Instance console | `plane/license/api/views/workspace.py:40-56, 71-97` | Lists the workspace with its project and member totals only. Workspace creation, which would insert a role 20 row, is disabled and refused by G1 | Counted nowhere |
| Raw SQL | — | None reads issues (`connection.cursor()` appears only for the sequence lock and pages) | — |
| Stored notices after access is lost | `plane/app/views/notification/base.py:64-66` | The projector deletes a person's stored notices and unsent emails for a place when their access to it ends | — |

Two Plane behaviours are closed for ordinary projects as a side effect: workspace admins reading any project, and relations leaking across projects.

### 5.5 The route gate and the database guards

**Gate.** A middleware reads the matched route pattern and method and looks it up in `orgdesk/org/gate/decisions.py`. Plane `v1.5.2` has about 385 patterns (234 app, 75 token API, 25 public, 14 instance, 37 sign-in). Each has one decision:

| Decision | Meaning |
|---|---|
| `open` | No session needed: health, public branding, sign-in start and callback |
| `signed_in` | Plane endpoint without a project; Plane's own checks apply |
| `project` | Plane endpoint with `project_id`; 404 if the project is a queue; may name an extra permission from our catalogue (for example `org.project.create`) |
| `od` | Our endpoint; the view must declare its access rule, and a test checks that it does |
| `console` | Instance admin console |
| `disabled` | Always 404 |

A route with no decision is treated as `disabled` and logged. Disabled in M1: `/api/v1/**`, `/api/public/**`, webhooks, Plane's invitations and member management, self-join, deploy boards, Plane's exporter, workspace creation, API tokens, and the sign-in methods we do not offer (GitHub, GitLab, Gitea, magic code, space sign-in).

**Database guards.** One SQL file, `orgdesk/core/sql/guards.sql`, is applied by a migration and by a test fixture (Plane's test run uses `--nomigrations`, `apps/api/pytest.ini`).

| Guard | Rule |
|---|---|
| G1 | `workspace_members.role < 20` |
| G2 | `projects.network = 0` |
| G3 | No `project_members` row for a queue project |
| G4 | No `deploy_boards` rows |
| G5 | `od_core_audit`, `od_req_decision` and `od_req_type_version` refuse `UPDATE` and `DELETE` |
| G6 | No `issue_relations` row touches an item in a queue project |

A guard turns a forgotten check into a server error instead of a leak.

**Option rejected: PostgreSQL row-level security.** It would also fail closed, but Plane connects as the table owner, which bypasses policies unless forced; it needs a session variable on pooled connections; Plane's background tasks would silently see nothing; and the test run skips migrations, so the protection would be untested. The gate, guards and sweep test give the same property with parts we can test.

## 6. Access model

### 6.1 Pieces

- **Permission**: a fixed key in code, for example `dept.requests.read_all`. Each belongs to one place type: organization, department or project. The catalogue has about 30 keys and is the list org admins choose from for custom roles (FR-04.3).
- **Role**: a named set of permissions for one place type. Six are built in (FR-04.2). Project roles also carry a **tier**, which is the Plane integer they map to: Viewer 5, Member 15, Project manager 20. A custom project role picks one tier and adds extras such as `project.money.read`.
- **Audience**: people, groups, departments or everyone (FR-03.5). One table, one picker, used for grants, request type lists, shared views and dashboards.
- **Grant**: audience + role + place. There are no deny rules; a person's permissions in a place are the union over their grants (FR-04.4).

Plane's own features are only as fine-grained as its three tiers. A custom role cannot, for example, allow editing tasks but forbid deleting them. Section 15 lists this limit.

### 6.2 How grants coexist with Plane's tables

The **projector** keeps Plane's tables equal to what the grants say:

| Plane table | Written as |
|---|---|
| `workspace_members` | One active row with role 15 for every active person. Never 20. |
| `project_members` | For each ordinary project, one row per person holding any grant there, with the highest tier among their roles. Removed (soft-deleted) when the last grant goes. Never for a queue project. |
| `instance_admins` | One row for the emergency account only. |

Projects are created with `guest_view_all_features = true`, so tier 5 means "reads everything, changes nothing" instead of Plane's "sees only own items" (`plane/app/permissions/base.py:106-141`).

The projector runs inside the transaction that changes a grant or membership, for the people affected, and a Celery beat job reconciles everything once a minute. Plane's own endpoints that write these tables are disabled at the gate, so there is one writer. This meets FR-03.6 without anyone signing in again, because Plane reads these rows on every request.

### 6.3 How org admins lose content access

Plane gives a workspace admin four things: every project in lists, self-join to secret projects, project settings and deletion without membership, and webhooks (`plane/app/views/project/base.py:102-144, 315-400`, `invite.py:155`). All four hang on `WorkspaceMember.role == 20`. With G1 nobody has it.

The Org admin role holds only `org.*` permissions: people, roles, departments, branding, sign-in, email, audit, overview, emergency access. None of them is a content permission, and content permissions belong to other place types, so the role cannot read content "by itself" (FR-04.7). An org admin who also manages a department sees its requests through that second grant, and "why" shows it.

**Overview (FR-04.8).** `ins.overview.counts()` runs fixed aggregate queries and returns numbers keyed by department, request type, status and age band, plus each project's name, managers and task count. It never selects a title, answer, comment, file or person from a request.

**Giving oneself access (FR-04.12).** Before and after every change to grants, roles, groups or department membership, the service computes the acting person's permissions. If they grew, the change is recorded with the reason "self-granted" and the managers of each affected department or project are notified.

**Emergency access (FR-04.11).** `POST /api/od/items/{id}/emergency-access` with a reason creates an `od_org_item_access` row that expires after 24 hours, writes the audit entry and notifies the managers. The item is then shown through our read-only item view, for requests and for project tasks alike, because Plane's own endpoints cannot show one item of a project to a non-member. Personal tasks have no such endpoint (FR-29.2).

**Granting (FR-04.14).** A person needs `access.grant` in the place and may only grant roles whose permissions they hold there. Org admins are the stated exception (section 15, conflict 1).

### 6.4 "Why does this person have access?" (FR-04.5)

`access.explain(person, place_or_item)` returns one line per reason: the grant, the audience entry that matched the person (directly, group G, department D, or everyone), and for a request the item-level reasons from the table in 5.3. The same function backs "who will be able to read this" on the request form (FR-11.7), run for the request type before submission.

## 7. Approval engine

### 7.1 Definitions are versioned

A request type has a working draft and zero or more published versions. Publishing validates the draft (at least one resolver, FR-09.7; conditions refer to existing questions) and writes a new immutable `od_req_type_version` row holding the form, the chain and the time targets. A request points at the version it was submitted under and never changes it (FR-09.5, FR-15 edge). The three audiences (who can request, who resolves, who can also view) are live, because the specs expect a resolver who leaves to lose their requests at once.

Conditions on questions, steps and chains (FR-09.3, FR-12.9) are small JSON trees of field, operator and value joined by "and" and "or". They are built by the form designer and evaluated by one function. They are never text and never code (NFR-05).

### 7.2 State machine

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> WaitingForApproval: submit, chain has steps that apply
  Draft --> Open: submit, no step applies
  Draft --> Cancelled: requester cancels

  state WaitingForApproval {
    [*] --> StepActive
    StepActive --> StepActive: step complete, next step applies
    StepActive --> StepBlocked: no active approver even after fallback
    StepBlocked --> StepActive: an approver becomes available
  }

  WaitingForApproval --> Open: last step complete
  WaitingForApproval --> Rejected: any approver rejects, reason required
  WaitingForApproval --> ChangesRequested: any approver sends back, comment required
  WaitingForApproval --> Cancelled: requester cancels
  ChangesRequested --> WaitingForApproval: resubmit, cycle + 1, from step 1
  ChangesRequested --> Cancelled

  Open --> InProgress: resolver takes it or manager assigns
  Open --> Resolved
  Open --> Cancelled
  InProgress --> WaitingForRequester
  WaitingForRequester --> InProgress
  InProgress --> Resolved
  InProgress --> Open: resolver leaves the resolver list
  InProgress --> Cancelled
  Resolved --> InProgress: requester reopens
  Resolved --> Closed: requester confirms, or 5 working days pass
  Closed --> [*]
  Rejected --> [*]
  Cancelled --> [*]
```

Reopening a closed request creates a new draft of the same type, filled with the old answers and linked to the old request (FR-13 edge). It goes through approval like any other.

The ten statuses are rows of `od_req_status`. Each points at a Plane state in the queue project so that filters, dashboards and `completed_at` work as for tasks. Department managers may rename and add statuses whose standard status is Open, In progress, Waiting for requester or Resolved (FR-13.5). When a person leaves a type's resolver audience, the membership change calls `service.release()` for their open requests, which returns each to Open and unassigned (FR-13 edge). `service.transition()` accepts a manual move only when both the current and the target status are in that set, so approval statuses change only through decisions (FR-12.13) and automation rules cannot skip a step (FR-17.5).

### 7.3 Working out approvers

At submission the engine builds every step of the chain and shows the result to the requester (FR-12.4). For each step:

1. If its condition is false, mark it skipped with the reason.
2. Expand named people, groups, "requester's manager" and "department manager" into people.
3. Drop inactive people. Merge duplicates, keeping all sources.
4. Remove the requester and the person who submitted on their behalf (FR-12.10). If one was named, or the role pointed at them, add their own manager. If they were in a group, the other members decide; if there are none, their manager does.
5. If nobody is left, use the department's managers, then org admins, never the requester, and flag the step (FR-12.11). A fallback approver's assignment is what gives them access to this one request.
6. If still nobody is left, the step is **blocked**. The request waits, and org admins are told that a request of that type in that department has no approver. They are not shown the request.

When a step becomes active, step 3 is repeated for its assignments and step 5 follows if the set is empty (FR-12.5). People already worked out stay even if their group changed.

**Stand-ins (FR-16).** When a step becomes active, and each morning, and whenever leave is saved, the engine sets `stand_in` on every waiting assignment whose approver is on leave. The stand-in is the person the approver chose, unless that person is the requester or is also on leave; then it is the approver's manager. The approver can still decide. The first decision by either counts, and the decision row stores both `decided_by` and `on_behalf_of`, which renders as "Sara for Omar". If the stand-in already has an assignment in the same "all" step, one decision closes both and lists the second in `also_counts_for`.

### 7.4 Concurrency and immutability

Every command (`submit`, `decide`, `take`, `assign`, `transition`, `cancel`, `resubmit`) opens a transaction and takes `SELECT … FOR UPDATE` on the request's row before reading anything else. Commands on one request therefore run one at a time, and commands on different requests never wait for each other.

- **Two approvers at once:** the second finds its assignment already `superseded` or the step complete, and gets `409 already_decided` with who decided and when.
- **Two resolvers take one request:** the second gets `409 already_taken`.
- **Submit pressed twice:** the client sends an `Idempotency-Key`; `(submitted_by, idempotency_key)` is unique, and the second call returns the first result.

`od_req_decision` has one row per decided assignment, a unique constraint on the assignment, and guard G5. There is no endpoint that edits or deletes a decision (FR-12.12, A-08).

## 8. Custom fields, formulas, dashboards

### 8.1 Custom field values

| Option | Filter | Sort and group | Aggregate at 100,000 items | Runtime schema change | Verdict |
|---|---|---|---|---|---|
| JSON column per item | Sequential scan for ranges | Scan and cast | About 100 ms per card without an index, 12 cards compete | None | Rejected: unpredictable under NFR-02 |
| A real column per field | Fast | Fast | Fast | `ALTER TABLE` whenever a manager adds a field | Rejected: schema changes from a settings page |
| **Typed value table** | Index seek | Join on an indexed pair | Index range per field | None | **Chosen** |

`od_items_value` holds one row per item and field, or several for multi-value types. It has one column per storage type: `value_text`, `value_number`, `value_date`, `value_datetime`, `value_bool`, `value_option`, `value_person`, `value_item`, `value_asset`. The owner is either `issue_id` or `client_id`, with a check that exactly one is set, so tasks, requests and clients share the table (FR-21.1).

| Field type | Column | Note |
|---|---|---|
| Text, link | `value_text` | Link must be `http` or `https` |
| Long text | `value_text` | Not indexed; "contains" only |
| Number, rating, progress | `value_number` | Rating 1–5, progress 0–100 |
| Money | `value_number` | Currency is set on the field, not on each value |
| Date / date and time | `value_date` / `value_datetime` | |
| Dropdown, labels | `value_option` | Renaming an option renames every value (FR-08.6) |
| Person | `value_person` | |
| Checkbox | `value_bool` | |
| File | `value_asset` | Served only after the item check |
| Relation | `value_item` | Shown as "Private item" when the viewer cannot open the target |
| Formula | Column of its result type | `computed = true` |

Indexes are `(field_id, value_number)`, `(field_id, value_date)`, `(field_id, value_datetime)`, `(field_id, value_option_id)`, `(field_id, value_person_id)`, `(field_id, lower(left(value_text, 64)))` and `(issue_id, field_id)`. At 100,000 items and ten fields this is about one million narrow rows.

**Integration with Plane's lists.** Plane's filter backend already has empty hooks for this (`plane/utils/filters/filter_backend.py:129-140, 218-233`), and the web filter adapter already accepts keys that start with `customproperty_` (`packages/shared-state/src/store/work-item-filters/adapter.ts:170`). We subclass the backend, turn each custom condition into an `EXISTS` on the value table, and export the subclass from `plane/utils/filters/__init__.py` (patch P6), which all eight issue views import. Sorting, grouping and returned values go through four central functions (`plane/utils/order_queryset.py:159`, `plane/utils/grouper.py:28, 93, 144`; patch P7) used at 48 call sites. The queue endpoint calls the same functions on a queryset from `visible_to()`, so tasks and requests share one query engine.

**Deleted fields.** A saved view or card that names a field that no longer exists still opens: the condition is dropped and the response lists it under `ignored`, so the screen can show a notice (FR-10 edge). A card whose measure is gone returns an error that says so instead of zero (FR-20 edge).

**Restrictions (FR-08.3).** `fields.visible_fields(person, place)` is applied in four places: the value serializer, the filter backend (a condition on a hidden field is rejected like an unknown field), exports, and the card compiler.

**Validation (FR-08.4).** Each type has a validator class on the server. A type change is allowed only along a list of lossless conversions.

### 8.2 Formulas

**Grammar.** Spreadsheet-like expressions: numbers, quoted text, `TRUE`/`FALSE`, field references written `{Field name}` and stored as field IDs, `+ - * /`, `&` for joining text, comparisons, parentheses, and function calls. Functions are a fixed table: `ROUND`, `ROUNDUP`, `ROUNDDOWN`, `ABS`, `MIN`, `MAX`, `IF`, `AND`, `OR`, `NOT`, `ISBLANK`, `TODAY`, `DAYS`, `WORKDAYS`, `DATEADD`, `CONCAT`, `SUMCHILDREN`, and the built-in inputs start date, due date, estimate, logged time, priority and status group.

**Parser and interpreter.** A hand-written precedence-climbing parser in Python produces a JSON tree. A type checker gives every node a type (number, money with a currency, date, date-time, checkbox, text, option) and rejects mixed currencies. A small interpreter walks the tree. Nothing is passed to `eval`, the database or a template (NFR-05, FR-19.7). Limits: 2,000 characters, 500 nodes, depth 32. There is one implementation; the editor calls `POST /api/od/formulas/check` as the person types and gets positions, plain-language messages and the result for a sample item (FR-19.6).

**Dependencies.** `od_items_formula_dep` records each field or built-in a formula reads, and whether it reads it across sub-items. Saving a formula walks this graph and refuses a cycle.

**Recalculation.**

| Trigger | What runs | Where |
|---|---|---|
| A value or built-in on item X changes | X's formulas that depend on it, in dependency order | Same transaction, so the new result is there when the save returns |
| X has a parent and a formula totals that field across sub-items | The parent's formulas, then its parent's | Job, normally within a second |
| A formula's definition changes | Every item in its scope, in batches of 1,000 | Job |
| Midnight in the organization's time zone | Every item with a formula that uses `TODAY` | Job; only changed results are written |

Because results are stored as ordinary values, filters, sorting, grouping, exports and dashboards treat formulas like any other field, including ones that use `TODAY` (FR-19.4). An error or an empty input stores no value and a short error code; it is never zero.

**Restrictions.** A formula's viewers are the intersection of the viewers of everything it reads, recomputed when any of those change.

### 8.3 Dashboards

A card is a JSON spec: source, filters, optional grouping, one or two measures, and a display type.

```mermaid
flowchart LR
  spec[Card spec + dashboard filters] --> v[Validate against the viewer's visible fields]
  v --> s["access.scoped(source, viewer)<br/>returns a ScopedQuerySet"]
  s --> f[Add filters: same engine as lists]
  f --> g[Group by field or time bucket<br/>in the organization's time zone]
  g --> a[Aggregate: count, sum, average,<br/>median, minimum, maximum]
  a --> c[Combine two measures per group in Python]
  c --> r[Result + computed_at]
```

- **Access comes first and cannot be skipped.** The compiler's entry point takes a `ScopedQuerySet`, a type only `org.access` can build. For work items it is the viewer's member projects plus `Request.objects.visible_to(viewer)`. For approvals, targets, ratings, time entries and budgets it is the same scope reached through the parent item, with `project.money.read` required for money.
- **No SQL text is assembled.** Filters, groupings and aggregates are ORM expressions. Median is `percentile_cont(0.5)` wrapped in an ORM aggregate class.
- **Time limit.** Each card query runs with `SET LOCAL statement_timeout = 5000`. On timeout the card says it took too long and suggests narrowing the filters.
- **Empty values** are left out of averages and returned as a separate count.
- **Drill-down (FR-20.8)** sends the card's filters plus the clicked group to the ordinary item list endpoint, so it is scoped the same way.
- **Twelve cards (NFR-02).** The browser asks for each card separately and in parallel, so one slow card does not hold the others.

**Cache.** The key is `(card id, card version, hash of filters, viewer id)` and it lives 30 seconds in Valkey. A result is never stored under a key that another person can read, so it cannot leak between viewers. `computed_at` is stored with it and shown on the card (FR-20.11). Sharing results between viewers with equal access would save work, but one mistake in "equal" would be a leak, and 50 active people do not need it.

**"Some items are left out" (FR-20.10)** is decided from the card's scope, not from data. See section 15, conflict 3.

## 9. Data model

All tables are new, live in our own migrations, and have a UUID key, `created_at` and `updated_at` unless stated. Foreign keys into Plane's tables are one-way: no Plane table gains a column. Names that admins or managers enter are stored as two columns, `name_en` and `name_ar`, with a check that at least one is filled (FR-07.3).

### 9.1 `core`

| Table | Key columns | Constraints and indexes |
|---|---|---|
| `od_core_org_settings` | `default_locale`, `timezone`, `currency`, `default_calendar_id`, `source_url` | One row |
| `od_core_branding` | `product_name`, `logo_light_id`, `logo_dark_id`, `favicon_id`, `primary_color`, `support_label`, `support_target`, `version` | One row; colour matches `#RRGGBB` |
| `od_core_calendar` | `name_en/ar`, `timezone`, `week` (seven lists of start–end pairs) | |
| `od_core_holiday` | `calendar_id`, `on_date`, `name_en/ar` | Unique `(calendar_id, on_date)` |
| `od_core_audit` | `id` (bigint), `at`, `actor_id`, `actor_name`, `rule_id`, `action`, `target_type`, `target_id`, `target_ref`, `department_id`, `project_id`, `private`, `ip`, `user_agent`, `before`, `after`, `reason` | Guard G5. Indexes `(at)`, `(actor_id, at)`, `(action, at)`, `(target_type, target_id)` |
| `od_core_job` | `kind`, `payload`, `run_at`, `state` (queued, running, done, failed), `attempts`, `max_attempts`, `last_error`, `dedupe_key` | Unique `dedupe_key` where not null. Index `(state, run_at)` |
| `od_core_task_failure` | `task_name`, `task_id`, `error`, `failed_at` | For Plane's own Celery tasks |
| `od_core_email` | `recipient`, `kind`, `locale`, `message` (stored MIME), `state`, `attempts`, `last_error_plain`, `last_error_raw`, `sent_at` | Index `(state, created_at)`. The admin list shows recipient, kind, time and error only |
| `od_core_backup_run` | `kind` (backup, restore test), `started_at`, `finished_at`, `ok`, `detail` | |

### 9.2 `org`

| Table | Key columns | Constraints and indexes |
|---|---|---|
| `od_org_person` | `user_id` (key), `manager_id`, `locale`, `deactivated_at` | `manager_id <> user_id`. Loops refused by walking up the chain under a lock (FR-02.5) |
| `od_org_leave` | `user_id`, `starts_on`, `ends_on`, `stand_in_id`, `set_by` | `ends_on >= starts_on`, `stand_in_id <> user_id` |
| `od_org_group`, `od_org_group_member` | `name_en/ar`; `group_id`, `user_id` | Unique `(group_id, user_id)` |
| `od_org_department` | `name_en/ar`, `code`, `queue_project_id`, `calendar_id` | Unique `code`, unique `queue_project_id` |
| `od_org_department_member` | `department_id`, `user_id` | Unique pair |
| `od_org_audience`, `od_org_audience_entry` | `audience_id`, `kind` (everyone, person, group, department), `user_id`, `group_id`, `department_id` | Check that the column matching `kind` is the only one set. Unique entry |
| `od_org_role` | `key` (built-in only), `name_en/ar`, `place_type`, `permissions` (text array), `tier`, `is_builtin` | Built-in rows cannot be edited or deleted |
| `od_org_grant` | `role_id`, `audience_id`, `place_type`, `department_id`, `project_id`, `created_by`, `revoked_at` | Check that the place columns match `place_type`. Indexes on `department_id`, `project_id`, `audience_id` |
| `od_org_item_access` | `issue_id`, `user_id`, `kind` (emergency, fallback approver), `reason`, `granted_by`, `expires_at` | Index `(user_id, issue_id)` |
| `od_org_invitation` | `email` (lower case), `token_hash`, `expires_at`, `cancelled_at`, `accepted_at`, `preset` (manager, groups, departments, grants), `invited_by` | Unique `email` while open. Only the hash of the secret is stored |
| `od_org_provider` | `provider`, `enabled`, `allowed_domains`, `settings`, `last_test_at`, `last_test_ok` | Unique `provider`. Secrets stay in Plane's encrypted configuration table |
| `od_org_totp` | `user_id` (key), `secret_encrypted`, `confirmed_at`, `recovery_hashes`, `last_step` | |

A **department manager** is a person who holds the built-in Department manager role in that department through any audience. There is no separate flag, so the access rule and the approval rule cannot disagree. Every change that could remove one (revoking a grant, deactivating a person, shrinking a group) checks inside its transaction that at least one active manager remains (FR-03.3). A **project manager** is a holder of `project.manage`.

Sign-in identities use Plane's existing `accounts` table (`provider`, `provider_account_id`; `plane/authentication/adapter/oauth.py:101-130`).

### 9.3 `items`

| Table | Key columns | Constraints and indexes |
|---|---|---|
| `od_items_type` | `issue_type_id` (one-to-one with Plane's `issue_types`), `category` (task, issue, request), `name_en/ar`, `is_milestone`, `project_id`, `department_id` | Plane's table has no endpoints or UI in this edition (`plane/db/models/issue_type.py:14-55`), so we own its use |
| `od_items_field` | `scope_type` (organization, department, project, type), scope columns, `type`, `name_en/ar`, `help_en/ar`, `required`, `default`, `config`, `hidden_at`, `purge_at` | Check that scope columns match `scope_type` |
| `od_items_field_option` | `field_id`, `name_en/ar`, `color`, `position`, `archived` | |
| `od_items_field_role` | `field_id`, `role_id`, `can_view`, `can_edit` | No rows means everyone with access to the item |
| `od_items_value` | See 8.1; `position` (0 for single values), `computed`, `error` | Check exactly one owner. Unique `(field_id, issue_id, position)` and `(field_id, client_id, position)` |
| `od_items_formula` | `field_id` (key), `source`, `tree`, `result_type`, `uses_today`, `uses_children` | |
| `od_items_formula_dep` | `formula_field_id`, `dep_field_id`, `dep_builtin`, `via_children` | |
| `od_items_view` | `owner_id`, place columns, `name`, `layout`, `query`, `audience_id` | A shared view carries no access (FR-10.5): its rows come from the viewer's own scope |
| `od_items_personal_task` | `owner_id`, `title`, `notes`, `due_on`, `priority`, `checklist`, `remind_at`, `recurrence_id`, `done_at` | Manager requires an owner. Index `(owner_id, done_at, due_on)` |
| `od_items_recurrence` | `owner_id`, `frequency`, `interval`, `by_day`, `day_of_month`, `after_done_days`, `next_run_at`, `target` | Built in M2 for personal tasks, reused in M5 for project tasks |
| `od_items_import` | `user_id`, `project_id`, `mapping`, `state`, `created_ids`, `undone_at` | |

### 9.4 `req`

| Table | Key columns | Constraints and indexes |
|---|---|---|
| `od_req_type` | `item_type_id`, `department_id`, `state` (draft, published, retired), `draft`, `current_version_id`, `requester_audience_id`, `resolver_audience_id`, `viewer_audience_id`, `admins_can_read` | |
| `od_req_type_version` | `type_id`, `number`, `definition` (form, chain, targets), `published_by`, `published_at` | Unique `(type_id, number)`. Guard G5 |
| `od_req_help_link` | `type_id`, `url`, `title_en/ar` | `url` starts with `https://` |
| `od_req_status` | `department_id`, `standard`, `name_en/ar`, `state_id` (Plane state), `is_system` | Unique `state_id` |
| `od_req_request` | `issue_id` (key), `type_version_id`, `department_id`, `requester_id`, `submitted_by`, `status_id`, `cycle`, `admins_can_read`, `shared_with_admins_at`, `shared_by`, `idempotency_key`, `submitted_at`, `opened_at`, `resolved_at`, `closed_at`, `reopened_from_id`, `blocked` | Unique `(submitted_by, idempotency_key)`. Indexes `(department_id, status_id)`, `(requester_id)` |
| `od_req_step` | `request_id`, `cycle`, `number`, `name_en/ar`, `rule` (all, any), `state`, `skip_reason`, `flagged_fallback`, `activated_at`, `completed_at`, `remind_at`, `escalate_at` | Unique `(request_id, cycle, number)` |
| `od_req_assignment` | `step_id`, `approver_id`, `sources`, `stand_in_id`, `state` (waiting, decided, superseded, removed, cancelled) | Unique `(step_id, approver_id)`. Indexes `(approver_id, state)`, `(stand_in_id, state)` for "My approvals" |
| `od_req_decision` | `request_id`, `step_id`, `assignment_id`, `decided_by`, `on_behalf_of`, `decision`, `comment`, `also_counts_for`, `decided_at` | Unique `assignment_id`. Comment required unless approving. Guard G5 |
| `od_req_target` | `request_id`, `kind` (response, resolution), `minutes`, `calendar_id`, `started_at`, `due_at`, `warn_at`, `paused_at`, `remaining_minutes`, `warned_at`, `breached_at`, `completed_at`, `met` | Unique `(request_id, kind)`. Partial indexes on `warn_at` and `due_at` for unfinished targets |
| `od_req_rating` | `request_id` (key), `score`, `comment`, `rated_at`, `editable_until` | `score` between 1 and 5 |
| `od_req_link` | `request_id`, `task_id` | Unique pair. Each side is shown only to people who can open it |

Form answers are custom field values on the request's item, so a "price" answer can drive a step condition, a filter and a dashboard without copying. Comments reuse Plane's `issue_comments` with its `access` column: `EXTERNAL` is a public comment, `INTERNAL` is a private note (`plane/db/models/issue.py:467-471`). Plane's default is `INTERNAL`, so a comment written without a choice is private.

### 9.5 `ins`, `auto`, `proj`

| Table | Key columns | Constraints and indexes |
|---|---|---|
| `od_ins_dashboard` | `owner_id`, `name`, `filters`, `view_audience_id`, `edit_audience_id` | |
| `od_ins_card` | `dashboard_id`, `kind`, `title`, `spec`, `layout`, `version` | |
| `od_auto_rule` | place columns, `author_id`, `state` (on, paused, off), `trigger`, `conditions`, `actions`, `consecutive_failures` | |
| `od_auto_run` | `rule_id`, `issue_id`, `chain_id`, `depth`, `outcome`, `error`, `started_at` | Index `(rule_id, started_at)`. Kept 90 days |
| `od_proj_client`, `od_proj_client_contact`, `od_proj_client_project` | `name`, `logo_id`, `notes`, `archived_at`; contact details; link | Unique `(client_id, project_id)`. A client with projects cannot be deleted |
| `od_proj_dependency` | `predecessor_id`, `successor_id`, `type` (FS, SS, FF, SF), `lag_days` | Unique pair, not self. Loops refused under a per-project lock |
| `od_proj_baseline`, `od_proj_baseline_item` | `project_id`, `name`, `taken_by`; `issue_id`, `start_date`, `target_date`, `progress` | |
| `od_proj_template` | `name`, `payload` (tasks with day offsets, fields, dependencies, views, dashboards) | No comments, files or people |
| `od_proj_time_entry` | `issue_id`, `user_id`, `started_at`, `ended_at`, `minutes`, `note`, `entry_date` | Unique `user_id` where `ended_at` is null: one running timer |
| `od_proj_time_lock` | place columns, `locked_until` | |
| `od_proj_rate` | `user_id`, `project_id`, `amount`, `currency`, `starts_on` | Cost uses the rate in force on the entry's date |
| `od_proj_budget`, `od_proj_expense` | `project_id`, `amount`, `currency`; `spent_on`, `note` | |
| `od_proj_health` | `project_id`, `suggested`, `status`, `reason`, `set_by` | |
| `od_proj_report` | `project_id`, `kind`, `options`, `locale`, `page`, `state`, `asset_id`, `created_by`, `error` | |

A client's page and contact details are served only to people who can open at least one of its projects, and its lists of projects and reports are cut to those the viewer can open (FR-21.3, FR-21 edge).

Plane has no time-tracking model in this edition, only a project switch (`plane/db/models/project.py:100`), so `od_proj_time_entry` is new.

## 10. API contracts

Our endpoints live under `/api/od/`. There is one workspace, so paths carry no workspace slug. They use the session cookie and Plane's origin check for writes (`plane/authentication/session.py:56-63`).

**Conventions.**

- Errors are `{"code": "...", "message": "...", "details": {...}}`. `message` is already in the caller's language.
- An item the caller may not open answers **404 with the same body as an item that does not exist** (FR-04 edge).
- A stale or lost race answers **409** with a code the screen can explain.
- Lists are cursor-paged: `?cursor=&per_page=` returns `{"results": [...], "next_cursor": "..."}`.
- Bilingual names are returned as `{"en": "...", "ar": "..."}` plus `label`, already resolved for the caller with fallback.
- No path contains the word `instances`: Plane's session middleware switches to the admin cookie for any path that does (`plane/authentication/middleware/session.py:23`).

**People and access**

| Call | Body or query | Result |
|---|---|---|
| `POST /api/od/invitations/` | `{email, manager, groups[], departments[], grants[{role, place}], locale}` or a CSV file | `201 {id, expires_at, link}`. The link is returned once, so it can be copied when no relay is set (FR-30 edge) |
| `DELETE /api/od/invitations/{id}/` | | `204` |
| `POST /api/od/grants/` | `{role, audience, place}` | `201`; `403 cannot_grant_more_than_you_hold` |
| `GET /api/od/access/explain` | `?person=&place=` or `?person=&item=` | `{reasons: [{kind, role, via, since}]}` |
| `POST /api/od/people/{id}/deactivate` | | `200 {open_requests, pending_approvals, request_types}` listing what still depends on them; `409 last_org_admin` |
| `POST /api/od/items/{id}/emergency-access` | `{reason}` | `201 {expires_at}` |
| `GET /api/od/items/{id}/` | | Read-only item with the fields, comments and files the caller may see |
| `GET /api/od/overview/` | | `{requests: [{department, type, status, age_band, count}], projects: [{name, managers, task_count}]}` |

**Requests**

| Call | Body or query | Result |
|---|---|---|
| `GET /api/od/portal/types/` | `?q=` | Types the caller may submit, grouped by department |
| `GET /api/od/portal/types/{id}/` | `?for=` person | Form of the current version, help links, and `readers`: who will be able to read it |
| `POST /api/od/requests/` | `{type, for, answers}` | `201` draft |
| `POST /api/od/requests/{id}/submit` | Header `Idempotency-Key` | `200 {number, status, steps: [{number, name, rule, state, skip_reason, approvers[], flagged}], next}`; `422` with per-question errors |
| `GET /api/od/requests/{id}/` | | Status label such as "Waiting for approval (step 2 of 3: IT budget)", who it waits for, answers, public comments; private notes only for resolvers and managers |
| `GET /api/od/approvals/mine/` | | Waiting assignments, oldest first |
| `POST /api/od/approvals/{assignment}/decide` | `{decision: approve, reject or send_back, comment}` | `200`; `409 already_decided {by, at}`; `403 own_request` |
| `GET /api/od/queues/{department}/items` | `filters`, `group_by`, `order_by`, `cursor` | Same row shape as Plane's task lists, plus `fields` |
| `POST /api/od/requests/{id}/take` | | `200`; `409 already_taken {by}` |
| `POST /api/od/requests/{id}/status` | `{status}` | `200`; `409 not_a_working_status` |
| `POST /api/od/requests/{id}/{resolve, confirm, reopen, cancel, share-with-admins}` | | `200` |
| `POST /api/od/requests/{id}/comments` | `{body, private}` | `201` |
| `POST /api/od/requests/{id}/rating` | `{score, comment}` | `200`; `409 rating_closed` after 7 days |

**Fields, formulas, dashboards, reports**

| Call | Body | Result |
|---|---|---|
| `PUT /api/od/items/{id}/values` | `{field_id: value}` | `200` with values and recomputed formulas; `422` per field |
| `POST /api/od/formulas/check` | `{source, scope, sample_item}` | `{ok, result_type, sample_result, errors: [{from, to, message}]}` |
| `POST /api/od/dashboards/{id}/cards/{card}/data` | `{filters}` | `{computed_at, groups: [{key, label, values[], empty_count}], scope_notice, error}` |
| `POST /api/od/projects/{id}/reports` | `{kind, sections, from, to, locale, page, orientation, client, fields, preview}` | `202 {id}`; `GET` returns state and a signed download link |

**Settings**

| Call | Note |
|---|---|
| `GET /api/od/branding/` | Open to everyone, including the sign-in page. Name, logo links, colour, support contact, version |
| `PUT /api/od/settings/branding/` | Returns `warning` and `suggested_color` when contrast is below 4.5:1 (FR-01.4) |
| `GET /api/od/settings/email/` | Returns `password_set: true or false`, never the password (FR-30.4) |
| `PUT /api/od/settings/email/` | A missing `password` keeps the stored one |
| `POST /api/od/settings/email/test` | `{to}` gives `{ok, explanation, relay_reply}` |
| `GET /api/od/settings/email/failures/`, `POST …/{id}/retry` | FR-30.5 |
| `GET /api/od/health/live`, `/ready` | Open. `ready` checks the database, cache and broker |

## 11. Cross-cutting strategy

### 11.1 Code placement and upstream merges

| Concern | Where it lives | Plane file touched |
|---|---|---|
| Django apps | `apps/api/orgdesk/` | None. `orgdesk/settings/production.py` starts with `from plane.settings.production import *` and adds our apps, middleware, template directory, email backend and URL file. `DJANGO_SETTINGS_MODULE` is set in our compose file; Plane's entry points only use `setdefault` (`apps/api/manage.py:10`, `plane/wsgi.py:16`, `plane/asgi.py:13`, `plane/celery.py:20`) |
| URLs | `orgdesk/urls.py` lists ours, a few overrides, then `include("plane.urls")` | None |
| Migrations | `orgdesk/*/migrations/` | None. Plane's lockfile command only lists apps whose name starts with `plane.` (`plane/db/management/commands/makemigrations.py:43-47`), so ours never appear in `migrations_lockfile.txt` |
| Scheduled jobs | `orgdesk/core/apps.py` adds entries to `app.conf.beat_schedule` and removes `push-instance-metrics` | None |
| Email templates | `orgdesk/templates/emails/…`, listed first in `TEMPLATES["DIRS"]` | None |
| Tests | `apps/api/orgdesk/tests/`; markers registered in our `conftest.py` | None |
| Deployment | `deployments/orgdesk/docker-compose.yml`, `apps/proxy/Caddyfile.orgdesk`, `apps/api/bin/docker-entrypoint-api-orgdesk.sh` | None |
| Web | `apps/web/orgdesk/`, `apps/web/app/(orgdesk)/` | Section 12 |

**Patch register.** `docs/PATCHES.md` lists every change to a Plane file with its reason and requirement. Each change is wrapped in `ORGDESK-PATCH(Pn)` comments. A test counts the markers in the tree and fails if the register and the code disagree.

**Merge routine**, run for each Plane release:

1. `git fetch upstream --tags`, then merge the release tag into a branch named `upstream/<version>`. The remote already exists and its push address is disabled.
2. Resolve conflicts. They can only be in files named in the register; anything else means somebody edited Plane outside the rules.
3. Run the route test. New Plane routes fail it until each gets a decision.
4. Run the canary sweep, the access matrix and the guard tests.
5. Run `pnpm --filter=@plane/i18n sync:check`. New English keys fail it until they have Arabic.
6. Run Plane's migrations and ours on a copy of production data.
7. Read Plane's release notes for new background tasks and new outbound calls, and update the gate decisions and section 11.9 if needed.

### 11.2 Languages and right-to-left

**The 22-locale check.** `packages/i18n/scripts/sync-check.ts` reads locale folders from disk and fails when a folder lacks a key that English has (lines 96-121, 131, 172-173). It does not read the list of supported languages.

| Option | Effect on merges | Effect on FR-07.6 |
|---|---|---|
| Put our strings in Plane's namespaces for all locales | We would maintain 21 languages nobody sees | — |
| Delete the 20 unused locales | A modify/delete conflict in up to 560 files on every merge | Good |
| **Add `ar` as a locale for Plane's strings; keep ours in a separate catalogue** | No conflicts; Plane's 22 folders stay untouched | Plane's check enforces Arabic for Plane's strings, ours enforces it for our strings |

Chosen: the third.

- `packages/i18n/src/locales/ar/` gets all 28 namespaces, 3,939 keys. This is the largest single task in M1.
- Our strings live in `apps/web/orgdesk/i18n/{en,ar}/*.json` and are added to the same i18next instance at start. `apps/web/orgdesk/i18n/check.ts` fails CI when the two languages differ in keys or in placeholders.
- The language pickers offer English and Arabic only. The other folders remain on disk for merges.
- The server keeps a small catalogue of its own, `orgdesk/locale/{en,ar}.json`, for emails, error messages and report labels.

**Right-to-left.**

- `<html lang dir>` is set when the app starts and when the language changes. Today `lang` is fixed to `en` and `dir` is never set (`apps/web/app/root.tsx:58`, `packages/i18n/src/core/set-language.ts:16`).
- The component library already supports it: `@makeplane/propel` 0.9.7 uses logical classes and ships a `DirectionProvider`, which we mount at the root.
- Plane's own code has about 550 physical classes such as `ml-2` and `text-left` (456 in web). Rewriting them in source would conflict with every merge. Instead, a small PostCSS plugin of ours runs after Tailwind and rewrites physical declarations in the compiled stylesheet to logical ones: `margin-left` to `margin-inline-start`, `left` to `inset-inline-start`, `text-align: left` to `start`, and so on. In left-to-right the result is identical. In right-to-left everything mirrors. A subtree marked `dir="ltr"` stays unmirrored, which is how the Gantt chart, code and item codes such as `IT-142` are kept left to right (FR-07 edges).
- What the plugin cannot fix is found by a screenshot sweep of the main screens in Arabic and patched one by one: horizontal transforms, direction arrows, and JavaScript that computes positions.
- New code uses logical classes only; a lint rule enforces it in `apps/web/orgdesk/`.
- Mixed text (FR-07.4): values typed by people are rendered with `dir="auto"`, and codes and numbers are wrapped in `<bdi>`.

**Bilingual names (FR-07.3).** Two columns in our tables; the serializer returns both and a resolved `label`. Plane's own names (project and state names) stay single-valued; request statuses get both languages through `od_req_status`.

### 11.3 Branding at run time

One row, `od_core_branding`, with a `version` that goes up on every save.

| Surface | How it reads the brand |
|---|---|
| Web | Fetches `/api/od/branding/` before first paint (it already waits for `/api/instances/`, `apps/web/lib/wrappers/instance-wrapper.tsx:25-29`). Sets the title, favicon and manifest link, and applies the colour with Plane's existing `applyCustomTheme` (`packages/utils/src/theme/theme-application.ts:94-144`), on the sign-in page too. Plane's two logo components render the uploaded logo, or the name as text |
| Text that says "Plane" | An i18next post-processor replaces the word "Plane" with the product name in every translated string, so the 106 English occurrences need no edits |
| Admin console | Same endpoint for title and logo |
| Emails | Our base template reads the row when rendering; the logo is attached inline, not loaded from another site |
| PDFs | The report model carries the name, colour and logo |

Saving needs no restart because every surface reads the row, at most 60 seconds stale through an HTTP cache keyed by `version`.

Logos may be PNG, JPEG, WebP or SVG. An SVG is parsed with `lxml` (already installed) against a list of allowed elements and attributes and is refused if anything else is found. Logos are only ever shown through `<img>`.

The About page is one of our routes. It shows the licence, the `source_url` from organization settings and "based on Plane", and it has no branding switch (FR-01.5).

### 11.4 PDF

What the installed libraries can do, checked on this machine:

- `@react-pdf/textkit` 7.0.1 (inside `@react-pdf/renderer` 4.8.1) splits text into bidirectional runs with `bidi-js`, shapes each run with `fontkit`, then reverses right-to-left runs (`textkit.js:1083-1150, 1195-1220, 1956-1990`).
- A script run against the installed `fontkit` 2.0.4 and Noto Naskh Arabic produced joined letter forms and the lam-alef ligature, and the glyph order after textkit's reversal matched fontkit's own right-to-left output.
- **No Arabic font is in the repository.** The live server registers Latin Inter only (`apps/live/src/lib/pdf/plane-pdf-exporter.tsx:20-51`).
- A whole right-to-left page was **not** rendered and looked at; no PDF rasterizer is installed here.

| Option | Arabic | Long timelines | Cost |
|---|---|---|---|
| **`@react-pdf/renderer` in the live server** | Shaping verified at glyph level; page-level layout to be proven by a spike | We lay out pages ourselves, so we repeat task names on each page | Already installed and already used for page export; no new service |
| WeasyPrint in the Celery worker | HarfBuzz shaping, the reference quality | CSS paged media repeats table headers | New Python package and system libraries in an Alpine image; charts need a second implementation |
| Headless Chromium | Perfect | Print CSS | A new service of about 1 GB and several hundred MB of memory per render |

Chosen: the first, with the second as the named fallback. The boundary makes the swap cheap:

1. Django builds a **report model**: plain JSON with every label already translated, every number formatted, every section and card already computed with the report creator's access, and private notes, costs and names left out unless chosen (FR-23.3).
2. The Celery worker posts it to `POST /live/od/pdf-render` with the shared secret the live server already uses (`apps/live/src/controllers/document.controller.ts:27-31`, `apps/live/src/lib/auth-middleware.ts:17`).
3. The renderer has no database access and no permissions logic. It draws: text, tables, bars, lines and pies as vector shapes, and the timeline as rectangles. It runs in a Node worker thread so page editing is not blocked.
4. The worker stores the PDF as a file asset, completes the `od_proj_report` row and notifies the person (FR-23.5, FR-23.6).

A timeline is cut by Django into pages of N columns by M rows; each page repeats the task-name column and the date header. Preview is the same call limited to the first five pages. We bundle Noto Sans Arabic and Inter, both under the Open Font Licence.

### 11.5 Working time, scheduled work, automation, notifications

**Working time.** `core.calendar.add_working_time(start, minutes, calendar)` and `working_minutes_between(a, b, calendar)` are the only two functions that know about hours, holidays and time zones. A department uses its own calendar or the organization's.

**Time targets (FR-15).** When a request becomes Open, the engine creates the response and resolution targets from the type version and priority and computes `due_at` and `warn_at` (80%). Entering Waiting for requester stores the remaining minutes and clears `due_at`; leaving it recomputes from now. A priority change recomputes from the original start. Reopening continues the resolution target. Time in approval is read from the steps' `activated_at` and `completed_at`.

**One mechanism for anything that happens later.** A row in `od_core_job`, written in the same transaction as the change that causes it:

- A beat task every 15 seconds claims due rows with `FOR UPDATE SKIP LOCKED` and hands each to a Celery task. Right after commit the row is also sent directly, so most jobs start within a second.
- A handler must be safe to run twice. A failure sets a later `run_at`: 1 minute, 5 minutes, 30 minutes, 2 hours, 12 hours. After the last attempt the row is `failed` and appears on the org admins' "Background jobs" page (NFR-09).
- Failures of Plane's own Celery tasks are caught with Celery's `task_failure` signal and listed on the same page.
- Because jobs are rows, they survive a broker restart, are in the backup, and catch up after downtime. A recurring task missed while the server was down is created once (FR-24 edge), because the handler advances `next_run_at` past now.

Jobs that use it: target warnings and breaches, approval reminders and escalations, closing five working days after resolution, stand-in refresh, recurring and reminder jobs for tasks, formula recalculation, the daily `TODAY` run, emergency access expiry, field purge after 30 days, report rendering, emails, automation runs, backup age checks.

**Automation (FR-17).** A change to an item emits an event with a `chain_id` and a `depth`. A matching rule becomes a job. Its actions call the same services as people do, as the rule's author: each action re-checks `access.can(author, …)` and stays within the rule's department or project. Changes made by a rule emit events with `depth + 1`; at depth 10 the chain stops and is reported. Ten failures in a row switch the rule off and notify the author. When the author is deactivated, their rules are paused. The action list is a fixed enumeration with no approval action.

**Notifications (FR-14).** `core.notify(event, recipients)` checks that each recipient may open the item, then writes a row in Plane's `notifications` table, so there is one bell. The row holds only what that recipient may see, so a private note never reaches the requester. Emails are jobs: "you must act" is sent at once; other updates for the same person and item are merged into one email after five minutes, through the job's `dedupe_key`. Access is checked again when the email is sent.

**Email delivery (FR-30).** `EMAIL_BACKEND` is set to our subclass of Django's SMTP backend. Plane sends every email through `get_connection(...)`, which uses that setting, so every email, Plane's included, passes one place. It applies the sender name, replaces "Plane" in subjects, records the result in `od_core_email`, and on failure stores the relay's reply. `core.mail.explain()` turns `smtplib` errors into plain sentences. Settings are read from the database for each send (`plane/license/utils/instance_value.py:17-59`), so a change needs no restart. If the secret key changed and the password no longer decrypts, the settings page says so and asks for it again.

### 11.6 Audit log

- **Writing.** `core.audit.record(action, actor, target, before, after, reason)` is called by the services, inside their transactions. `action` is an enumeration, and each action has a schema of keys allowed in `before` and `after`. Schemas contain identifiers and setting names, never titles, answers, comments or file names. Keys marked secret are dropped (FR-06.7).
- **References.** An entry about a request, task or project stores its ID and its number, for example `IT-142`. An approval entry points at the decision row and does not copy the comment.
- **Immutability.** There is no update or delete endpoint, the model refuses to save an existing row, and guard G5 refuses the SQL. A hash chain was considered and left out: FR-06.5 is about the product, and the spec accepts that database access is outside its scope.
- **Reading (FR-06.3).** The list endpoint requires `org.audit.read`. For each entry about a private item it asks `access.can_open(viewer, item)`. If not, the entry shows the time, the action, the place and the number, and hides the actor and details (section 15, conflict 2).
- **Always with a reason.** Emergency access, sharing with org admins and self-granted access cannot be recorded without `reason` (FR-06.4).
- **Other.** `actor_name` is copied at write time, so a deactivated person still appears. `rule_id` names an automation rule. Exporting the log is itself recorded.

### 11.7 Deployment, proxies and backups

**Topology.** The owner's load balancer or IAP ends HTTPS and forwards plain HTTP to the Caddy container. Only Caddy publishes a port. The public `space` app and its routes are not deployed.

**Trusted proxies (NFR-14).** One setting, `TRUSTED_PROXIES`, a list of the load balancers' address ranges, feeds two places:

- Caddy's `trusted_proxies`. The shipped default is `0.0.0.0/0`, which trusts everyone (`apps/proxy/Caddyfile.ce:33`, `.env.example:44`). Our compose file refuses to start without an explicit value.
- A Django middleware that works out the client address by reading `X-Forwarded-For` from the right and skipping trusted ranges. It then replaces the header with that single address and drops `X-Forwarded-Proto` when the sender is not trusted. This matters because Plane takes the first address in the header as given (`plane/utils/ip_address.py:199-205`) and believes `X-Forwarded-Proto` from anyone (`plane/settings/production.py:15`).

**HTTPS (NFR-04).** `WEB_URL` starts with `https://`, which turns on secure cookies (`plane/settings/common.py:429-445`). Caddy adds `Strict-Transport-Security`. The load balancer redirects HTTP to HTTPS.

**Sign-in behind IAP.** The app ignores identity headers from IAP and always requires its own session. The gate and the access module do not know or care whether a firewall is in front.

**Health checks.** `/api/od/health/live` and `/ready` are open and reveal nothing. Load balancers call them directly.

**Backups (NFR-07, NFR-08).** A `backup` container runs once a day:

1. `pg_dump` in custom format.
2. A mirror of the file bucket.
3. A copy of both to an **off-server target** named in settings: a bucket or mounted share. Without it the server-loss target of NFR-08 cannot be met, so the readiness check warns when none is set.
4. A row in `od_core_backup_run`. Org admins see the age of the last backup and a warning after 26 hours.

`restore.sh` rebuilds a server from a backup: compose up, restore the database, mirror the files back. `restore-test.sh` restores the latest backup into a scratch database, compares row counts and the newest audit entry, checks ten random files by checksum, and records the result. It is run before launch and each quarter. The secret key is kept in the owner's secret store, because encrypted settings cannot be read without it. Valkey and RabbitMQ are not backed up; nothing durable lives there.

### 11.8 Sign-in

- **Matching (FR-05.3).** `identity.resolve_user()` replaces Plane's lookup by email alone (`plane/authentication/adapter/base.py:315`). It looks for an `accounts` row with the provider and the provider's permanent ID. If there is none, it accepts a verified email on a domain approved for that provider and links it. If the account found by email is already linked to a different permanent ID at that provider, it refuses and notifies org admins: the address has been given to someone new.
- **Google domain (FR-05.2).** The provider passes on Google's `hd` value; a mismatch is refused. Plane already refuses unverified emails (`plane/authentication/provider/oauth/google.py:112-116`).
- **Invitations (FR-02.3, SRS section 8.1).** Plane lets anyone register an invited address, because it only checks that an invitation exists (`plane/authentication/adapter/base.py:108`). `invitations.may_register()` replaces that check: password registration must present the invitation's secret, and single sign-on must match an open invitation. We use our own invitation table; Plane's invitation routes are disabled. On first sign-in the presets are applied in one transaction (FR-02.2).
- **Deactivation (FR-02.6).** Sessions are rows with an indexed `user_id` (`plane/db/models/session.py:17-20`), so they are deleted at once. The account is made inactive and the projector removes its memberships; history stays.
- **Testing a method (FR-05.6).** A test sign-in runs the provider round trip with a marker in the state and reports the result without starting a session. A method can be switched on only after a passing test of its current settings. The last enabled method cannot be switched off.
- **Emergency sign-in (FR-05.7).** One local account can enter the admin console at `/god-mode` with a password and a time-based code (`pyotp`, new, required by this criterion). Our sign-in view wraps Plane's. The account has no grants and is not a workspace member, so it can repair sign-in and email settings and read nothing else.
- **M7.** OpenID Connect reuses the Google path with a discovery document. SAML adds `python3-saml`. Both feed the same `resolve_user()`.

### 11.9 Privacy and outbound calls (NFR-06)

| Plane behaviour | Citation | What we do |
|---|---|---|
| Usage metrics pushed to `telemetry.plane.so` every six hours, on by default | `plane/celery.py:56-59`, `plane/license/models/instance.py:35`, `plane/utils/otlp_endpoints.py:19` | The beat entry is removed, the flag is forced off at start, and the console cannot turn it on |
| Scout APM loaded in production | `plane/settings/production.py:17` | Removed from the app list in our settings |
| Version check against GitHub at every API start | `plane/license/management/commands/register_instance.py:35-46` | Our entry script calls a subclass of the command that skips it |
| Email templates load images from other sites | `apps/api/templates/emails/**` | Our templates attach images |
| The instance endpoint tells anonymous callers the instance ID and email allowlist | `plane/license/api/serializers/instance.py:16` | A wrapper view in our URL file removes those fields |

### 11.10 Errors, logging and tests

**Errors.** Services raise typed errors that carry a code; one handler turns them into the response shape in section 10. Unexpected errors return a generic message and a request ID. Background failures follow 11.5.

**Logging.** Plane's JSON logs stay. Ours add the request ID, the person's ID, the route decision and the outcome. Logs never contain item content, answers, comments, tokens or passwords.

**Tests.** Plane's layout is kept: pytest markers `unit`, `contract`, `smoke` in the Docker test stack.

| Test | What it proves | Fails when |
|---|---|---|
| **Route decisions** | Every URL pattern the server resolves has exactly one gate decision, and every `od` view declares an access rule | An endpoint is added, by us or by Plane, without an access decision; or a decision is left behind |
| **Canary sweep** | A fixture creates a request, a personal task and a private project task whose every text field holds a unique marker. Nine personas (org admin with no other grant, unrelated employee, requester, approver, stand-in, resolver of another type, manager of another department, member of another project, anonymous) call every allowed `GET` route with IDs from the fixture. No response may contain a marker unless the persona is on that item's allow list, and a refusal must be a 404 | Any route, old or new, shows content to the wrong person |
| **Access matrix** | A table of permission × role × place, with at least one allow and one deny case per permission in the catalogue | A permission is added without tests (NFR-12) |
| **Requirement coverage** | Tests carry `@pytest.mark.fr("FR-12.7")`. A meta-test reads the criteria of FR-04, FR-12, FR-13 and FR-16 from `docs/specs/` and fails if one has no test | An approval outcome or access rule lacks a test (NFR-12) |
| **Approval engine** | Table-driven tests for every transition and every edge in the specs, and two-connection tests for the races in 7.4 | |
| **Guards** | Each of G1–G6 refuses the forbidden write | |
| **Patch register** | Markers in code equal entries in `docs/PATCHES.md` | |
| **Formulas** | Golden files for parse, type and evaluate; random input never raises anything but a formula error and never exceeds the limits | |
| **Languages** | Plane's sync check and our catalogue check | A string exists in one language only (FR-07.6) |
| **Screens** | Playwright (new, development only) drives the milestone acceptance path in English and Arabic on a phone-sized and a desktop window, with `axe` checks (NFR-10, NFR-11) and Arabic screenshots | |
| **Load** | A command seeds 250 people, 100,000 items and ten fields each; a script replays the 20 most-used calls with 50 concurrent sessions and reports the 95th percentile, and the time for a 12-card dashboard | NFR-01 or NFR-02 is missed. Run at the end of M2 and M4 |
| **Restore** | `restore-test.sh` | NFR-07 |

## 12. Plane files to patch

Everything not listed is untouched. New files are not patches.

| ID | File | Change | Why | From |
|---|---|---|---|---|
| P1 | `apps/api/plane/authentication/adapter/base.py` | Lines 99-117: sign-up check calls `invitations.may_register()`. Line 315: lookup calls `identity.resolve_user()` | FR-02.3, FR-05.3, SRS §8.1 | M1 |
| P2 | `apps/api/plane/authentication/utils/user_auth_workflow.py` | Lines 8-9: call `invitations.on_sign_in()` | FR-02.2 | M1 |
| P3 | `apps/api/plane/authentication/provider/oauth/google.py` | Lines 117-126: pass `hd` on | FR-05.2 | M1 |
| P4 | `apps/api/plane/license/api/serializers/configuration.py` | Lines 15-21: never return a decrypted value; return `is_set` | FR-30.4 | M1 |
| P5 | `apps/api/plane/license/api/views/configuration.py` | Lines 47-53: an empty value for an encrypted key keeps the stored one | FR-30.4 | M1 |
| P6 | `apps/api/plane/utils/filters/__init__.py` | Line 8: export our backend subclass | FR-08.5, FR-10.1 | M2 |
| P7 | `apps/api/plane/utils/order_queryset.py`, `apps/api/plane/utils/grouper.py` | One hook call in each of four functions | FR-08.5 | M2 |
| P8 | `apps/api/plane/app/views/issue/relation.py`, `apps/api/plane/app/serializers/issue.py` | Related items pass through `access.visible_issue_ids()`; unknown targets answer 404 | FR-04.13, FR-22 edge | M1 |
| W1 | `apps/web/app/routes/extended.ts` | Our routes | Designed extension point | M1 |
| W2 | `apps/web/app/root.tsx` | Title, icons, `lang`, `dir` | FR-01.2, FR-07.2 | M1 |
| W3 | `apps/web/lib/wrappers/instance-wrapper.tsx`, `store-wrapper.tsx` | Load branding, apply colour, mount `DirectionProvider` | FR-01.2, FR-07.2 | M1 |
| W4 | `apps/web/store/root.store.ts` | Register our root store; sign-out resets to the organization's language (line 143) | FR-07.1 | M1 |
| W5 | `apps/web/components/workspace/sidebar/sidebar-menu-items.tsx`, `packages/constants/src/workspace.ts` | Navigation entries | FR-11, FR-14, FR-20 | M1 |
| W6 | `packages/blocks/src/icons/brand/plane-lockup.tsx`, `plane-logo.tsx` | Render the uploaded logo | FR-01.2 | M1 |
| W7 | `packages/i18n/src/constants/language.ts`, `types/language.ts`, `core/instance.ts`, `core/set-language.ts` | Add `ar`; set `lang` and `dir`; brand post-processor; load our catalogue | FR-07 | M1 |
| W8 | `packages/tailwind-config/postcss.config.js` | Add the logical-property plugin | FR-07.2 | M1 |
| W9 | `apps/web/components/settings/profile/content/pages/preferences/language-and-timezone-list.tsx`, `apps/web/components/power-k/ui/pages/preferences/languages-menu.tsx` | Offer English and Arabic | FR-07.1 | M1 |
| W10 | `apps/web/components/account/auth-forms/auth-header.tsx`, `apps/web/components/core/page-title.tsx` | Product name | FR-01.2 | M1 |
| W11 | Right-to-left fixes found by the sweep | Each is added to the register when made | FR-07.2 | M1 on |
| W12 | `packages/types/src/rich-filters/*/extended.ts`, `packages/shared-state/src/store/work-item-filters/adapter.ts`, `apps/web/components/issues/issue-modal/provider.tsx`, column components under `apps/web/components/issues/issue-layouts/` | Custom field conditions, values and columns. The first three are stubs Plane left for this | FR-08.5, FR-10 | M2 |
| W13 | Plane's notification list item component | Link our notices to our pages | FR-14.2 | M3 |
| W14 | `apps/web/components/gantt-chart/**`, `apps/web/store/timeline/base-timeline.store.ts` | Draw dependencies, keep the chart left to right. Dependencies are a stub today (`base-timeline.store.ts:85, 344-345`) | FR-22 | M5 |
| A1 | `apps/admin/components/common/controller-input.tsx` and the email and Google forms | Secrets are write-only | FR-30.4 | M1 |
| A2 | `apps/admin/app/root.tsx` | Title and logo | FR-01.2 | M1 |
| A3 | Admin sign-in form | Second factor | FR-05.7 | M1 |
| L1 | `apps/live` router | Register the PDF route | FR-23 | M5 |

That is 26 register entries. Thirty-four files are pinned today; entries W11 to W14 name areas whose exact files are pinned when their tickets are cut.

## 13. Milestones

| | Requirements | Notes on sequence |
|---|---|---|
| **M1** Foundation | FR-01 to FR-07, FR-30 | See 13.1. The parts of FR-04 and FR-06 that are about requests are built in M3, when requests exist |
| **M2** Fields and types | FR-08, FR-09 (types, forms, versions, publish), FR-10, FR-29 | The recurrence table is built here for personal tasks. "My work" shows personal and assigned tasks; its request sections arrive in M3 |
| **M3** Requests | FR-11 to FR-16, FR-18; FR-04.6, 04.9, 04.10, the request side of 04.8 and 04.11; FR-02.6 dependency lists | Working calendars are built here |
| **M4** Dashboards and automation | FR-17, FR-19, FR-20 | Time and budget sources join in M6 |
| **M5** Projects and clients | FR-21 to FR-24, FR-28 | Starts with the PDF spike |
| **M6** Time and money | FR-25 to FR-27 | Adds sources to dashboards, formulas and reports |
| **M7** More sign-in | FR-05 OpenID Connect and SAML | |

### 13.1 M1 build order

Each line is one ticket. "After" lists what must be finished first. Tickets with the same prerequisites can be worked in parallel.

| # | Ticket | Delivers | Serves | After |
|---|---|---|---|---|
| 1 | Package skeleton | `orgdesk` package, settings and URL files, compose file, entry script, `docs/PATCHES.md`, marker test, test wiring | NFR-12, SRS §4 | — |
| 2 | Route gate | Middleware, a decision for every existing route, the route decision test | NFR-03, FR-04.13 | 1 |
| 3 | Database guards | `guards.sql` with G2 and G4, the migration and test fixture that apply it, guard tests. The migration first sets every existing project to secret | FR-04.13 | 1 |
| 4 | Proxy and privacy | Trusted-proxy middleware, health endpoints, HTTPS settings, telemetry and version check off, instance endpoint wrapper | NFR-04, NFR-06, NFR-14 | 1 |
| 5 | Audit log | Table, guard G5, `audit.record()`, schemas, list with redaction, filter, export | FR-06 | 1 |
| 6 | Jobs and email | Job table and runner, email backend, failure list, retry, Celery failure capture | FR-30.2, FR-30.5, NFR-09 | 1 |
| 7 | Email settings | Settings and test endpoints, plain-language errors, patches P4, P5, A1 | FR-30.1, .3, .4 | 5, 6 |
| 8 | People, groups, departments | Bootstrap of the single workspace and its system owner; person record, manager with loop check, groups, departments with a sealed queue project, audiences; guards G3 and G6 | FR-02.5, FR-03 | 3, 5 |
| 9 | Roles and grants | Catalogue, built-in roles seeded, custom roles, grants, `can`, `permissions`, `explain`, grant limits, self-grant notice; the bootstrap command names the first org admin | FR-04.1–04.5, 04.12, 04.14 | 8 |
| 10 | Projector | Sync into Plane's tables, minute reconcile, project creation through grants. Its migration turns existing workspace admins into members and then applies guard G1. Every Plane screen used by a member and by a project manager is exercised without a workspace admin | FR-03.6, FR-04.7 | 9 |
| 11 | Relations patch | P8 and its tests | FR-04.13 | 9 |
| 12 | Invitations | Table, single and CSV invite, link, expiry, cancel, presets on first sign-in, patches P1 (sign-up) and P2 | FR-02.1–02.4, SRS §8.1 | 9, 6 |
| 13 | Identity | `resolve_user`, Google domain check, reuse refusal, patches P1 (lookup) and P3, method switches and test, last-method rule | FR-05.1–05.6, SRS §8.3 | 12 |
| 14 | Emergency sign-in | TOTP enrolment and check on the console, recovery codes, patch A3 | FR-05.7 | 13 |
| 15 | Deactivation | Sessions ended, last-admin rule, dependency list endpoint | FR-02.6 | 10 |
| 16 | Emergency access and item view | `od_org_item_access`, read-only item endpoint for project tasks, expiry job, notices | FR-04.11 | 10, 5, 6 |
| 17 | Branding | Table, endpoints, SVG check, contrast suggestion, email base template, patches W2, W3, W6, W10, A2, About page | FR-01 | 6 |
| 18 | Right-to-left foundation | `ar` in the language list, `lang` and `dir`, `DirectionProvider`, the CSS plugin and its spike report, patches W4, W7, W8, W9 | FR-07.1, .2, .4 | 1 |
| 19 | Arabic translation of Plane | `locales/ar` for 28 namespaces, reviewed by an Arabic reader | FR-07.1, .6 | 18 |
| 20 | Our catalogue | English and Arabic catalogues on web and server, parity check, bilingual name helper | FR-07.3, .5, .6 | 18 |
| 21 | Org admin screens | People, invitations, groups, departments, roles, grants with "why", audit, branding, email, sign-in, background jobs, overview (projects), patches W1, W5 | FR-02 to FR-06, FR-04.8 | 7–17, 20 |
| 22 | Right-to-left sweep | Arabic screenshots of the main screens, fixes (W11) | FR-07.2 | 19, 21 |
| 23 | Backups | Backup container, off-server copy, restore and restore-test scripts, status for org admins, runbook | NFR-07, NFR-08, SRS §8.2 | 4 |
| 24 | Access tests and baseline | Canary sweep and access matrix complete, requirement-coverage meta-test, load seed and first measurement | NFR-01, NFR-03, NFR-12 | 21 |

M1 is done when an invited person signs in with Google, in Arabic or English, and sees only what their roles allow, with tickets 23 and 24 green.

## 14. Traceability

### 14.1 Features

| ID | Component | How |
|---|---|---|
| FR-01 | `core.branding`; patches W2, W3, W6, W10, A2 | 11.3 |
| FR-02 | `org` people and invitations; patches P1, P2 | 9.2, 11.8 |
| FR-03 | `org` groups, departments, audiences, projector | 6.1, 6.2, 9.2 |
| FR-04 | `org.access`, gate, guards, `ins.overview`, item access | 5, 6 |
| FR-05 | `org.identity`, console TOTP; patches P1, P3, A3 | 11.8 |
| FR-06 | `core.audit` | 11.6 |
| FR-07 | `ar` locale, our catalogues, CSS plugin, bilingual columns | 11.2 |
| FR-08 | `items` fields and values; patches P6, P7, W12 | 8.1 |
| FR-09 | `items` types, `req` types and versions | 7.1, 9.3, 9.4 |
| FR-10 | Filter backend subclass, `od_items_view` | 8.1 |
| FR-11 | `req` portal endpoints | 10, 5.3 |
| FR-12 | `req.service` approval engine | 7 |
| FR-13 | `req.service` lifecycle, `od_req_status`, comments with `access` | 7.2, 9.4 |
| FR-14 | `core.notify`, "My approvals", email jobs | 11.5 |
| FR-15 | `od_req_target`, `core.calendar`, jobs | 11.5 |
| FR-16 | `od_org_leave`, stand-in logic | 7.3 |
| FR-17 | `auto` | 11.5 |
| FR-18 | `od_req_help_link`, `od_req_rating` | 9.4 |
| FR-19 | `items.formulas` | 8.2 |
| FR-20 | `ins` cards and compiler | 8.3 |
| FR-21 | `proj` clients, shared value table | 9.5, 8.1 |
| FR-22 | `od_proj_dependency`, baselines; patch W14 | 9.5 |
| FR-23 | `proj.reports`, live renderer; patch L1 | 11.4 |
| FR-24 | `od_proj_template`, `od_items_recurrence`, jobs | 9.5, 11.5 |
| FR-25 | `od_proj_time_entry`, locks | 9.5 |
| FR-26 | `proj` workload query over time, calendars and leave | 9.5, 15 |
| FR-27 | Budgets, rates, expenses, health, `project.money.read` | 9.5 |
| FR-28 | `items` import and export through the same query and field visibility; cells that start with `=`, `+`, `-` or `@` are prefixed; UTF-8 with a byte-order mark for Excel | 8.1 |
| FR-29 | `od_items_personal_task` with an owner-required manager | 5.1, 5.3 |
| FR-30 | `core.mail`, settings endpoints; patches P4, P5, A1 | 11.5 |

### 14.2 Quality requirements

| ID | How the design meets it |
|---|---|
| NFR-01 | Typed, indexed value table; cursor paging; access context loaded once per request; load test at the end of M2 and M4 |
| NFR-02 | Cards fetched in parallel, each with a 5-second limit and a 30-second per-viewer cache; aggregates use the per-field indexes |
| NFR-03 | Default-deny gate, one access module, managers that refuse unscoped reads, database guards, canary sweep over every route |
| NFR-04 | HTTPS ends at the owner's load balancer; secure cookies and HSTS; only the proxy publishes a port |
| NFR-05 | Formulas and conditions are parsed into trees and interpreted against a fixed function table; filters and cards go through the ORM |
| NFR-06 | Telemetry, APM and the version check are removed; emails carry their own images; the only outbound calls are the relay, the sign-in provider and the backup target |
| NFR-07 | Daily backup container; `restore-test.sh` before launch and each quarter, recorded and shown to org admins |
| NFR-08 | Off-server copy each day gives at most 24 hours of loss; a scripted restore onto a fresh server meets four hours, to be timed in the first drill |
| NFR-09 | Job table with five retries and a failure page; Celery failure signal for Plane's tasks |
| NFR-10 | The portal is a set of our own routes built for a phone first; checked by the Playwright phone run |
| NFR-11 | New screens use the component library's accessible primitives; `axe` runs in the screen tests |
| NFR-12 | Access matrix and requirement-coverage meta-tests fail when a permission or an approval criterion has no test |
| NFR-13 | Logical CSS properties and the other techniques used are supported by the current and previous versions of the four browsers; the screen tests run on Chromium, Firefox and WebKit |
| NFR-14 | One `TRUSTED_PROXIES` setting for Caddy and Django; forwarded headers from anyone else are replaced; the app's own sign-in and gate apply behind any firewall or IAP |

## 15. Conflicts found in the requirements

Each was resolved with the closest sound design. None was reinterpreted silently.

1. **FR-04.14 against FR-04.7 and FR-04.12.** "A person shall not be able to grant permissions they do not have", but org admins do not hold content permissions and are expected to assign roles and even give themselves access. *Design:* the Org admin role is the one exception to the grant limit. The safeguard is FR-04.12: every self-grant is recorded with a reason and the managers are told.

2. **FR-06.1 and FR-06.3 against FR-04.13 and FR-04.8.** The audit log must record approval decisions and refer to requests by number, but an item a person may not see must not be revealed anywhere except the overview counts, and the overview must never show the people involved. *Design:* for a private item the viewer cannot open, the log shows the time, action, department and number, as FR-06.3 says, and hides who acted and all details. The full entry is stored and appears for anyone who can open the item, including through emergency access.

3. **FR-20.10 against FR-04.13.** A card "shall say when some are left out", but saying so because hidden items matched the filter would reveal that they exist. *Design:* the notice is decided from the card's scope alone. If the card covers a department or project where the viewer does not hold the read-all permission, it says "Shows only items you can open". It never says how many, and it does not depend on data.

4. **FR-26.5 and the FR-22 edge against FR-04.13.** "Other work" hours and "Private task" dependencies reveal that hidden work exists, while FR-04.13 names the overview counts as the only exception. *Design:* both are built as written and treated as two more named exceptions. They show hours or a placeholder and nothing that identifies the item or its project.

5. **Milestone order.** FR-04 and FR-06 are in M1 but partly describe requests, which arrive in M3 (FR-04.6, 04.8, 04.9, 04.10, FR-06.1). FR-29 is in M2 but its "My work" page lists requests and approvals. FR-20 is in M4 but lists logged time and budgets from M6. FR-02.6 lists request dependencies in M1. *Design:* M1 builds the mechanisms and each later milestone adds its part, as section 13 states.

6. **FR-04.3 against the engine.** Custom roles are built "from a list of permissions", but Plane's own task features only distinguish three levels. *Design:* a custom project role chooses one of the three levels plus any of our finer permissions. Finer control inside Plane's task screens would need patches across about 150 view classes and is not designed.

7. **NFR-08 against A-03.** One server cannot survive its own loss. *Design:* the daily backup is copied to a target off the server. The owner must provide one before launch.

8. **Glossary against FR-29.2.** The glossary calls a personal task a work item, and every work item has a type. *Design:* a personal task is kept in its own table for secrecy and has no type, custom fields, comments or files. FR-29.1 asks for none of them. It becomes a full work item when moved into a project.

## 16. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| **A Plane path we did not see shows a request or lets an org admin in.** The isolation rests on reading about 385 routes and 30 background tasks correctly, and on re-reading after each merge | The owner's central privacy promise is broken | Four independent layers: no members, gate, guards, canary sweep. Unclassified routes are closed. The sweep runs on every change and merge |
| **Nobody being a workspace admin breaks a Plane screen or task that assumes one exists** | A needed function disappears, or a task fails | Guard G1 makes it fail loudly, not quietly. Ticket 10 exercises every Plane screen an ordinary member and a project manager use. Fallback: a workspace admin row for the system bot only, which cannot sign in |
| **The compiled-CSS conversion for right-to-left is unproven here** | Arabic layout slips, or FR-07 costs far more than planned | Ticket 18 begins with a two-day spike and a written result. Fallback: run a codemod from the existing `packages/codemods` after each merge |
| Arabic in PDFs looks wrong beyond single lines | FR-23 and FR-07.5 slip | M5 starts with a spike that renders and reviews real pages. The report-model boundary lets WeasyPrint replace the renderer without touching Django's side |
| Sorting and grouping by custom fields is slower than estimated at 100,000 items | NFR-01 missed | Load test at the end of M2. Fallback: a per-item JSON copy of values for sorting, written by the same service |
| Translating 3,939 Plane strings delays M1 | M1 acceptance in Arabic slips | Ticket 19 runs in parallel from the first week and has a human reviewer |
| A guard on a Plane table collides with a future Plane migration | A merge needs manual work | Guards are plain constraints and triggers with our prefix, dropped and re-applied by one script in the merge routine |
| The job runner becomes a bottleneck | Late notices | 15-second sweep with direct dispatch after commit; handlers are small; queue depth is on the jobs page |
| A design flaw in approver resolution sends a request to the wrong person | Wrong person reads and decides | Every edge in FR-12 and FR-16 has a named test; the requester is shown the approvers before submitting |
| The emergency account's password and code are lost | No way in when single sign-on fails | Recovery codes printed at enrolment; a management command on the server resets the factor |

## 17. Not verified

These statements come from reading code or from general knowledge and were not run on this machine. Docker, builds and installs were off limits while image builds and a test run were in progress.

- The PostCSS conversion of Tailwind 4's compiled output, and that it leaves left-to-right rendering unchanged.
- A full right-to-left page from `@react-pdf/renderer`. Only glyph shaping and run order were checked, with `fontkit` directly.
- That `DJANGO_SETTINGS_MODULE` from the environment overrides `pytest.ini` in Plane's test stack.
- That Caddy replaces forwarded headers from untrusted peers exactly as described.
- That extended routes nest under Plane's existing layouts as `apps/web/app/routes/helper.ts:15-76` suggests.
- That no Plane screen or task needs a workspace member with role 20 to exist.
- All performance figures. They are estimates until the load test runs.
- The citations in section 5.4 come from a read-only inventory of the API made for this design, and those for web, admin, live and package files from a second survey. Both were spot-checked, not re-read in full. The API citations in sections 5.2, 6, 8.1, 11 and 12 were opened and read directly.
