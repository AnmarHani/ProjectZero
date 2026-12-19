# ProjectZero

One internal platform that combines **Project Management** and **Internal Requests & Approvals** for a single organization — built by extending **[Plane Community Edition v1.5.2](https://github.com/makeplane/plane)** (AGPL-3.0).

Zero vendor telemetry. Zero promotions. Full English and Arabic (RTL) support. Local AI built in.

---

## Why ProjectZero Exists

Teams normally split work between a project tracker, a separate ticketing/request portal, spreadsheets, and ad-hoc dashboards. ProjectZero unifies both halves on top of Plane CE with shared people, teams, roles, custom fields, audit logs, local AI, and viewer-scoped reporting.

---

## What We Added & Modified on Top of Plane

All custom code lives in isolated `orgdesk` modules (`apps/api/orgdesk/`, `apps/web/orgdesk/`, `apps/web/app/(orgdesk)/`, `apps/live/src/orgdesk/`). Every change to an upstream Plane file carries an `ORGDESK-PATCH(<id>)` marker and is tracked in [`docs/PATCHES.md`](docs/PATCHES.md).

### 1. Organization Tree & Unified Access (`FR-03`, `FR-04`, `FR-36`)

- **Replaces "Workspaces"** with a single intuitive tree: **Organization → Departments → Folders → Projects / Lists / Request Types**.
- **Teams with leads & invite links**: Teams replace flat groups and sub-departments, with team leads, join requests, and expiring company-email invite links.
- **One Access Rule**: Built-in roles (`Requester`, `Reader`, `Editor`, `Resolver`, `Maintainer`, `Manager`, `Admin`, plus a single **`Owner`** who manages Admins and can transfer ownership atomically while `Admin` keeps the privacy wall) and custom roles flow downward through the tree. Redundant Public/Private project toggles are removed.
- **Defense in depth**: PostgreSQL database guards, canary leak-sweep tests across endpoints, and audited break-glass emergency access (org admins see counts, not private content, by default).

### 2. Internal Request Portal & Approval Engine (`FR-09`, `FR-11`–`FR-16`)

- **Request types & custom forms**: Department managers build forms without developers (versioned drafts and published forms).
- **Multi-step approval chains**: Sequential/all-must-approve steps, alternative approvers, stand-ins for absences, SLA time targets, and separate handover switches (never auto-approves).
- **Department queues & notifications**: Dedicated department request queues, private resolver notes, unified approvals inbox, and configurable email/in-app notices.

### 3. Custom Fields, Formulas & Advanced Filter Engine (`FR-08`, `FR-10`, `FR-19`)

- **15+ custom field types**: Text, long text, link, number, money (multi-currency decimals), rating, progress, date, datetime, dropdown, labels, checkbox, person, relation, and file — with per-role view/edit restrictions.
- **Formula fields**: Calculated fields backed by a safe expression language (errors stay empty, never coerce to zero).
- **Lists & sorting/grouping**: Custom fields appear as columns, chips, sort keys, and grouping axes directly inside Plane's existing list and board views.
- **Filter engine**: Nested `AND` / `OR` / `NOT` filter trees across built-in and custom fields with relative dates in the organization's time zone, `@me`, and `@my_department`. Hidden/restricted fields are dropped silently so there is no existence oracle.

### 4. Self-Service Dashboards & Exports (`FR-20`, `FR-28`)

- **Dashboards page**: `Mine`, `Shared with me`, and `Ready-made` tabs in the sidebar (replacing the old Analytics placement).
- **Drag-and-drop resizable grid**: 12-column pointer-driven grid with keyboard Move/Resize alternatives, RTL mirroring, and mobile single-column stacking.
- **7 widget types**: Number, Bar, Line, Pie, Table, Progress, and Text built on Plane's chart blocks, each with a keyboard-accessible "Show as a table" toggle.
- **Strictly viewer-scoped**: Every card computes live totals only from items the signed-in viewer can open (enforced by a private-token `Scoped` wrapper in `org.access`).
- **Sharing & exports**: Share dashboards with people, teams, departments, or everyone (view or edit); drill down into the underlying items; export CSV, Excel, and branded English/Arabic **PDF** reports rendered by `apps/live`.

### 5. Templates, Recurring Work, Time Tracking & Department Homes (`FR-24`, `FR-25`, `FR-39`)

- **Templates & schedules**: Reusable templates for work items, cycles, and projects with variables, working-calendar date math, batch runs from a table, 24-hour undo, sharing/versioning, and recurring schedules.
- **Time tracking**: Per-project feature toggle, live timer in the top bar (with 12-hour stale-timer prompt), manual entries, weekly `Your work → Time` view, and past-period locking.
- **Department homes**: Dedicated landing pages for each department with About info, quick links, pinned documents, and request entry points.

### 6. Local AI Integration (`FR-31`, `FR-32`, `FR-34`)

- **Self-hosted & private**: Connects to any OpenAI-compatible server (`llama.cpp`, Ollama, vLLM, LM Studio) with encrypted API keys and zero data leaving your network.
- **Writing & translation help**: Inline drafting/editing in descriptions and pages plus one-click bilingual **Translate** buttons per form.
- **Action-confirming Assistant**: A single bottom-corner panel that reads strictly as the signed-in user, answers how-to questions, finds work, turns stickies/notes into tasks, and always shows a signed, checkbox-confirmed plan before executing anything.

### 7. Meetings & Calendly Integration (`FR-33`)

- **Meetings as work items**: Manual meetings and automatic sync from Calendly bookings into linked projects.
- **Everywhere in Plane**: Meeting properties section, list/board chips, calendar start times, dedicated table column, and post-meeting completion prompts.

### 8. Branding, Arabic RTL & Personal Productivity (`FR-01`, `FR-06`, `FR-07`, `FR-29`, `FR-35`, `FR-37`)

- **White-label & clean**: Admin-controlled branding; upstream Plane promotions, outside links, and registration telemetry removed.
- **English & Arabic (RTL)**: Full UI localization with logical CSS classes (`ms-`, `pe-`, `start-`), bilingual names on shared definitions, and RTL-verified charts/layouts.
- **Audit log**: Every significant change recorded with actor, timestamp, target, reason, and before/after values (secrets and private content excluded).
- **Personal workspace**: Unified `Your work` start page (combining Home and Drafts), private personal tasks, floating pinned **Stickies** draggable across every page, and a `Blocked` status group alongside Plane's standard groups.

---

## Architecture & Upstream Hygiene

| Path                      | Responsibility                                                                                                                                                                  |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `apps/api/orgdesk/`       | Django apps (`core`, `org`, `req`, `items`, `ins`, `proj`, `ai`) — access rules, DB guards, requests, fields, filter engine, dashboards, templates, time tracking, AI, Calendly |
| `apps/web/orgdesk/`       | React UI modules mirroring Plane's design system (`@makeplane/propel`, `@plane/blocks`)                                                                                         |
| `apps/web/app/(orgdesk)/` | Route definitions and thin page wrappers                                                                                                                                        |
| `apps/live/src/orgdesk/`  | Live-access re-validation extension and branded EN/AR PDF renderer                                                                                                              |
| `docs/PATCHES.md`         | Central register of every `ORGDESK-PATCH(<id>)` touching upstream Plane files                                                                                                   |
| `scripts/orgdesk/`        | Automated checks for patch registration, logical CSS classes, promotions, and i18n parity                                                                                       |

---

## Planned / In Progress

- **Nested & Due-date Grouping (`FR-10.6`, `FR-10.7`, SRS v2.4)**: Two-level nested grouping in List views and due-date grouping by Day, Week (respecting `OrgSettings.week_starts`), Month, or Year with `"No due date"` last.
- **Single `Owner` & Ownership Transfer (`FR-04.23`, SRS v2.5)**: Exactly one active `Owner` manages `Admin`s and transfers ownership atomically (outgoing Owner becomes `Admin`); `Admin` keeps the default privacy wall over private requests and project tasks.
- **Two-View Multi-Provider AI Settings (`FR-31`, SRS v2.5)**: View 1 saves multiple named connections (**OpenAI-compatible / llama.cpp / Ollama / vLLM / LM Studio**, **OpenAI**, **Anthropic**, **Google Gemini**) with encrypted keys and connection testing; View 2 assigns connections (or a single model to all) across 4 AI types — **Chat & Assistant** (with an **`Allow agentic actions`** toggle), **Text & Translations**, **Automation Playbooks** (with per-block override), and **Dashboards Builder**.
- **AI Dashboard & Widget Builder (`FR-20.20`, SRS v2.5)**: Describe a dashboard or widget in English or Arabic and get a live editable preview built strictly from caller-visible schema metadata (never private item or request content).
- **Automation Playbooks (`FR-17`, SRS v2.3)**: Triggered by internal events, schedules (cron), or signed incoming webhooks; built in a vertical step-list builder with `{{variable}}` passing and five block types — **Prebuilt actions**, **External HTTP/API calls** (encrypted saved credentials + response mapping), **AI actions** (plain text, structured JSON schema output, and classification/probability routing), **Flow control** (`If/Else`, `Switch`, `For-Each`), and **Sandboxed JS Script** blocks — governed by admin **Unrestricted** or **Controlled** (allowlist/blocklist + approval) policies.
- **Project Planning & Financials**: Gantt planning (`FR-22`), Clients (`FR-21`), Workload view (`FR-26`), Budgets & project health (`FR-27`), and branded client PDF reports (`FR-23`).
- **Additional SSO**: OpenID Connect and SAML (`FR-05`, M7).

---

## Documentation

- [`docs/SRS.md`](docs/SRS.md) — Software requirements specification (v2.5)
- [`docs/specs/`](docs/specs/) — Feature specs (`FR-01` through `FR-39`)
- [`docs/PATCHES.md`](docs/PATCHES.md) — Upstream Plane patch register
- [`docs/design.md`](docs/design.md) & [`docs/design-ui.md`](docs/design-ui.md) — System and UI design
- [`GLOSSARY.md`](GLOSSARY.md) — Shared terminology

---

## Running Locally

ProjectZero runs entirely via Docker Compose (local proxy on `http://127.0.0.1:8080`, admin console at `/god-mode`):

```bash
docker compose up -d
```

See `deployments/orgdesk/` and `AGENTS.md` for local environment setup, backend test commands (`docker-compose-test.yml`), and development checks.

---

## License & Attribution

ProjectZero extends **[Plane Community Edition v1.5.2](https://github.com/makeplane/plane)** and is licensed under the **GNU Affero General Public License v3.0 (AGPL-3.0)** (see [`LICENSE`](LICENSE)). Upstream Plane components remain the property of Plane Software, Inc. and contributors; custom commercial Plane features are never copied — everything added here is independently designed and built inside `orgdesk`.
