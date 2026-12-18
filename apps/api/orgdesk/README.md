# Our server code

Everything we add to Plane's API. `docs/design.md` section 4 explains the structure.

| Folder | Holds |
|---|---|
| `core/` | What every feature uses: addresses, errors, texts, the audit log, jobs, email, notices, privacy rules |
| `org/` | People, teams, departments, audiences and access, and the gate in front of Plane's own addresses |
| `items/` | Personal tasks, item types, fields and their values, and what a Meeting has besides its work item |
| `ai/` | The connection to the local AI server, and the assistant. Each kind of sentence it takes registers with `ai/assistant/ask.py`, and its how-to answers are the files in `ai/assistant/help/`. All content is read in `ai/assistant/sight.py`, as the person who asks. The model only writes words: `dates`, `names` and `states` turn them into values or say why not, and `summarize` counts for it |
| `req/` | Request types with their forms and versions, requests, and the queue of each department, where they are kept, with their statuses |
| `ins/` | Dashboards and their widgets, which carry no access, and the numbers of the whole organization for org admins |
| `proj/`, `auto/` | Empty until projects and automation are built |
| `locale/en/`, `locale/ar/` | Texts, one `<feature>.json` per feature, with the same keys in both languages |
| `tests/` | `contract/` calls addresses, `unit/` calls functions, `canary/` looks for leaks, `matrix/` for wrong access |

## Rules

- **Addresses** go into `<app>/routes/<feature>.py` with `od_path` and are found by themselves. Views extend `OdAPIView` and must name an `access_rule`.
- **People, teams, departments, audiences, roles and grants** are written only inside `with changes.change(actor) as ch:`.
- **The tree of places** (`org/tree.py`) is what one person finds: departments, folders, projects, lists and request types. Folders and places give no access. `tree.allowed` says who may do what with a place, and `org/placement.py` is the only writer. Whoever names a place in a call is asked about it in their own tree, so what is not there does not exist for them.
- **What names an audience or a team** is registered with `access.reach.register_provider` and `access.usage.register_source`. Otherwise people could give themselves access unnoticed, and a team in use could be deleted. An open invitation is not a use: a team that is gone by the first sign-in is left out.
- **Who may do what with a team** is said only by `teams.which` and `teams.may_have` (`org/teams.py`). A lead chooses the members and nothing else. Teams were called groups before: the key `org.groups.manage` and older log entries still say so.
- **Memberships in Plane** follow from grants. Only `org/projector.py` writes `workspace_members` and `project_members`, and once a minute it undoes what anything else wrote there.
- **Which account a sign-in opens** is decided only in `org/identity.py`: by the permanent ID of the provider, and by a verified address on an approved domain the first time.
- **The admin console** has one account and asks for its second factor (`org/totp.py`). For addresses under `api/instances/` the gate treats a session that began without it as no session.
- **A department's queue** (`req/queues.py`) is a project without members. Nothing of Plane's may show it, so whatever reads it asks who may open the request.
- **The participants of a Meeting** are often people from outside. Only `meetings.read_for` (`items/meetings.py`) shows them, and nothing about them goes into a log, a notice, a job or a table of Plane's.
- **Requests** are read with `Request.objects.visible_to(user_id)`, which holds the one rule for who may open them (`req/visibility.py`), and changed only by the commands of `req/service/`.
- **Approval steps** are part of the version of a type (`req/chain.py`). When a request is sent, `req/approvers.py` works out who decides at each of them, and `req/service/approval.py` asks one step after the other. Read steps and assignments with `.of(request)`, and what a person is asked with `Assignment.objects.asked(user_id)`, which leaves out steps that have not begun. Nobody may learn of those. Decisions are made only by `req/service/decide.py` and never change.
- **Notices about requests** are sent only by `req/notices.py`, which follows the events of `req/events.py`. They hold numbers and names, never a title, an answer or a comment, and a private note is told only to those whom `comments.may_see_private` lets read it.
- **Custom fields**: whoever reads values asks `items/field_access.py` which fields the person may know of and passes only those to `items/values.py`, the one file that touches the value table.
- **Say no with `OdError`** or one of its kinds. What a person may not know about is `NotFound()`, as if it did not exist.
- **Every change of access or settings** writes to the audit log: `audit.register_action`, then `audit.record` or `ch.audit`. IDs and setting names only, never a title or a text. The log page needs the texts `action.…`, `sentence.…` and `key.…` in `audit.json`, and a key that holds IDs a line in `HOLDS` in `core/audit/read.py`. An action and its texts stay for good, because its entries do.
- **Every text** a person reads comes from `i18n.t("feature.key")`.
- **Plane's files** change only with a marker and a row in `docs/PATCHES.md`.

## Tests

    deployments/orgdesk/test-api.sh ours orgdesk/tests/contract/test_notices.py
    deployments/orgdesk/test-api.sh ours --create-db     # everything, after a new migration

Only one run at a time uses this machine, so a second one waits. Another copy of the repository needs the files git ignores, `.env`, `apps/api/.env` and `packages/i18n/src/types/keys.generated.ts`, and a name of its own in `OD_TEST_PROJECT`.
