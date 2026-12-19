---
name: fr-17-automation
description: "Automation playbooks with internal, scheduled, and webhook triggers, variables, five block types, and admin governance"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-13, FR-31]
---

# FR-17: Automation playbooks

**Story:** As an org, department, folder, or project manager, I want visual automation playbooks that react to events, run on a schedule, call internal actions, external APIs, AI models, branching logic, and small sandboxed JS steps, so that routine and cross-system workflows happen reliably without bypassing permissions.

## Acceptance criteria

### Core rules & scope

- **FR-17.1** The system shall let authorized managers build playbooks with a trigger, optional conditions, and an ordered step list of one or more actions.
- **FR-17.2** Triggers shall include internal events (created, updated, status changed, field changed, approved, target near or missed, date reached).
- **FR-17.3** Actions shall include assign, set a field, change a working status, comment, notify, add a person to follow, and create a linked task.
- **FR-17.4** Rules shall act only within the place that owns them (and declared target places for organization playbooks), bounded by the owner's current permissions. A linked task may be created in a project where the rule's author may add tasks. It shall carry the request's number and no text from the request, unless the author wrote that text into the rule.
- **FR-17.5** Playbooks shall not approve, reject, or skip an approval step.
- **FR-17.6** The system shall show each playbook's recent runs, per-step inputs/outputs (with secrets redacted), and failures.

### Places, permissions & execution identity (v2.3)

- **FR-17.7** Playbooks shall live at a place in the tree — **Organization** (`org.automation.manage`), **Department** or **Folder** (`dept.automation.manage`), or **Project / List** (`project.automation.manage`) — managed from that place's Settings/menu and aggregated in **Settings → Automations** for every place the caller may manage.
- **FR-17.8** Every playbook run shall execute as system actor `Automation "<name>"` recording `owner: <person>` in the audit log, bounded by `(place scope) ∩ (owner's current permissions)`. Organization playbooks shall explicitly list their target places, require enablement/approval by an org admin or target-place manager, and shall never read private personal tasks or floating stickies.

### Triggers, builder & variable passing (v2.3)

- **FR-17.9** Triggers shall also support **Scheduled** runs (interval or cron expression evaluated in the organization's time zone) and optional signed **Incoming Webhooks** (HMAC-verified secret rotated by the place manager).
- **FR-17.10** The editor shall use a **vertical step-list builder** (with indented branches/loops, working cleanly on mobile and Arabic RTL) that supports typed `{{trigger.*}}` and `{{step_N.*}}` variable references passed from any earlier step into later steps.

### Five action block types (v2.3)

- **FR-17.11 (Prebuilt actions)** The system shall offer prebuilt blocks for common operations: create, read, update, move, and assign work items; set custom fields; apply templates; add comments; send notifications; and create requests.
- **FR-17.12 (External HTTP / API actions)** Playbooks shall support `GET`, `POST`, `PUT`, `PATCH`, and `DELETE` requests using encrypted saved **Credentials** (`None`, `Bearer`, `API Key` in header or query, `Basic`, and `OAuth2 Client Credentials`), mapping JSON response fields into variables for downstream steps.
- **FR-17.13 (AI actions)** Playbooks shall include an AI action block that uses the default **Automation Actions** connection or any saved AI connection from `FR-31`, supporting three modes:
  1. **Plain text** generation.
  2. **Structured JSON** using user-defined schema fields, validated server-side with at most one automatic retry on malformed output.
  3. **Classification / probability routing** returning `label`, `confidence`, and `scores` so downstream `If`/`Switch` blocks can branch on the result.
- **FR-17.14 (Flow control)** Playbooks shall support `If / Else`, `Switch / Router`, and `For-Each` loop blocks over arrays (capped at 100 iterations per loop).
- **FR-17.15 (Sandboxed JS Script block)** A single playbook step (not a full-playbook program) may run a small JavaScript snippet inside an isolated sandbox with strict limits (`2s` CPU, `64 MB` memory, no filesystem access, no raw database access). The script receives `input` variables from prior steps, returns JSON output variables, and may optionally call an allowlisted OrgDesk SDK executing strictly through server services under the playbook's permission ceiling (`(place scope) ∩ (owner's current permissions)`).

### Governance: Open vs Controlled mode (v2.3)

- **FR-17.16** Org admins shall choose the outbound HTTP policy between:
  - **Unrestricted mode**: any URL is allowed by the app (relying on infrastructure/firewall rules for egress control).
  - **Controlled mode**: admins configure an **Allowlist** or **Blocklist** of hosts/URLs plus a **Requires approval** list (for example, `localhost` or private IP ranges).
- **FR-17.17** Org admins shall set the Script block policy to **Off**, **Require admin approval**, or **Allowed without approval**.
- **FR-17.18** WHEN a playbook is saved with an HTTP URL or JS Script block that requires approval, THEN the system shall place the playbook in `waiting_approval`, notify org admins, and refuse to run it until approved. Editing that URL or script resets approval back to `waiting_approval`.

### Reliability & limits (v2.3)

- **FR-17.19** IF a playbook triggers other playbooks, THEN chaining shall stop after 10 steps and record the stop in the run history.
- **FR-17.20** IF a playbook fails 10 times in a row, THEN the system shall pause it automatically and notify its owner. Each run shall enforce configurable step-count and wall-clock timeouts.

## Edge cases

- Playbooks that trigger each other stop after 10 steps and are reported.
- A playbook that fails 10 times in a row is turned off and its author is told.
- The author leaves or loses required permissions: the playbook pauses until a manager takes it over.
- A Credential is updated or deleted: playbooks using it keep referencing the Credential ID and fail cleanly with a plain message if deleted (no secret is ever echoed in run logs or UI).
- An AI action returns invalid JSON or a model is unreachable: after one retry, the step fails cleanly so downstream conditional branches or failure handling can react without corrupting data.
- An external HTTP URL redirects to a disallowed host while in **Controlled mode**: the redirect is checked against the active policy and refused if blocked or unapproved.

## Decisions made for you (v2.3)

| ID  | Decision                                                                                                | Why                                                                                                       |
| --- | ------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| D-1 | Step-list vertical pipeline builder instead of a freeform n8n pan/zoom canvas                           | Faster to build, integrates cleanly into Plane Settings, works on mobile and Arabic RTL                   |
| D-2 | Place-scoped permissions + `owner` intersection (`Automation "<name>"`)                                 | Matches ProjectZero's tree model (`FR-04`); never escalates privileges or silently bypasses access checks |
| D-3 | Org-level playbooks require explicit target places & admin/target-manager approval                      | Prevents accidental org-wide blast radius while still enabling cross-department automation                |
| D-4 | Script blocks are isolated per-step JS snippets (`2s` / `64 MB`), never raw backend/DB code             | Gives programmatic power without breaking `NFR-03` or `NFR-05`                                            |
| D-5 | Both **Unrestricted** and **Controlled** HTTP modes supported                                           | Lets self-hosters rely on firewall rules OR enforce app-level allowlist/blocklist + `localhost` approval  |
| D-6 | `For-Each` loops capped at 100 iterations; chain depth capped at 10; 10 consecutive failures auto-pause | Prevents runaway background jobs and queue exhaustion                                                     |
| D-7 | AI structured JSON retries once on malformed output, then fails cleanly                                 | Keeps local smaller models reliable without silent data corruption                                        |
