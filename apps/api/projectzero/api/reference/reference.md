# The ProjectZero API

Everything that a person can do in ProjectZero with their projects, docs, requests, forms, dashboards and time can also be done by a program. This text has all it takes to write one.

## Where it is

All addresses begin with `https://<your ProjectZero>/api/v1`. Bodies and answers are JSON in UTF-8, unless an address says something else. An address works with and without a slash at its end. Every address that takes `GET` also takes `HEAD`.

## Sign in

A person makes an access token in the app, in their own settings, and chooses what it may do. An administrator can also make service accounts, which have tokens of their own. Send the token with every call:

```
curl https://projects.example.com/api/v1/me \
  -H "Authorization: Bearer pz_..."
```

`GET /me` says whom the token works for, and what it may do. Keep the token where nobody else can read it: never in code, in an address, or in a web page or an app that others can read.

A program never has more rights than its account. If the person cannot open a project, neither can the token. A token can also never give its own account more rights or another role: that is refused with `own_access`.

- **Areas.** A token has areas, each to read (`read`) or to read and change (`write`). Every address below says which it needs. When it needs several, the token must have all of them.
- **Places.** A token can be limited to chosen projects and departments. It then works only at the addresses marked "also for limited tokens", and what is elsewhere looks as if it did not exist. Other addresses answer `403` with the code `closed_to_limited`.

## Lists

Every list has the same form:

```
{"results": [...], "next_cursor": "50:1:0", "total_count": 137}
```

- `limit` says how many rows one answer has: 1 to 100, and 50 if it is left out.
- `next_cursor` is `null` on the last page. Otherwise send it back as `cursor` with the same other parameters to get the next page. It has no meaning besides that, so do not build one.
- Some cursors count pages. The size of the first page then holds until the end, whatever `limit` says later.
- `total_count` is `null` where counting would take too long.
- Rows can shift from one page to another while people work, so a row can come twice or be missing.
- The answer to a call that changes something has all its rows at once.

Some addresses take a list of at most 200 IDs in the body and answer for all of them at once. They have no pages.

## When a call is refused

Every refusal has a status of 400 or above and the same form:

```
{"code": "invalid_answers", "message": "Some answers need a correction.", "details": {"fields": {"8f1c...": "required"}}}
```

Decide by `code`. `message` is a sentence for people, in the language of the account, and its words can change. `details` has more when there is more to say. `details.fields` names the fields of the body or the parameters that are wrong.

| Status | What it means | What to do |
|---|---|---|
| 400, 422 | Something in the call is wrong. | Correct it. The same call will fail again. |
| 401 | The token does not work: mistyped, over, revoked or paused. | Ask for a new token. |
| 403 | The account or the token may not do this. `area_not_given` names the areas that are missing. | Ask a person to allow it. |
| 404 | It is not there, or this account cannot open it. Both look the same on purpose. | Check the ID and the rights. |
| 405 | The address does not take this method. The header `Allow` has those it takes. | Use one of them. |
| 409 | It does not fit with what is there now, for example because somebody changed it meanwhile. | Read it again and decide anew. |
| 413 | What was sent is too large. | Send less. |
| 429 | Too many calls. | Wait as many seconds as the header `Retry-After` says. |
| 500 and above | The server could not finish. | Try again later, each time after a longer pause. |

## Limits

- 300 calls a minute for each token, unless the administrator of the server set another number.
- A link to a file works for 5 minutes. Fetch the file at once, and never store the link.
- After a call that changes something got no answer, read first whether it happened, and only then repeat it. Some addresses take a header `Idempotency-Key`: with the same key they never do the same thing twice.

## Words

- **Work item**: a task, a bug or whatever else a project tracks. Some fields and answers call it `issue`, and `issue_id` is the ID of a work item.
- **Doc**: a page of text in a project. Some fields call it `page`.
- **Project** and **list**: a list is a small project. Both have the same addresses, below `/projects`.
- **State** and **status**: how far a work item is, such as "In progress". Each state belongs to a `group`: `backlog`, `unstarted`, `started`, `completed` or `cancelled`, and sometimes `blocked`, which can be read but not sent. Decide by the group, because each project chooses its own names.
- **Request**: what somebody asks a department for. It has a type with questions, approval steps and a number such as `IT-142`.
- **Place**: a project or a department.
- **Card**: a widget of a dashboard.
- **Workspace** in a field is the organization. There is only one, so it can be ignored.

## Values

- IDs are UUIDs as text.
- A date is `2026-05-31`. A moment is `2026-05-31T09:30:00Z`; when sending one, give the offset or `Z`.
- A time zone is a name such as `Asia/Riyadh`. `GET /timezones` lists them.
- `priority` is `urgent`, `high`, `medium`, `low` or `none`.
- Names in two languages stand in fields such as `name_en` and `name_ar`, or as `{"en": ..., "ar": ...}`.
- `description_html` and `comment_html` hold HTML. Usual tags such as `<p>`, `<ul>`, `<h2>`, `<a>` and `<table>` stay, scripts are taken out.
- An answer may have more fields than this text says. Only the ones that it names are promised, so ignore the others. New fields and addresses may come at any time, and what is promised is not taken away within `v1`.
- With `PATCH`, what is left out stays as it is. With `PUT`, send the whole thing, unless the address says something else. A list, a name in two languages and any other value with parts is always replaced as a whole.
- Days of the week are numbers from 0. The text of an address says whether 0 is Monday or Sunday there.

## How the usual things are done

### Work items

1. `GET /projects` for the ID of the project, `GET /projects/{project_id}/states` for its states, `GET /projects/{project_id}/members` for the people: `member` is the ID that other addresses take, and `pz.name` the name. `GET /members` has everybody in the organization with more about them, and needs the area `people`.
2. Make one with `POST /projects/{project_id}/work-items`:

```
{"name": "Order laptops", "description_html": "<p>Three for the new team.</p>", "state_id": "...", "priority": "high", "assignee_ids": ["..."], "label_ids": [], "target_date": "2026-05-31"}
```

3. Change it with `PATCH /projects/{project_id}/work-items/{work_item_id}` and only the fields that change. `assignee_ids` and `label_ids` replace the whole list.
4. Say something about it with `POST /projects/{project_id}/work-items/{work_item_id}/comments` and `{"comment_html": "<p>Ordered.</p>"}`.

Whoever knows only a number such as `WEB-12` reads the work item with `GET /work-items/WEB-12`.

### Finding work items

`GET /projects/{project_id}/work-items` and `GET /work-items` take `filters`, a piece of JSON in the address, percent-encoded:

```
filters={"and": [{"state_group__in": "unstarted,started"}, {"assignee_id": "..."}, {"target_date__range": "2026-05-01,2026-05-31"}]}
```

- Join conditions with `and` and `or`, each with a list, and turn one around with `not`. They can stand inside each other.
- One value each: `state_id`, `state_group`, `priority`, `assignee_id`, `label_id`, `created_by_id`, `subscriber_id`, `mention_id`, `cycle_id`, `module_id`, `project_id`, `start_date`, `target_date`, `created_at`, `updated_at`, `is_archived`.
- `state_group` is `backlog`, `unstarted`, `started`, `blocked`, `completed` or `cancelled`. `started` leaves out what is blocked.
- One of several, with commas between them: the same names with `__in`, except for the dates.
- From one day to another, both included: the four dates with `__range`.
- A day that moves along: `start_date`, `target_date`, `created_at`, `updated_at` or `completed_at` with `__relative` and one of `today`, `yesterday`, `tomorrow`, `before_today`, `after_today`, `this:w`, `this:m`, `this:q`, `this:y`, `past:7:d` or `next:2:w` (days `d`, weeks `w`, months `m`).
- `@me` stands for the account of the token in the filters for people, `@my_department` for everybody in its departments.
- `team__in` for the teams that have the work, `client__in` for the clients of the project, `effort__gte`, `effort__lte` and `effort__range` in hours.
- Without a value: `assignee_id__isnull`, `team__isnull`, `client__isnull` or `effort__isnull` with `true`.
- Custom fields: `customproperty_<ID of the field>__<how>`. Texts take `exact` and `icontains`, numbers `exact`, `gt`, `gte`, `lt`, `lte` and `range`, dates `exact`, `gte`, `lte`, `range` and `relative`, lists of options and people `in`, checkboxes `exact`, and all but checkboxes `isnull`. A field that the account cannot see is left out of the filter without an error.

`order_by` sorts, for example `order_by=-updated_at` for the ones that changed last.

To keep a copy elsewhere up to date, ask `GET /projects/{project_id}/work-items` of each project for `updated_at__gt=<some minutes before the last run began>`, and take out what `GET /projects/{project_id}/deleted-work-items` lists. The runs overlap on purpose, because rows can shift between pages: what was missing in one run comes in the next. Replace what you have by its `id`, so that a row that comes twice does no harm. Changes of custom fields, of the effort and of the team do not count as a change here, so read those again for every work item that matters.

### Custom fields

1. `GET /fields?place={"project": "..."}` lists the fields with their types and options. As in every address, the JSON is percent-encoded: `place=%7B%22project%22%3A%22...%22%7D`.
2. `POST /work-items/values/read` with `{"ids": ["..."]}` reads the values of up to 200 work items.
3. `PUT /work-items/{work_item_id}/values` with `{"<ID of the field>": value}` changes values. Here a field that is left out keeps its value, and `null` empties one.

The type of a field says what its value looks like:

| Type | Value |
|---|---|
| `text`, `long_text` | text, up to 255 or 10,000 letters |
| `number` | a number; it comes back as text, such as `"12.5"`, so that no digit is lost |
| `money` | the amount as text, such as `"1250.50"`, in the currency of the field |
| `rating`, `progress` | a whole number, 1 to 5 or 0 to 100 |
| `checkbox` | `true` or `false` |
| `date` | `"2026-05-31"` |
| `datetime` | `"2026-05-31T09:30:00Z"` |
| `dropdown` | the ID of one option |
| `labels` | a list of the IDs of options |
| `person`, `department`, `relation` | the ID of a person, a department or a work item |
| `people` | a list of the IDs of people |
| `email`, `phone`, `link` | text |
| `file`, `files` | the ID of a file, or a list of them. The file must be an attachment of the same work item. |
| `formula` | worked out from other fields, cannot be sent |

### Requests

1. `GET /portal/types` lists what can be asked for, and `GET /portal/types/{type_id}` has the questions.
2. `POST /requests` with `{"type": "...", "title": "Laptop", "answers": {"<field_id of the question>": value}}` makes a draft. Answers look like the values of custom fields.
3. `POST /requests/{request_id}/submit` sends it. Send a header `Idempotency-Key` with a text of your own, so that a repeated call does not send it twice.
4. `GET /requests/{ref}` shows how far it is. `ref` is its ID or its number.

What waits for a decision of the account is in `GET /me/approvals`. `POST /approvals/{assignment_id}/decide` decides it.

### Docs

`POST /projects/{project_id}/docs` with `{"name": "Handbook", "description_html": "<h2>Welcome</h2>"}` makes a doc. `PATCH /projects/{project_id}/docs/{doc_id}/content` with `description_html` replaces its whole text. While somebody has the doc open, this answers `409` with the code `doc_is_open`, so that nobody loses what they write. Try again a few minutes later.

### Files

A file goes to the storage directly, in three steps:

1. Say what comes: `POST /projects/{project_id}/work-items/{work_item_id}/attachments` with `{"name": "plan.pdf", "type": "application/pdf", "size": 48213}`. The answer has `upload_data` with a `url` and `fields`, and `asset_id`.
2. Send a form (`multipart/form-data`) with `POST` to that `url`: first all `fields` as they are, last the file as `file`. This call goes without the token.
3. Say that it has arrived: `PATCH /projects/{project_id}/work-items/{work_item_id}/attachments/{asset_id}`.

To fetch it, follow the redirect of `GET /projects/{project_id}/work-items/{work_item_id}/attachments/{attachment_id}`, and leave the token out of the second call. Files of requests work the same way, below `/requests/{request_id}/files`: the first answer has the address in `upload`, and the last step is a `POST`.

### Time

`POST /work-items/{work_item_id}/time` adds time to a work item, `GET /time/week?start=2026-05-25` reads a week.

### Types of requests

`GET /request-types/{type_id}` has the whole type in `draft`, so read one that exists before you write one. A new one is made in three steps: `POST /departments/{department_id}/request-types` with its name, `PATCH /request-types/{type_id}` with `draft`, `POST /request-types/{type_id}/publish`.

```
{"draft": {
  "form": {"sections": [{"key": "s1", "title": {"en": "The laptop", "ar": ""}, "questions": [
    {"key": "q1", "field_id": null, "type": "text", "label": {"en": "Model", "ar": ""}, "help": {"en": "", "ar": ""}, "required": true, "options": []},
    {"key": "q2", "field_id": null, "type": "dropdown", "label": {"en": "Screen", "ar": ""}, "help": {"en": "", "ar": ""}, "required": false,
     "options": [{"key": "o1", "id": null, "label": {"en": "13 inch", "ar": ""}}, {"key": "o2", "id": null, "label": {"en": "15 inch", "ar": ""}}]}]}]},
  "chain": {"steps": [{"key": "a1", "name": {"en": "Manager", "ar": ""}, "rule": "any", "approvers": [{"kind": "role", "role": "requester_manager"}]}]}
}}
```

Make each `key` yourself and keep it. The answer has the `field_id` and `id` that the questions and options got: send them back when you change the draft again, because a question without one is a new question. Types of questions are those of the custom fields. With the `rule` `any` one approver is enough, with `all` everybody has to agree. `only_when` on a section, a question, a step or the whole `chain` shows it under a condition, written like a filter with the `key` of an earlier question: `{"q2__in": "o1"}`, or `{"and": [{"price__gt": "1500"}, {"@department__in": "<ID>"}]}` with the department of the requester. `targets` says how fast, in working minutes: `{"high": {"response": 60, "resolution": 480}}`. Who may send to a type is a matter of roles: `POST /grants` with the place `{"type": "<ID>"}`.

### Forms

`POST /forms` makes a draft, empty or from an `example` of `GET /forms/examples`. `PATCH /forms/{form_id}` with `draft` and the `revision` that you read replaces its questions, and with `settings` it says who may answer and until when. `POST /forms/{form_id}/publish` opens it. If something is missing, the answer is `not_ready` with `details.problems`. The link for people is in `address`.

```
{"revision": 1, "draft": {"title": "Team lunch", "description": "", "language": "en", "items": [
  {"id": "coming", "type": "yes_no", "title": "Are you coming?", "required": true},
  {"id": "dish", "type": "choice", "title": "Which dish?", "options": [{"id": "fish", "label": "Fish"}, {"id": "rice", "label": "Rice"}],
   "show_if": {"match": "all", "conditions": [{"question": "coming", "op": "is", "value": true}]}}]}}
```

You choose the `id` of a question and of an option: 4 to 24 small letters and digits, a letter first. Keep them when the texts change, because the answers hang on them. `show_if` shows a question only under conditions about earlier ones, and `end_if` ends the form there. `op` is `answered`, `empty`, `is`, `is_not`, `contains`, `at_least` or `at_most`. Every question takes `id`, `type`, `title`, `help`, `required`, `show_if` and `end_if`, and besides:

| Type | Its own settings |
|---|---|
| `short_text` | `shortest`, `longest`, `pattern`, `right` |
| `long_text` | `shortest`, `longest` |
| `choice` | `options`, `other`, `right` |
| `dropdown` | `options`, `other`, `right` |
| `choices` | `options`, `other`, `low`, `high`, `right` |
| `yes_no` | `right` |
| `number` | `low`, `high`, `whole`, `right` |
| `date` | `low`, `high` |
| `time` | - |
| `scale` | `low`, `high`, `low_label`, `high_label` |
| `stars` | `high` |
| `ranking` | `options` |
| `table` | `rows`, `columns`, `several` |
| `email` | - |
| `phone` | - |
| `link` | - |
| `file` | `most`, `kinds` |
| `person` | - |
| `section` | `picture` |

`low` and `high` are the bounds, `right` is the right answer in a quiz and `points` what it counts. `rows` and `columns` look like `options`. A `section` begins a new part and asks nothing.

### Dashboards

`POST /dashboards` makes one, and `POST /dashboards/{dashboard_id}/cards` adds a card with a `kind` and a `spec`. Try a card first with `POST /dashboards/preview`, which keeps nothing and needs no `title` or `layout`. The `layout` counts in 12 columns.

```
{"kind": "bar", "title": "Open work by person", "layout": {"x": 0, "y": 0, "w": 6, "h": 4}, "spec": {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "assignees__id"}, "filters": {"state_group__in": "unstarted,started"}}}
```

- `number`, `progress`, `goal`: figures without `group_by`. `progress` needs two `measures` or a `target`, `goal` one measure and a `target`.
- `bar`, `line`, `pie`, `table`: figures with `group_by`. If its `key` is a date, add `bucket`: `day`, `week`, `month`, `quarter` or `year`.
- `task_list`: `source`, `filters`, `limit` (5 to 50), `columns` (`ref`, `name`, `place`, `status`, `assignees`, `due`) and `sort` (`due`, `newest`, `oldest`).
- `calendar`: `source`, `filters` and `date_key`, one of the dates of the source.
- `timeline`: `source` `work_items`, `show` (`projects` or `tasks`), `weeks` (4 to 52). `workload`: one measure and `weeks` (1 to 12).
- `text`: only `text`. `group`: `members`, the IDs of other cards.

`fn` is `count`, `sum`, `avg`, `median`, `min` or `max`, and all but `count` need a `key`. `filters` are those of “Finding work items”. For work items and requests, a custom field can be the key everywhere: `customproperty_<ID of the field>`.

| `source` | Keys of `group_by` | Dates | Keys to measure |
|---|---|---|---|
| `work_items` | `assignees__id`, `client`, `created_by`, `cycle_id`, `issue_module__module_id`, `labels__id`, `priority`, `project_id`, `state__group`, `state_id`, `type_id` | `completed_at`, `created_at`, `start_date`, `target_date` | `age_days`, `completed_items`, `estimate_points`, `estimated_hours`, `logged_hours`, `overdue_items`, `time_entries`, `time_to_complete_hours` |
| `requests` | `approval_outcome`, `assignees__id`, `department`, `priority`, `requester`, `status`, `team`, `type` | `closed_at`, `opened_at`, `resolved_at`, `submitted_at` | `approval_hours`, `approval_wait_hours`, `approved_hours`, `step_late`, `time_to_open_hours`, `time_to_resolve_hours` |
| `approval_steps` | `approval_state`, `approval_step_name`, `approval_target_state`, `approver`, `approver_department`, `department` | `approval_decided_at`, `approval_due_at`, `waiting_since` | `approval_elapsed_hours`, `late_steps` |
| `cycle_history` | `cycle_id`, `project_id` | `snapshot_day` | `completed_days` |
| `status_history` | `project_id`, `state_id` | `entered_at` | `status_hours` |
| `time_entries` | `client`, `project_id`, `user_id` | `entry_date` | `logged_hours` |
| `meetings` | `meeting_origin` | `starts_at` | `meeting_hours` |
| `pending_approvals` | `department` | `waiting_since` | `waiting_hours` |
| `project_budgets` | `client`, `project_id` | `budget_updated_at` | `budget_amount`, `expense_amount`, `spent_amount`, `unpriced_entries` |
| `availability` | `calendar_id` | - | `booked_hours`, `free_hours`, `open_assignments` |
| `service_targets` | `department`, `target_kind`, `target_state` | `target_completed`, `target_due`, `target_start` | `hours_over_target`, `met_targets`, `target_minutes` |
| `request_ratings` | `department`, `rating` | `resolved_at` | `rated_requests`, `rating_score` |
| `form_answers` | `form` | `answered_on` | `answer_score`, `fill_minutes` |

### Automations

An automation is a `graph` of steps (`nodes`) and lines between them (`edges`). `GET /automation/catalogue` lists every kind of step with its settings (`fields`), its ways out (`ports`) and an example of what it hands on (`sample`), and `GET /automation/examples` has whole graphs to copy from.

1. `POST /automation/flows` with a `place`, a `name` and a `graph` makes a draft.
2. `PATCH /automation/flows/{flow_id}` with the `updated_at` that you read changes it. The answer says in `problems` what is still missing, and at which step.
3. `POST /automation/flows/{flow_id}/test` tries it, `POST /automation/flows/{flow_id}/publish` switches it on.

```
{"place": {"project": "..."}, "name": "Tell when done", "graph": {
  "nodes": [{"id": "n1", "kind": "task_status_changed", "x": 0, "y": 0, "params": {"from": [], "to": ["group:completed"]}},
            {"id": "n2", "kind": "notify", "x": 260, "y": 0, "params": {"to": ["creator"], "title": "Done", "text": "{{ trigger.task.title }}"}}],
  "edges": [{"from": "n1", "port": "next", "to": "n2"}]}}
```

An `id` is `n` and a number. Texts in `params` can hold values of earlier steps: `{{ trigger.task.title }}`, `{{ steps.n2.count }}`, `{{ loop.item.title }}`, `{{ today }}`. The first step is a trigger.

A setting for people (`"type": "people"` in the catalogue) is a list. In it stand `"creator"` and `"assignees"` of the work item or request, `"starter"` for whoever started the automation by hand, and `{"person": "<ID>"}` for one person. Where the catalogue says `"emails": true`, as for `to` and `reply_to` of the step `send_email`, an address such as `"client@example.com"` can stand there too, unless an administrator allows only addresses of people with an account. The example of `POST /automation/flows` has a whole automation that writes an email.

These triggers exist. `GET /automation/catalogue` says which of them the place has, and what each setting takes:

| Trigger | Its settings in `params` |
|---|---|
| `form_answered` | `form` |
| `manual` | `inputs` |
| `request_approved` | `where`, `type` |
| `request_date` | `where`, `type`, `key`, `days`, `hour` |
| `request_field_changed` | `where`, `type`, `key` |
| `request_rejected` | `where`, `type` |
| `request_reopened` | `where`, `type` |
| `request_resolved` | `where`, `type` |
| `request_status_changed` | `where`, `type`, `to` |
| `request_submitted` | `where`, `type` |
| `schedule` | `repeat` |
| `task_commented` | `where`, `by_people_only` |
| `task_created` | `where` |
| `task_date` | `where`, `key`, `days`, `hour` |
| `task_field_changed` | `where`, `key` |
| `task_status_changed` | `where`, `from`, `to` |
| `webhook` | `answer` |

Short ones without a graph, with one trigger and 1 to 10 actions in a row, are made with `POST /automation/rules`:

```
{"place": {"project": "..."}, "name": "Urgent work", "trigger": {"kind": "created"}, "conditions": {"priority": "urgent"}, "actions": [{"kind": "notify", "to": ["assignees"], "text": "Urgent"}], "state": "on"}
```

`GET /automation/options?project=<ID>` says which triggers and actions the place has, and the IDs of its states, people and fields. `conditions` is written like a filter for work items. What each kind needs besides `kind`:

| Trigger | Its settings |
|---|---|
| `created` | - |
| `status_changed` | `from` and `to`, lists of the IDs of states, both optional |
| `field_changed` | `key`: `priority`, `start_date`, `target_date`, `assignees`, `labels` or `customproperty_<ID of the field>` |
| `date_reached` | `key`: `start_date`, `target_date` or a custom field of the type `date`; `days` from -30 (before) to 30 (after); `hour` from 0 to 23 |
| `request_submitted`, `request_approved`, `request_rejected`, `request_resolved`, `request_reopened`, `request_status_changed` | only for departments; `type` for one type of request, and with the last one `to` |

| Action | Its settings |
|---|---|
| `assign` | `mode`: `add` or `replace`; `user_ids`, exactly one for departments |
| `follow` | `user_ids`, only for projects |
| `set_status` | `state_id` |
| `set_field` | `key` and `value`; a date can be `{"relative": "today"}` or `{"relative": "in:7:d"}` |
| `comment` | `text` |
| `notify` | `text`; `to`: a list of `assignees`, `creator` and `{"person": "<ID>"}` |
| `create_task` | `project_id`, `title`, `description` |

### Templates

A template holds work items, a cycle or a whole project, with variables that are filled in when somebody uses it. `GET /templates?origin=examples` lists examples, and `GET /templates/{template_id}` has the content of one in `payload`, which shows the form that `draft` takes. `POST /templates/from` makes one from work that exists, which is easier than writing one.

To use one: `GET /templates/{template_id}` for its variables, `POST /templates/{template_id}/preview` to look, `POST /templates/{template_id}/runs` with a header `Idempotency-Key` to make it. `GET /template-runs/{run_id}` says how far it is.

## The areas of a token

- `work` (Work items and projects): Projects, lists, work items with their fields and comments, cycles, modules, views and the timeline.
- `docs` (Docs): Docs in projects, their versions and who may read them.
- `requests` (Requests): Request types, requests with their answers and comments, and the queues of departments.
- `approvals` (Approvals): What waits for your decision, and deciding it.
- `forms` (Forms): Your forms, what they ask and the answers they got.
- `dashboards` (Dashboards): Dashboards and the figures on their cards. A card shows only what the token has an area for.
- `time` (Time and workload): Time entries, timers, workload, budgets and rates.
- `meetings` (Meetings): Booked meetings in projects, their notes and their participants.
- `templates` (Templates): Templates, work made from them, repeating work and imports.
- `automations` (Automations): Automations and what their runs did. With “read and change”, an automation can also use your connected apps and AI and send email to addresses outside your organization, and it goes on when the token is over.
- `clients` (Clients): Clients and the reports made for them.
- `people` (People and departments): Who works here, departments, teams and leave.
- `access` (Roles and access): Who has which role, and giving roles to others or taking them away. What other people were given stays when the token is over.
- `personal` (Personal): Your personal tasks, stickies, favorites and preferences. Your notices also need the areas for work items and requests.
- `files` (Files): Uploading and opening attachments, together with the area of what they are attached to.
- `organization` (Organization settings): Settings, working days, fields and statuses of the whole organization, and background jobs.
- `audit` (Audit log): Reading who changed what. Nothing in the log can be changed.

## Shapes that several addresses share

`?` after a name says that a field may be missing. `uuid`, `date`, `datetime` and `email` are texts of that form. `any` can be anything. In an answer, `Page<X>` is `{results: X[], next_cursor: string|null, total_count: int|null}`.

```ts
Project = {anchor: string|null, archive_in: int, archived_at: datetime|null, close_in: int, cover_image: string|null, cover_image_asset: uuid|null, cover_image_url: string|null, created_at: datetime, created_by: uuid|null, cycle_view: boolean, default_assignee: uuid|null, default_state: uuid|null, description: string, description_html: string|null, emoji: string|null, estimate: uuid|null, external_id: string|null, external_source: string|null, guest_view_all_features: boolean, id: uuid, identifier: string, inbox_view: boolean, intake_view: boolean, is_favorite: boolean, is_time_tracking_enabled: boolean, issue_views_view: boolean, logo_props: object, member_role: int, members: uuid[], module_view: boolean, name: string, network: int, next_work_item_sequence: int, page_view: boolean, project_lead: uuid|null, sort_order: number, timezone: string, updated_at: datetime, updated_by: uuid|null}
IssueAttachment = {asset: string, asset_url: string, attributes: object, created_by: uuid|null, id: uuid, updated_at: datetime, updated_by: uuid|null}
IssueLink = {created_at: datetime, created_by_id: uuid, id: uuid, issue_id: uuid, metadata: object, title: string, url: string}
RelatedWorkItem = {created_at: datetime, created_by: uuid|null, id: uuid, name: string, priority: string, project_id: uuid, relation_type: string, sequence_id: int, state_id: uuid, updated_at: datetime, updated_by: uuid|null}
Label = {color: string, id: uuid, name: string, name_ar: string, parent: uuid|null, project_id: uuid, sort_order: number}
WorkItemRow = {archived_at: date|null, assignee_ids: uuid[], attachment_count: int|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], link_count: int|null, module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state__group: string, state_id: uuid, sub_issues_count: int|null, target_date: date|null, updated_at: datetime, updated_by: uuid|null}
Right = {audience: {id: uuid, kind: string, label: string}[], can_change: boolean, can_delete: boolean, can_publish: boolean, is_mine: boolean, owner_gone: boolean, sharing: string}
OrganizationView = {access: int, archived_at: datetime|null, created_at: datetime, created_by: uuid|null, description: string, display_filters: object, display_properties: object, filters: object, id: uuid, is_locked: boolean, logo_props: object, name: string, name_ar: string, owned_by: uuid, project: uuid|null, pz: Right, query: {}, rich_filters: object, sort_order: number, updated_at: datetime, updated_by: uuid|null}
OrganizationViewBody = {name: string, description?: string, display_filters?: object, display_properties?: object, rich_filters?: object, sort_order?: number, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, name_ar?: string, pz?: {sharing: "private"|"everyone"|"audience", audience?: {kind: "person"|"team"|"department", id?: uuid}[]}}
OrganizationViewBody2 = {name?: string, description?: string, display_filters?: object, display_properties?: object, rich_filters?: object, sort_order?: number, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, name_ar?: string, pz?: {sharing: "private"|"everyone"|"audience", audience?: {kind: "person"|"team"|"department", id?: uuid}[]}}
State = {color: string, default: boolean, description: string, group: string, id: uuid, name: string, name_ar: string, order: number, project_id: uuid, sequence: number}
Point = {created_at: datetime, created_by: uuid|null, description: string, estimate: uuid, id: uuid, key: int, project: uuid, updated_at: datetime, updated_by: uuid|null, value: string}
Estimate = {created_at: datetime, created_by: uuid|null, description: string, id: uuid, last_used: boolean, name: string, points: Point[], project: uuid, type: string, updated_at: datetime, updated_by: uuid|null}
Draft = {assignee_ids: uuid[], completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid|null, sort_order: number, start_date: date|null, state_id: uuid|null, target_date: date|null, type_id: uuid|null, updated_at: datetime, updated_by: uuid|null}
DraftBody = {state_id?: uuid|null, parent_id?: uuid|null, label_ids?: uuid[], assignee_ids?: uuid[], name?: string|null, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none", start_date?: date|null, target_date?: date|null, sort_order?: number, external_source?: string|null, external_id?: string|null, estimate_point?: uuid|null, project_id?: uuid, cycle_id?: uuid, module_ids?: uuid[]}
Data = {completed_issues?: int, count: int, created_issues?: int, high?: int, key: string, name: string, none?: int}
ActorDetail = {avatar: string, avatar_url: string|null, display_name: string, first_name: string, id: uuid, is_bot: boolean, last_name: string}
WorkItemDetail = {description_html: string|null, id: uuid, name: string, priority: string, sequence_id: int, sort_order: number, start_date: date|null, target_date: date|null}
ProjectDetail = {cover_image: string|null, cover_image_url: string|null, description: string, id: uuid, identifier: string, logo_props: object, name: string}
Member = {avatar: string, avatar_url: string|null, display_name: string, email: string, first_name: string, id: uuid, is_bot: boolean, last_login_medium: string, last_name: string}
DescriptionVersion = {created_at: datetime, created_by: uuid|null, id: uuid, issue: uuid, last_saved_at: datetime, owned_by: uuid, project: uuid, updated_at: datetime, updated_by: uuid|null}
ProjectDescriptionVersion = {created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, issue: uuid, last_saved_at: datetime, owned_by: uuid, project: uuid, updated_at: datetime, updated_by: uuid|null}
Reaction = {actor: uuid, comment: uuid|null, created_at: datetime, created_by: uuid|null, display_name: string, id: uuid, project: uuid, reaction: string, updated_at: datetime, updated_by: uuid|null}
ProjectState = {color: string, default: boolean, description: string, group: string, id: uuid, name: string, name_ar: string, project_id: uuid, sequence: number}
ProjectLabel = {color: string, from: {id: uuid, kind: string, label: string}|null, id: uuid, name: string, name_ar: string, parent: uuid|null, project_id: uuid, sort_order: number}
View = {access: int, archived_at: datetime|null, created_at: datetime, created_by: uuid|null, description: string, display_filters: object, display_properties: object, filters: object, id: uuid, is_favorite: boolean, is_locked: boolean, logo_props: object, name: string, name_ar: string, owned_by: uuid, project: uuid, pz: Right, query: {}, rich_filters: object, sort_order: number, updated_at: datetime, updated_by: uuid|null}
Cycle = {assignee_ids: uuid[], completed_issues: int, created_by: uuid|null, description: string, end_date: datetime|null, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, status: string, total_issues: int, version: int}
ProjectLabel2 = {color: string|null, completed_issues: int, label_id: uuid|null, label_name: string|null, pending_issues: int, total_issues: int}
Assignee = {assignee_id: uuid|null, avatar_url: string|null, completed_issues: int, display_name: string|null, first_name: string|null, last_name: string|null, pending_issues: int, total_issues: int}
Module = {backlog_issues: int, cancelled_issues: int, completed_estimate_points: number, completed_issues: int, created_at: datetime, description: string, description_html: string|null, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, lead_id: uuid|null, logo_props: object, member_ids: uuid[], name: string, project_id: uuid, sort_order: number, start_date: date|null, started_issues: int, status: string, target_date: date|null, total_estimate_points: number, total_issues: int, unstarted_issues: int, updated_at: datetime}
LinkModule = {created_at: datetime, created_by: uuid|null, id: uuid, metadata: object, module: uuid, project: uuid, title: string, updated_at: datetime, updated_by: uuid|null, url: string}
ProjectModule = {archived_at?: datetime|null, backlog_estimate_points?: number, backlog_issues?: int, cancelled_estimate_points?: number, cancelled_issues?: int, completed_estimate_points?: number, completed_issues?: int, created_at?: datetime, description?: string, description_html?: string|null, distribution: {assignees: Assignee[], completion_chart: {}, labels: ProjectLabel2[]}, estimate_distribution: {}, external_id?: string|null, external_source?: string|null, id?: uuid, is_favorite?: boolean, lead_id?: uuid|null, link_module?: LinkModule[], logo_props?: object, member_ids: uuid[], name?: string, project_id?: uuid, sort_order?: number, start_date?: date|null, started_estimate_points?: number, started_issues?: int, status?: string, sub_issues?: int, target_date?: date|null, total_estimate_points?: number, total_issues?: int, unstarted_estimate_points?: number, unstarted_issues?: int, updated_at?: datetime}
DuplicateIssueDetail = {created_at: datetime, created_by: uuid|null, id: uuid, name: string, priority: string, project_id: uuid, sequence_id: int}
WorkItem = {archived_at: date|null, assignee_ids: uuid[], completed_at: datetime|null, created_at: datetime, created_by: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, target_date: date|null, updated_at: datetime, updated_by: uuid|null}
Intake = {duplicate_issue_detail: DuplicateIssueDetail|null, duplicate_to: uuid|null, id: uuid, issue: WorkItem, snoozed_till: datetime|null, source: string, status: int}
Comment = {access: string, actor: uuid, actor_detail: ActorDetail, attachments: any[], comment_html: string, comment_reactions: Reaction[], created_at: datetime, created_by: uuid|null, description: uuid, edited_at: datetime|null, external_id: string|null, external_source: string|null, id: uuid, issue: uuid, issue_detail: WorkItemDetail, parent: uuid|null, project: uuid, project_detail: ProjectDetail, updated_at: datetime, updated_by: uuid|null}
Link = {created_at: datetime, created_by: uuid|null, created_by_detail: ActorDetail, id: uuid, issue: uuid, metadata: object, project: uuid, title: string, updated_at: datetime, updated_by: uuid|null, url: string}
ProjectRelatedWorkItem = {assignee_ids: uuid[], created_at: datetime, created_by: uuid|null, id: uuid, label_ids: uuid[], name: string, priority: string, project_id: uuid, relation_type: string, sequence_id: int, sort_order: number, state_id: uuid, updated_at: datetime, updated_by: uuid|null}
ProjectReaction = {actor: uuid, actor_detail: ActorDetail, created_at: datetime, created_by: uuid|null, id: uuid, issue: uuid, project: uuid, reaction: string, updated_at: datetime, updated_by: uuid|null}
ProjectRow = {can: string[], clients: {id: uuid, name: string}[], done: int, ends: date, health: {chosen: {at: datetime, by: string|null, reason: string}|null, reasons: {code: string, count: int}[], status: string, suggested: string}, id: uuid, identifier: string, late: int, logo_props: object, manager: {display_name: string, id: uuid}|null, money: {amount: string, currency: string, share: number, spent: string}|null, name: string, starts: date, total: int}
Status = {color: string, default: boolean, group: string, id: uuid, items: int, label: string, name: {ar: string, en: string}}
StatusSet = {can: string[], id: uuid, is_standard: boolean, label: string, name: {ar: string, en: string}, scope: {id: uuid|null, kind: string, label: string}, statuses: Status[], used_by: int}
TaskType = {color: string, id: uuid, is_active: boolean, is_milestone: boolean, name_ar: string, name_en: string}
Field = {can_edit: boolean, config: object, default: any, edit_roles: uuid[], help: {ar: string, en: string, label: string}, hidden_at: datetime|null, id: uuid, key: string, name: {ar: string, en: string, label: string}, options: {archived: boolean, color: string, id: uuid, label: {ar: string, en: string, label: string}}[], purge_at: datetime|null, required: boolean, scope: {id: uuid, kind: string}, type: string, view_roles: uuid[]}
Label2 = {can: string[], color: string, id: uuid, label: string, name: {ar: string, en: string}, scope: {id: uuid|null, kind: string, label: string}, used: int}
Item = {config: object, display: string|null, field_id: uuid, files: {id: uuid, name: string, size: int}[], key: string, label: string, type: string, value: boolean|string|null}
Question = {config: object, field_id: uuid, help: {ar: string, en: string, label: string}, key: string, label: {ar: string, en: string, label: string}, options: {id: uuid, key: string, label: {ar: string, en: string, label: string}}[], required: boolean, type: string}
RequestItem = {as?: string|null, begun?: boolean, count: int|null, id?: uuid, label: string, steps?: int[], until?: datetime|null}
Route = {alternative?: any[], approvers?: {as: string, display_name: string, id: uuid, stand_in: {display_name: string, id: uuid}|null, state: string}[], at?: datetime, by?: {display_name: string, id: uuid}, decisions?: {at: datetime, by: {display_name: string, id: uuid}, comment: string|null, decision: string, for: {display_name: string, id: uuid}|null}[], flagged?: boolean, handed_over_at?: datetime|null, kind: string, late_minutes?: int|null, name?: {ar: string, en: string, label: string}, number?: int, progress?: {approved: int, of: int}, rule?: string, since?: datetime|null, skip_reason?: {only_when: object, operands: {config: object, key: string, label: string, options: {id: uuid, label: string}[], type: string}[]}|null, state: string, target?: {due_at: datetime|null, minutes: int|null, state: string}}
Step = {alternative: any[], handed_over_at: datetime|null, late_minutes: int|null, name: string, number: int, of: int, target: {due_at: datetime|null, minutes: int|null, state: string}}
Task = {assignees: {display_name: string, id: uuid}[], id: uuid, name: string, number: string, project_id: uuid, state: {color: string, group: string, name: string, name_ar: string}}
RequestRight = {actions: string[], answers: {items: Item[], section: string}[], asked_again: any[], asked_before: string|null, assignable: {display_name: string, id: uuid}[], assignee: {display_name: string, id: uuid}|null, assignees: {display_name: string, id: uuid}[], closed_at: datetime|null, comment_count: int, cycle: int, deletion: {at: datetime, by: {display_name: string, id: uuid}, reason: string}|null, department: {code: string, id: uuid, label: string}, emergency?: {expires_at: datetime|null, reason: string}|null, file_limits: {bytes: int, most: int|null, refused: string[]}, files: any[], form: {calendar: {timezone: string, today: date, week_starts: int}, sections: {key: string, questions: Question[], title: {ar: string, en: string, label: string}}[]}|null, group: string, looked_after_by: {display_name: string, id: uuid}|null, my_assignment: {as: string, for: {display_name: string, id: uuid}|null, id: uuid, step_name: string, step_number: int}|null, number: string, opened_at: datetime|null, rating: {comment: string|null, editable_until: datetime, rated_at: datetime, score: int|null}|null, readers: {admins_can_read: boolean, groups: {items: RequestItem[], kind: string}[]}, requester: {display_name: string, id: uuid}, resolved_at: datetime|null, route: Route[], status: {label: string, phrase: string, standard: string}, statuses: {id: uuid, label: string, standard: string, state_id: uuid}[], step: Step|null, steps?: {approvers: {count: int|null, id?: uuid, label: string}[], name: {ar: string, en: string, label: string}, number: int, rule: string}[], submitted_at: datetime|null, submitted_by: {display_name: string, id: uuid}|null, target: {due_at: null, minutes: null, state: string}|null, tasks?: {id: uuid, task: Task|null}[], team: {id: uuid, label: string}|null, type: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, label: string}, type_version: int, waiting_for: {display_name: string, id: uuid}[]}
Request = {assignee_ids: uuid[], attachment_count: int, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, label_ids: uuid[], link_count: int, name: string, priority: string, project_id: uuid, pz: RequestRight, sequence_id: int, start_date: date|null, state_id: uuid, sub_issues_count: int, target_date: date|null, type_id: uuid, updated_at: datetime}
Assignment = {as: string, decision?: {at: datetime, comment: string|null, decision: string}, for: {display_name: string, id: uuid}|null, id: uuid, step: Step, waiting_since: datetime|null}
RequestRight2 = {assignee: {display_name: string, id: uuid}|null, assignees: {display_name: string, id: uuid}[], cycle: int, department: {code: string, id: uuid, label: string}, group: string, number: string, requester: {display_name: string, id: uuid}, status: {label: string, phrase: string, standard: string}, step: Step|null, target: {due_at: null, minutes: null, state: string}|null, team: {id: uuid, label: string}|null, type: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, label: string}, waiting_for: {display_name: string, id: uuid}[], assignment?: Assignment}
RequestRow = {assignee_ids: uuid[], attachment_count: int, created_at: datetime, created_by: uuid|null, id: uuid, label_ids: uuid[], link_count: int, name: string, priority: string, project_id: uuid, pz: RequestRight2, sequence_id: int, start_date: date|null, state_id: uuid, sub_issues_count: int, target_date: date|null, type_id: uuid, updated_at: datetime}
RequestComment = {access: string, actor: uuid, actor_detail: {avatar_url: string|null, display_name: string, id: uuid}, comment_html: string, created_at: datetime, edited_at: datetime|null, id: uuid, issue: uuid, project: uuid, pz: {changeable_until: datetime|null, files: {id: uuid, name: string, size: int}[], private: boolean}, updated_at: datetime}
RequestStep = {alternative: any[], approvers: {as: string, display_name: string, id: uuid, stand_in: {display_name: string, id: uuid}|null, state: string}[], decisions: {at: datetime, by: {display_name: string, id: uuid}, comment: string, decision: string, for: null}[], flagged: boolean, handed_over_at: datetime|null, late_minutes: int|null, name: {ar: string, en: string, label: string}, number: int, progress: {approved: int, of: int}, rule: string, since: datetime|null, skip_reason: {only_when: object, operands: {config: object, key: string, label: string, options: any[], type: string}[]}|null, state: string, target: {due_at: datetime|null, minutes: int|null, state: string}}
RequestType = {admins_can_read: boolean, calendar: {timezone: string, today: date, week_starts: int}, department_id: uuid, draft: object, help_links: {title_ar: string, title_en: string, url: string}[], icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, my_departments: uuid[], name: {ar: string, en: string, label: string}, state: string, unpublished_changes: boolean, updated_at: datetime, version: int|null}
Approval = {answer: {approve: boolean, at: datetime, note: string}|null, asked: int, asked_at: datetime, by: {display_name: string, id: uuid}, closed: boolean, due_at: datetime|null, id: uuid, need: string, text: string, title: string}
Setting = {anonymous: boolean, change: boolean, closed_text: string, closes_at: datetime|null, copy: boolean, most: int|null, notify: string, once: boolean, opens_at: datetime|null, who: string}
Form = {address?: string, anonymous?: boolean, answers?: int, can_edit?: boolean, color?: string|null, draft?: object, drawing?: {options: int, title: string, type: string}[], google?: {checked_at: datetime, is_changed_here: boolean, keeps_on: boolean, problem: {code: string, message: string|null}|null}|null, id?: uuid, is_changed: boolean, is_mine?: boolean, is_shared?: boolean, language?: string, lists?: {answer: {id: uuid, kind: string, label: string}[], edit: {id: uuid, kind: string, label: string}[], read: {id?: uuid, kind: string, label: string}[]}, look: object, most_bytes?: int, name?: string, owner?: {display_name: string, id: uuid}, owner_gone?: boolean, public_forms?: boolean, reminded_at?: datetime|null, results_shown?: boolean, revision: int, settings?: Setting, state?: string, updated_at: datetime, version?: int|null, waiting?: int, who?: string}
Card = {id: uuid, kind: string, layout: {h: int, w: int, x: int, y: int}, spec: object, title: string, version: int}
Dashboard = {can_edit: boolean, can_publish: boolean, cards: Card[], description: string, filters: object, id: uuid, is_mine: boolean, is_pinned: boolean, is_shared: boolean, name: {ar: string, en: string, label: string}, owner: {display_name: string, id: uuid}, owner_gone: boolean, project: {id: uuid, label: string}|null, ready_made: string|null, sharing: {edit: {id: uuid, kind: string, label: string}[], view: {id: uuid, kind: string, label: string}[]}, source_projects: {id: uuid, label: string}[], updated_at: datetime, version: int}
Group = {color: string|null, combined: string|null, empty_count: int, key: string|null, label: string, values: (int|string|null)[]}
Entry = {asks_time: boolean, can_change: boolean, ended_at: datetime|null, entry_date: date, id: uuid, item_id: uuid, minutes: int, note: string, paused_at: datetime|null, paused_seconds: number, running: boolean, started_at: datetime|null, user_id: uuid}
Timer = {asks_time: boolean, can_change: boolean, can_stop: boolean, ended_at: datetime|null, entry_date: date, id: uuid, item: {id: uuid, name: string|null, project_id: uuid, project_identifier: string|null, sequence_id: int|null}, item_id: uuid, minutes: int, note: string, paused_at: datetime|null, paused_seconds: number, running: boolean, started_at: datetime, user_id: uuid}
Budget = {amount: string|null, can_manage: boolean, currency: string, expense_total: string, expenses: {amount: string, id: uuid, note: string, spent_on: date}[], labor_total: string, people: {display_name: string, id: uuid}[], rates: {amount: string, display_name: string, id: uuid, starts_on: date, user_id: uuid}[], remaining: string|null, spent: string, today: date, unpriced_entries: int}
WorkloadWorkItemRow = {assignees: uuid[], can_change: boolean, estimate: int|null, id: uuid, logged: int, name: string, project_id: uuid, project_identifier: string, sequence_id: int, start_date: date|null, target_date: date|null}
Note = {actions: {converted: boolean, id: uuid, task: {id: uuid, ref: string}|null, text: string}[], agenda: string, can_edit: boolean, description: string, destinations: {id: uuid, name: string}[], meeting_id: uuid, outcomes: string, revision: int}
Calendar = {attendees: {id: uuid|null, name: string}[], attending: boolean, can_edit: boolean, cancelled: boolean, ends_at: datetime, host: {id: uuid, name: string}, hosting: boolean, id: uuid, item_key: string|null, join_url: string, place: string, shared_by: uuid[], source: string, starts_at: datetime, title: string}
Meeting = {can_edit: boolean, cancelled: {at: datetime, by: string, reason: string}|null, emptied: string, ends_at: datetime, hosts: {name: string, user_id: uuid|null}[], item_id: uuid, join_state: string, join_url: string, more_people: int, moved: int|null, people: {answers?: {answer: string, question: string}[], email: string, kind: string, name: string, user_id: uuid|null}[], place: string, place_kind: string, set_in_calendly: boolean, source: string, starts_at: datetime}
EventType = {active: boolean|null, gone: boolean, kind: string, name: string, owner: string, project: {archived: boolean, id: uuid, label: string}|null, uri: string}
Template = {can: {change: boolean, delete: boolean, hide: boolean, share: boolean, use: boolean}, counts: {cycles?: int, items?: int, links?: int, modules?: int, variables?: int}, created_at: datetime, description: {ar: string, en: string, label: string}, draft?: object|null, draft_rev?: int, example: boolean, has_draft: boolean, hidden: boolean, id: uuid, kind: string, last_used_at: datetime|null, logo_props: object, mine: boolean, name: {ar: string, en: string, label: string}, named_people?: {id: uuid, display_name: string}[], owner: {display_name: string, id: uuid}, payload: object|null, schedules: int, sharing: {audience: {id: uuid, kind: string, label: string}[], places: {id: uuid, kind: string, label: string}[], reach: {everyone: boolean, people: int, places: int}|null, state: string}, source_project?: {id: uuid, name: string}|null, uses: int, version: {number: int, published_at: datetime}|null}
TemplateProject = {name?: string, identifier?: string, lead?: uuid|null, description?: string, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color: string}, emoji?: {value: string}}, cover_image?: string, cover_image_asset?: uuid|null}
TemplateItem = {assignees: {display_name: string, id: uuid}[], cycle: any, description_html: string|null, due: date|null, effort: int|null, estimate: {id: uuid, value: string}|null, fields: object, labels: {create: boolean, id: uuid, name: string}[], modules: any[], n: int, parent: int|null, priority: string, start: date|null, state: {group: string, id: uuid, name: string}|null, title: string, type: {id: uuid, name: string}|null}
Plan = {adds_members: any[], counts: {cycles: int, items: int, links: int, modules: int}, cycles: any[], items: TemplateItem[], left_out: any[], links: {from: int, lag_days: int, to: int, type: string}[], modules: any[], ok: boolean, problems: any[], project: uuid|null, top: {due: date|null, kind: string, start: date|null, title: string}}
Instance = {error: {at: string, code: string, message: string|null}|null, kept: {by: any, ref: string}|null, label: string, position: int, project: {identifier?: string}, root: {id: uuid, kind: string, name: string, project_id: uuid, ref: string}|null, start: date|null, state: string, values: object}
Run = {can_undo: boolean, created_at: datetime, done: int, failed: int, finished_at: datetime|null, id: uuid, instances: Instance[], item_count: int, kind: string, project: {id: uuid, name: string}|null, state: string, template: {id: uuid, label: string}, total: int, undo_until: datetime|null, version: int}
Can = {change: boolean, delete: boolean, pause: boolean, resume: boolean, resume_as_me: boolean, run_now: boolean}
TemplateSchedule = {after_done_days: int|null, ahead_days: int, can: Can, created_at: datetime, ends_on: date|null, failures: int, id: uuid, last_root_id: uuid|null, last_run: {at: datetime, id: uuid, state: string}|null, last_start_on: date|null, mine: boolean, next_run_at: datetime|null, next_start_on: date, owner: {display_name: string, id: uuid}, pause_message: string|null, pause_reason: string|null, project: {id: uuid, name: string}, repeat: {days?: int[], every: int, unit: string, day?: int}|null, state: string, template: {id: uuid|null, kind: string|null, label: string|null}, values: object, work_item: uuid|null}
TemplateScheduleBody = {template?: uuid, work_item?: uuid|null, project: uuid, repeat?: {unit: "day"|"week"|"month"|"year", every?: int, days?: int[]}|null, after_done_days?: int|null, ahead_days?: int, values?: {[key]: object}, start_on?: date|null, ends_on?: date|null, state?: "on"|"paused", resume_as_me?: boolean}
Count = {done: int, failed: int, left_out: int, total: int, kept?: int, undone?: int}
Import = {counts: Count, created_at: datetime, file_name: string, finished_at: datetime|null, id: uuid, kept: {id: uuid, name: string, ref: string}[], problem_count: int, problems: {column: string, is_warning: boolean, message: string|null, row: int, value: string}[], state: string, undo_until: datetime|null}
Column = {asks_order: boolean, date_order: any, field: string|null, index: int, name: string, samples: string[]}
Unknown = {can_make: boolean, column: int, field: string|null, group: any, rows: int, value: string}
ProjectImport = {choices: {assignee?: {id: uuid, label: string}[]}, columns: Column[], counts: {}, created_at: datetime, fields: {is_custom: boolean, key: string, label: string}[], file_name: string, finished_at: datetime|null, has_title: boolean, id: uuid, kept: {id: uuid, name: string, ref: string}[], preview: {columns: int[], rows: {cells: string[], row: int, wrong: boolean, wrong_columns: int[]}[]}, problem_count: int, problems: {column: string, is_warning: boolean, message: string|null, row: int, value: string}[], row_counts: {all: int, ready: int}, sheet: {encoding: string|null, kind: string, separator: string|null, sheet: string|null, sheets: string[]}, state: string, undo_until: datetime|null, unknown: Unknown[]}
Node = {id: string, kind: string, name: string, note: string, off: boolean, on_error: string, params: object, retry: {seconds: int|null, times: int}, x: int, y: int}
Rule = {actions: {kind: string, text: string}[], author: {display_name: string, id: uuid}, can_edit: boolean, conditions: object, consecutive_failures: int, description: string, flow: boolean, id: uuid, last_run: {at: datetime, outcome: string}|null, name: string, place: {department?: uuid, project?: uuid}, problems: int, state: string, steps: string[], stopped_because: string|null, trigger: {kind?: string}, updated_at: datetime}
Flow = {author: {display_name: string, id: uuid}, can_edit: boolean, changed: boolean, classic: boolean, description: string, graph: {edges: {from: string, port: string, to: string}[], nodes: Node[]}, hooks: {[key]: string}, id: uuid, name: string, place: {project?: uuid, organization?: boolean}, problems: {code: string, field: string|null, message: string|null, node: string|null}[], published: {at: datetime, by: {display_name: string, id: uuid}, number: int}|null, state: string, stopped_because: string|null, updated_at: datetime}
AutomationRun = {author: {display_name: string, id: uuid}, depth: int, due_at: datetime|null, error: {code: string, message: string}|null, finished_at: datetime|null, flow: uuid, id: uuid, item: {id: uuid, ref: string}|null, preview: boolean, source: string, started_at: datetime, status: string, until: string|null, version: int|null}
AutomationStep = {attempt: int, due_at: datetime|null, error: {code: string, message: string}|null, finished_at: datetime|null, input: object|null, node: string|null, output: object, path: string, port: string, started_at: datetime, status: string}
AutomationRun2 = {author: {display_name: string, id: uuid}, depth: int, due_at: datetime|null, error: {code: string, message: string}|null, finished_at: datetime|null, flow: uuid, graph: {edges: {from: string, port: string, to: string}[], nodes: Node[]}, id: uuid, item: {id: uuid, ref: string}|null, preview: boolean, private: boolean, source: string, started_at: datetime, status: string, steps: AutomationStep[], until: string|null, version: int}
AutomationNode = {id: string, kind: string, name?: string, x?: number, y?: number, params?: object, on_error?: "stop"|"continue"|"path", retry?: {times?: int, seconds?: int}, off?: boolean, note?: string}
ClientProject = {archived: boolean, id: uuid, identifier: string, logo_props: object, name: string, progress: {done: int, total: int}}
Report = {can: string[], client: {id: uuid, name: string}|null, file_url: string|null, id: uuid, kind: string, locale: string, made_at: datetime, made_by: string, project_id: uuid, state: string, title: string}
Client = {archived_at: datetime|null, can: string[], contacts: {email: string, name: string, note: string, phone: string, role: string}[], has_projects: boolean, id: uuid, logo_url: string|null, name: string, notes: string, projects: ClientProject[], reports: Report[]}
ProjectPlan = {cards: uuid[], client: {id: uuid, name: string}|null, columns: string[], estimates: boolean, from: any, group: string, kind: string, locale: string, money: boolean, orientation: string, people: boolean, risks_text: string, sections: string[], size: string, status_text: string, title: string, to: any}
ReportBody = {kind: "plan"|"progress", title: string, locale: "en"|"ar", size?: "A4"|"LETTER", orientation?: "landscape"|"portrait", to?: date|null, client?: uuid|null, sections: string[], columns?: string[], group?: "module"|"cycle"|"status"|"none", cards?: uuid[], status_text?: string, risks_text?: string, people?: boolean, money?: boolean, estimates?: boolean, from?: date|null}
MemberRight = {deactivated_at?: datetime|null, departments?: {code: string, id: uuid, label: string}[], is_owner?: boolean, last_seen?: datetime|null, manager: {display_name: string, id: uuid}|null, roles?: {label: string, place_kind: string, place_label: string|null}[], teams?: any[]}
Member2 = {created_at: datetime, id: uuid, is_active: boolean, member: Member, pz: MemberRight, role: int}
People = {departments?: {code: string, id: uuid, name: {ar: string, en: string, label: string}}[], display_name: string, email: string, id: uuid, locale: string, manager: {display_name: string, id: uuid}|null, teams?: {id: uuid, name: {ar: string, en: string, label: string}}[]}
Team = {can_ask: boolean, department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}|null, id: uuid, member_count: int, name: {ar: string, en: string, label: string}, waiting?: int}
JoinRequest = {asked_at: datetime, display_name: string, email: string, has_account: boolean, id: uuid, person: {display_name: string, email: string, id: uuid|null}, since: datetime, state: string, via: string}
Role = {id: uuid, is_builtin: boolean, key: string|null, name: {ar: string, en: string, label: string}, permissions: string[], tier: int|null}
Grant = {audience: {detail: int|null, id: uuid|null, kind: string, label: string, service_account?: boolean}[], by: {display_name: string, id: uuid}|null, can_change: boolean, id: uuid, opens_requests: boolean, role: {id: uuid, key: string|null, name: {ar: string, en: string, label: string}}, since: datetime, source: {kind: string, place: {id: any, kind: string, label: string}|null, step: any}}
Children = {can: string[], code: string, id: uuid, kind: string, label: string, logo_props: object}
Place = {can: string[], category?: string, children?: Children[], id: uuid, kind: string, label: string, logo_props?: object}
Home = {about: {ar: string, en: string, label: string}, ask: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, name: {ar: string, en: string, label: string}}[], can: string[], department: {code: string, id: uuid, label: string}, links: {id: uuid, title: {ar: string, en: string, label: string}, url: string}[], pins: {id: uuid, page: {id: uuid, is_private: boolean, name: string, project: {id: uuid, identifier: string, label: string}, updated_at: datetime}}[], places: Place[]}
PersonalTask = {checklist: {done: boolean, text: string}[], created_at: datetime, done_at: datetime|null, due_on: date|null, id: uuid, notes: string, priority: string, remind_at: datetime|null, repeat: {days: int[], every: int, unit: string}|null, title: string}
NotificationPreference = {email: boolean, email_state: string, group: {key: string, label: string}, in_app: boolean|null, kind: string, label: string, needs_action: boolean}
Pin = {folded: boolean, height: int, order: int, width: int, x: number, y: number}
Sticky = {background_color: string|null, color: string|null, created_at: datetime, created_by: uuid|null, description: {}, description_html: string|null, id: uuid, logo_props: object, name: string|null, owner: uuid, pin: Pin|null, sort_order: number, updated_at: datetime, updated_by: uuid|null}
MePin = {x?: number, y?: number, width?: int, height?: int, order?: int, folded?: boolean}
StickyBody = {name?: string|null, description_html?: string, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, color?: string|null, background_color?: string|null, sort_order?: number, pin?: MePin|null}
QuickLink = {created_at: datetime, created_by: uuid|null, id: uuid, metadata: object, owner: uuid, project: uuid|null, title: string, updated_at: datetime, updated_by: uuid|null, url: string}
Notification = {archived_at: datetime|null, created_at: datetime, created_by: uuid|null, data: {issue?: {id: uuid, identifier: string, name: string, sequence_id: int}, issue_activity?: {field: string|null, id: uuid, new_value: string|null, verb: string}, pz?: {kind: string, open: any, text: string, title: string}}, entity_identifier: uuid|null, entity_name: string, id: uuid, message: string|null, message_html: string, message_stripped: string|null, project: uuid|null, read_at: datetime|null, receiver: uuid, sender: string, snoozed_till: datetime|null, title: string, triggered_by: uuid|null, triggered_by_details: ActorDetail|null, updated_at: datetime, updated_by: uuid|null}
Favorite = {entity_data: {id: uuid, logo_props: object, name: string, project_id?: uuid}|null, entity_identifier: uuid|null, entity_type: string, id: uuid, is_folder: boolean, name: string|null, parent: uuid|null, project_id: uuid|null, sequence: number}
Profile = {background_color: string|null, company_name: string, created_at: datetime, id: uuid, is_app_rail_docked: boolean, is_smooth_cursor_enabled: boolean, language: string, mobile_timezone_auto_set: boolean, notification_view_mode: string, role: string|null, start_of_the_week: int, theme: object, updated_at: datetime, user: uuid|null}
Attachment = {asset: string, asset_url: string, attributes: object, comment: uuid|null, created_at: datetime, created_by: uuid|null, entity_identifier: uuid|null, entity_type: string, external_id: string|null, external_source: string|null, id: uuid, is_archived: boolean, is_uploaded: boolean, issue: uuid, page: any, project: uuid, size: number, updated_at: datetime, updated_by: uuid|null, user: uuid|null}
Organization = {background_color: string|null, created_at: datetime, created_by: uuid|null, id: uuid, logo: string|null, logo_asset: uuid|null, logo_url: string|null, name: string, organization_size: string|null, owner: uuid, slug: string, timezone: string, total_members: int, updated_at: datetime, updated_by: uuid|null}
SettingOrganization = {automation_email_outside: boolean, automation_scripts: boolean, automation_web: boolean, currency: string, default_locale: string, source_url: string, timezone: string}
Dark = {--bg-accent-primary: string, --bg-accent-primary-active: string, --bg-accent-primary-hover: string, --bg-accent-subtle: string, --bg-accent-subtle-hover: string, --border-accent-strong: string, --border-accent-subtle: string, --brand-200: string, --brand-300: string, --brand-default: string, --txt-accent-primary: string, --txt-accent-secondary: string, --txt-icon-accent-primary: string, --txt-link-primary: string}
```

## All addresses

Every path comes after `/api/v1`. “Needs” names the areas that the token must have. A path in braces holds an ID or a name that another address gives.

### For every token

`GET /me` Reads who the token works for, which areas and places it has, and the organization.
- Needs: -; also for limited tokens
- Answer: 200 `{display_name: string, email: string, id: uuid, locale: string, organization: {name: string, slug: string, timezone: string}, token: {areas: {[key]: "read"|"write"}, id: uuid, name: string, places: {department?: uuid, project?: uuid}[]|null}}`

`GET /timezones` Lists the time zones that can be chosen for a person or a project.
- Needs: -; also for limited tokens
- Answer: 200 `{timezones: {gmt_offset: string, label: string, utc_offset: string, value: string}[]}`

`GET /api-reference` Reads this reference, as OpenAPI for tools or as a text for AI agents.
- Needs: -; also for limited tokens
- Parameters: `as?: "openapi"|"text", download?: boolean, lang?: "en"|"ar"`
  - `as`: A file for tools or a text for AI agents.
  - `download`: With `true`, a browser saves it.
  - `lang`: The language of the text. Left out, it is the one of the account.
- Answer: 200 application/vnd.oai.openapi+json / 200 text/markdown

### Work items and projects

`GET /projects` Lists the projects and lists that you can open, with their names and identifiers.
- Needs: work:read
- Archived projects are in the list too, with `archived_at` set. `member_role` is 20 for a manager, 15 for an editor and 5 for a reader.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{archived_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_view: boolean, guest_view_all_features: boolean, id: uuid, identifier: string, inbox_view: boolean, intake_count: int, issue_views_view: boolean, logo_props: object, member_role: int, module_view: boolean, name: string, network: int, page_view: boolean, project_lead: uuid|null, sort_order: number, updated_at: datetime, updated_by: uuid|null}>`

`POST /projects` Makes a project or a list at a place in the tree.
- Needs: work:write
- Without `department` it stands outside the departments. `kind` is `project` or `list`, and a list has no cycles and modules. The `project_lead` becomes a manager too.
- Body: `{department?: uuid|null, folder?: uuid|null, status_set?: uuid|null, kind?: "project"|"list", name: string, description?: string, network?: 0|2, identifier: string, module_view?: boolean, cycle_view?: boolean, issue_views_view?: boolean, page_view?: boolean, is_time_tracking_enabled?: boolean, guest_view_all_features?: boolean, archive_in?: int, close_in?: int, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, timezone?: string, external_source?: string|null, external_id?: string|null, default_assignee?: uuid|null, project_lead?: uuid|null, cover_image_asset?: uuid|null, estimate?: uuid|null, default_state?: uuid|null}`
- Example: `{"name": "Website relaunch", "identifier": "WEB", "kind": "project", "department": "<ID>"}`
- Answer: 201 `Project`

`GET /projects/details` Lists the projects that you can open with their settings and members.
- Needs: work:read
- Archived projects are in the list too, with `archived_at` set. `member_role` is 20 for a manager, 15 for an editor and 5 for a reader.
- Parameters: `fields?: string, search?: string, limit?, cursor?`
  - `fields`: Only these fields, with commas between them.
  - `search`: The words to look for.
- Answer: 200 `Page<Project>`

`GET /projects/{project_id}` Reads one project with its settings.
- Needs: work:read; also for limited tokens
- An archived project answers `404` here, although the list shows it.
- Answer: 200 `Project`

`PATCH /projects/{project_id}` Changes the name, the description or the settings of a project.
- Needs: work:write
- `inbox_view: true` turns the intake on, and `estimate` chooses the estimate scale. An archived project cannot be changed.
- Body: `{name?: string, description?: string, network?: 0|2, identifier?: string, module_view?: boolean, cycle_view?: boolean, issue_views_view?: boolean, page_view?: boolean, is_time_tracking_enabled?: boolean, guest_view_all_features?: boolean, archive_in?: int, close_in?: int, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, timezone?: string, external_source?: string|null, external_id?: string|null, default_assignee?: uuid|null, project_lead?: uuid|null, cover_image_asset?: uuid|null, estimate?: uuid|null, default_state?: uuid|null, inbox_view?: boolean}`
- Example: `{"name": "Website", "inbox_view": true}`
- Answer: 200 `Project`

`DELETE /projects/{project_id}` Deletes a project with everything in it.
- Needs: work:write
- Answer: 204

`GET /project-identifiers` Says whether a project identifier such as WEB is already taken.
- Needs: work:read
- `exists` is a number, and 0 means that the identifier is free.
- Parameters: `name: string`
  - `name`: The identifier to look for, such as `WEB`.
- Answer: 200 `{exists: int}`

`GET /project-stats` Counts the work items, cycles, modules and members of projects.
- Needs: work:read
- `completed_issues` counts cancelled work items too.
- Parameters: `fields?: string, project_ids?: string, limit?, cursor?`
  - `fields`: Only these fields, with commas between them.
  - `project_ids`: Only these projects: IDs with commas between them.
- Answer: 200 `Page<{completed_issues: int, id: uuid, total_cycles: int, total_issues: int, total_members: int, total_modules: int}>`

`GET /work-items/{project_identifier}-{number}` Reads one work item by its number, such as WEB-12.
- Needs: work:read; also for limited tokens
- Answer: 200 `{archived_at: date|null, assignee_ids: uuid[], attachment_count: int, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, is_intake: boolean, is_subscribed: boolean, issue_attachments?: IssueAttachment[], issue_link?: IssueLink[], issue_reactions?: {actor: uuid, display_name: string, id: uuid, issue: uuid, reaction: string}[], issue_related?: RelatedWorkItem[], issue_relation?: RelatedWorkItem[], label_ids: uuid[], labels?: Label[], link_count: int, module_ids: uuid[], name: string, parent?: uuid|null, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state?: {color: string, group: string, id: uuid, name: string}, state_id: uuid, sub_issues_count: int, target_date: date|null, updated_at: datetime, updated_by: uuid|null}`

`GET /work-items` Lists the work items of all projects that you can open, filtered as you ask.
- Needs: work:read
- Archived work items and those that wait in the intake are not in the list. `updated_at__gt` works only in the list of one project.
- Parameters: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: With `1`, without meetings.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `no_due_date`: With `1`, only work items without a due date.
  - `order_by`: The field to sort by, with `-` before it for the other direction. Also `customproperty_<ID of the field>`.
  - `project`: Only this project.
- Answer: 200 `Page<WorkItemRow>`

`GET /organization-views` Lists the saved views that cover several projects.
- Needs: work:read
- Parameters: `fields?: string, order_by?: string, limit?, cursor?`
  - `fields`: Only these fields, with commas between them.
  - `order_by`: The field to sort by, with `-` before it for the other direction.
- Answer: 200 `Page<OrganizationView>`

`POST /organization-views` Saves a view that covers several projects.
- Needs: work:write
- A new view is private. `pz: {"sharing": "everyone"}` shares it, or `pz: {"sharing": "audience", "audience": [...]}` with chosen people, teams and departments.
- Body: `OrganizationViewBody`
- Answer: 201 `OrganizationView`

`GET /organization-views/{view_id}` Reads one saved view that covers several projects.
- Needs: work:read
- Answer: 200 `OrganizationView`

`PUT /organization-views/{view_id}` Replaces a saved view that covers several projects.
- Needs: work:write
- Only `name` is required. What is left out stays as it is.
- Body: `OrganizationViewBody`
- Answer: 200 `OrganizationView`

`PATCH /organization-views/{view_id}` Changes a saved view that covers several projects.
- Needs: work:write
- Only the owner can change whom it is shared with. A locked view cannot be changed.
- Body: `OrganizationViewBody2`
- Answer: 200 `OrganizationView`

`DELETE /organization-views/{view_id}` Deletes a saved view that covers several projects.
- Needs: work:write
- Answer: 204

`GET /states` Lists the states of the projects that you are a member of.
- Needs: work:read
- `group` can also be `blocked`, for work that has started and is stuck.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<State>`

`GET /project-labels` Lists the labels of the projects that you are a member of.
- Needs: work:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Label>`

`GET /cycles` Lists the cycles of the projects that you are a member of.
- Needs: work:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{backlog_issues: int, cancelled_issues: int, completed_issues: int, description: string, end_date: datetime, external_id: string|null, external_source: string|null, id: uuid, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, started_issues: int, total_issues: int, unstarted_issues: int}>`

`GET /modules` Lists the modules of the projects that you are a member of.
- Needs: work:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{archived_at: datetime|null, backlog_issues: int, cancelled_issues: int, completed_issues: int, created_at: datetime, description: string, description_html: string|null, external_id: string|null, external_source: string|null, id: uuid, lead_id: uuid|null, logo_props: object, member_ids: uuid[], name: string, project_id: uuid, sort_order: number, start_date: date|null, started_issues: int, status: string, target_date: date|null, total_issues: int, unstarted_issues: int, updated_at: datetime}>`

`GET /estimates` Lists the estimate scales that projects use.
- Needs: work:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Estimate>`

`GET /me/drafts` Lists your drafts of work items.
- Needs: work:read
- Parameters: `exclude_meetings?: "1", no_due_date?: "1", project?: uuid, limit?, cursor?`
  - `exclude_meetings`: With `1`, without meetings.
  - `no_due_date`: With `1`, only work items without a due date.
  - `project`: Only this project.
- Answer: 200 `Page<Draft>`

`POST /me/drafts` Keeps a draft of a work item that only you can see.
- Needs: work:write
- Body: `DraftBody`
- Answer: 201 `Draft`

`PATCH /me/drafts/{draft_id}` Changes one of your drafts.
- Needs: work:write
- `project_id` cannot be changed later.
- Body: `DraftBody`
- Answer: 204

`DELETE /me/drafts/{draft_id}` Deletes one of your drafts.
- Needs: work:write
- Answer: 204

`POST /me/drafts/{draft_id}/publish` Turns a draft into a work item in its project.
- Needs: work:write
- The work item is made from the body and not from the draft, so send all fields again, at least `name`. The draft needs a project and is deleted afterwards.
- Body: `{state_id?: uuid|null, parent_id?: uuid|null, label_ids?: uuid[], assignee_ids?: uuid[], name: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none", start_date?: date|null, target_date?: date|null, sort_order?: number, external_source?: string|null, external_id?: string|null, estimate_point?: uuid|null, cycle_id?: uuid, module_ids?: uuid[]}`
- Answer: 201 `{archived_at: date|null, assignee_ids: uuid[], assignees: uuid[], completed_at: datetime|null, created_at: datetime, created_by: uuid|null, description_html: string|null, estimate_point: uuid|null, external_id: string|null, external_source: string|null, id: uuid, label_ids: uuid[], labels: uuid[], name: string, parent: uuid|null, parent_id: uuid|null, point: any, priority: string, project: uuid, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state: uuid, state_id: uuid, target_date: date|null, type: any, updated_at: datetime, updated_by: uuid|null}`

`GET /search` Finds projects, work items, cycles, modules, views and docs by words.
- Needs: work:read
- `results` holds one list for each kind, without pages, with at most 100 work items. The words have to stand in the name as one piece.
- Parameters: `entities?: string, project_id?: uuid, search: string, workspace_search?: "true"|"false"`
  - `entities`: Only these kinds, with commas between them: `project`, `issue` (work items), `cycle`, `module`, `issue_view` (views), `page` (docs), `intake`.
  - `project_id`: The project to search in, when not in all of them.
  - `search`: The words to look for in names, and in numbers such as `WEB-12`.
  - `workspace_search`: With `true`, in all projects.
- Answer: 200 `{results: {cycle?: {id: uuid, name: string, project__identifier: string, project_id: uuid}[], intake?: {id: uuid, name: string, project__identifier: string, project_id: uuid, sequence_id: int}[], issue?: {id: uuid, name: string, project__identifier: string, project_id: uuid, sequence_id: int}[], issue_view?: {id: uuid, name: string, project__identifier: string, project_id: uuid}[], module?: {id: uuid, name: string, project__identifier: string, project_id: uuid}[], page: {id: uuid, name: string, project_identifiers: string[], project_ids: uuid[]}[], project?: {id: uuid, identifier: string, name: string}[]}}`

`GET /search/suggestions` Finds a few people, projects, work items, cycles, modules or docs to mention or to link.
- Needs: work:read
- Parameters: `count?: int, project_id?: uuid, query?: string, query_type?: string`
  - `count`: How many of each kind, usually 5.
  - `project_id`: Only in this project.
  - `query`: The first letters or words.
  - `query_type`: What to find, with commas between them: `user_mention` (people), `project`, `issue` (work items), `cycle`, `module`, `page` (docs).
- Answer: 200 `{cycle?: {id: uuid, name: string, project__identifier: string, project_id: uuid, status: string}[], issue?: {id: uuid, name: string, priority: string, project__identifier: string, project_id: uuid, sequence_id: int, state_id: uuid, type_id: uuid|null}[], module?: {id: uuid, name: string, project__identifier: string, project_id: uuid, status: string}[], page?: {id: uuid, logo_props: object, name: string, projects__id: uuid}[], project?: {id: uuid, identifier: string, logo_props: object, name: string}[], user_mention?: {member__avatar_url: string, member__display_name: string, member__id: uuid}[]}`

`GET /analytics` Reads totals across your projects, either an overview or the work items by state.
- Needs: work:read
- Parameters: `date_filter?: string, project_ids?: string, tab?: "overview"|"work-items"`
  - `date_filter`: The period, such as `yesterday`, `last_7_days` or `last_30_days`.
  - `project_ids`: Only these projects: IDs with commas between them.
  - `tab`: What to count.
- Answer: 200 `{backlog_work_items?: {count: int}, completed_work_items?: {count: int}, started_work_items?: {count: int}, total_admins?: {count: int}, total_cycles?: {count: int}, total_guests?: {count: int}, total_intake?: {count: int}, total_members?: {count: int}, total_projects?: {count: int}, total_users?: {count: int}, total_work_items: {count: int}, un_started_work_items?: {count: int}}`

`GET /analytics/stats` Counts the work items of each project by state, for a table.
- Needs: work:read
- `date_filter` has no effect here.
- Parameters: `date_filter?: string, project_ids?: string, type?: "work-items", limit?, cursor?`
  - `date_filter`: The period, such as `yesterday`, `last_7_days` or `last_30_days`.
  - `project_ids`: Only these projects: IDs with commas between them.
  - `type`: Which numbers.
- Answer: 200 `Page<{backlog_work_items: int, cancelled_work_items: int, completed_work_items: int, project__name: string, project_id: uuid, started_work_items: int, un_started_work_items: int}>`

`GET /analytics/charts` Reads the points of a chart across projects.
- Needs: work:read
- `type` is `projects` (when left out), `work-items` for each month, or `custom-work-items` with `x_axis` and `group_by`.
- Parameters: `date_filter?: string, group_by?: "STATES"|"STATE_GROUPS"|"LABELS"|"ASSIGNEES"|"ESTIMATE_POINTS"|"CYCLES"|"MODULES"|"PRIORITY"|"START_DATE"|"TARGET_DATE"|"CREATED_AT"|"COMPLETED_AT"|"CREATED_BY", project_ids?: string, type?: "projects"|"work-items"|"custom-work-items", x_axis?: "STATES"|"STATE_GROUPS"|"LABELS"|"ASSIGNEES"|"ESTIMATE_POINTS"|"CYCLES"|"MODULES"|"PRIORITY"|"START_DATE"|"TARGET_DATE"|"CREATED_AT"|"COMPLETED_AT"|"CREATED_BY", limit?, cursor?`
  - `date_filter`: The period, such as `yesterday`, `last_7_days` or `last_30_days`.
  - `group_by`: With the type `custom-work-items`, how each point is split.
  - `project_ids`: Only these projects: IDs with commas between them.
  - `type`: Which numbers.
  - `x_axis`: With the type `custom-work-items`, what the points of the chart stand for.
- Answer: 200 `Page<{count: int, key: string, name: string}> & {data?: Data[], schema?: object}`

`GET /people/{user_id}/activity` Lists what a person changed in work items that you can open.
- Needs: work:read
- Parameters: `order_by?: string, project?: uuid, limit?, cursor?`
  - `order_by`: The field to sort by, with `-` before it for the other direction.
  - `project`: Only these projects. The parameter may be there several times.
- Answer: 200 `Page<{actor: uuid, actor_detail: ActorDetail, attachments: any[], comment: string|null, created_at: datetime, created_by: uuid|null, epoch: number, field: string|null, id: uuid, issue: uuid, issue_comment: any, issue_detail: WorkItemDetail, new_identifier: uuid|null, new_value: string|null, old_identifier: uuid|null, old_value: string|null, project: uuid, project_detail: ProjectDetail, source_data: any, updated_at: datetime, updated_by: uuid|null, verb: string}>`

`GET /people/{user_id}/work-items` Lists the work items that a person made, has or follows and that you can open.
- Needs: work:read
- Work items that were assigned to the person earlier are in it too.
- Parameters: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: With `1`, without meetings.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `no_due_date`: With `1`, only work items without a due date.
  - `order_by`: The field to sort by, with `-` before it for the other direction. Also `customproperty_<ID of the field>`.
  - `project`: Only this project.
- Answer: 200 `Page<WorkItemRow>`

`GET /people/{user_id}/profile` Reads the profile of a person and their numbers in each project that you can open.
- Needs: work:read
- Answer: 200 `{project_data: {assigned_issues: int, completed_issues: int, created_issues: int, id: uuid, logo_props: object, pending_issues: int}[], user_data: {avatar_url: string|null, cover_image_url: string|null, date_joined: datetime, display_name: string, email: string, first_name: string, last_name: string, user_timezone: string}}`

`GET /people/{user_id}/stats` Counts the work items of a person by state and priority.
- Needs: work:read
- Parameters: `exclude_meetings?: "1", no_due_date?: "1", project?: uuid`
  - `exclude_meetings`: With `1`, without meetings.
  - `no_due_date`: With `1`, only work items without a due date.
  - `project`: Only this project.
- Answer: 200 `{assigned_issues: int, completed_issues: int, created_issues: int, pending_issues: int, present_cycles: {cycle__id: uuid, cycle__name: string, cycle__project_id: uuid}[], priority_distribution: {priority: string, priority_count: int, priority_order: int}[], state_distribution: {state_count: int, state_group: string}[], subscribed_issues: int, upcoming_cycles: {cycle__id: uuid, cycle__name: string, cycle__project_id: uuid}[]}`

`POST /projects/{project_id}/archive` Archives a project.
- Needs: work:write
- Answer: 200 `{archived_at: datetime|null}`

`DELETE /projects/{project_id}/archive` Brings a project back from the archive.
- Needs: work:write
- Answer: 204

`GET /projects/{project_id}/members` Lists the members of a project with their roles.
- Needs: work:read; also for limited tokens
- `role` is 20 for a manager, 15 for an editor and 5 for a reader. Service accounts are not in the list.
- Parameters: `audiences?: string, limit?, cursor?`
  - `audiences`: With any value, also the teams and departments that have a role in the project, if you may decide about roles.
- Answer: 200 `Page<{created_at: datetime, id: uuid, member: uuid, original_role: int, pz: {name?: string, roles: {id: uuid, key: string|null, name: {ar: string, en: string, label: string}}[], via: {id: uuid, kind: string, label: string, role: uuid}[]}, role: int}> & {audiences?: {audience: {id: uuid, kind: string, label: string, service_account: boolean}[], by: any, id: uuid, place: {project: uuid}, role: {id: uuid, key: string, name: {ar: string, en: string, label: string}}, since: datetime}[]}`

`GET /projects/{project_id}/members/{membership_id}` Reads one membership of a project.
- Needs: work:read
- `role` is 20 for a manager, 15 for an editor and 5 for a reader.
- Answer: 200 `{comment: string|null, created_at: datetime, created_by: uuid|null, id: uuid, is_active: boolean, member: Member, project: ProjectDetail, role: int, sort_order: number, updated_at: datetime, updated_by: uuid|null}`

`GET /projects/{project_id}/members/me` Reads your own membership of a project.
- Needs: work:read; also for limited tokens
- `role` is 20 for a manager, 15 for an editor and 5 for a reader.
- Answer: 200 `{comment: string|null, created_at: datetime, created_by: uuid|null, default_props: {display_filters: object, filters: object}, id: uuid, is_active: boolean, member: ActorDetail, preferences: {navigation: {default_tab: string, hide_in_more_menu: any[]}, pages: {block_display: boolean}}, project: ProjectDetail, role: int, sort_order: number, updated_at: datetime, updated_by: uuid|null}`

`GET /projects/{project_id}/work-items` Lists the work items of a project, filtered and in the order you ask for.
- Needs: work:read; also for limited tokens
- Archived work items and those that wait in the intake are not in the list.
- Parameters: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, updated_at__gt?: datetime, limit?, cursor?`
  - `exclude_meetings`: With `1`, without meetings.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `no_due_date`: With `1`, only work items without a due date.
  - `order_by`: The field to sort by, with `-` before it for the other direction. Also `customproperty_<ID of the field>`.
  - `project`: Only this project.
  - `updated_at__gt`: Only what changed after this moment.
- Answer: 200 `Page<WorkItemRow>`

`POST /projects/{project_id}/work-items` Makes a work item in a project.
- Needs: work:write; also for limited tokens
- People who cannot edit in the project and labels of other projects are left out without an error, so compare the answer. Without `assignee_ids`, the usual assignee of the project gets it. Cycles and modules have their own addresses.
- Body: `{state_id?: uuid|null, parent_id?: uuid|null, label_ids?: uuid[], assignee_ids?: uuid[], name: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none", start_date?: date|null, target_date?: date|null, sort_order?: number, external_source?: string|null, external_id?: string|null, estimate_point?: uuid|null}`
- Example: `{"name": "Order laptops", "description_html": "<p>Three for the new team.</p>", "state_id": "<ID>", "priority": "high", "assignee_ids": ["<ID>"], "label_ids": [], "start_date": "2026-05-18", "target_date": "2026-05-31"}`
- Answer: 201 `{archived_at: date|null, assignee_ids: uuid[], attachment_count: int|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], link_count: int|null, module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, sub_issues_count: int|null, target_date: date|null, updated_at: datetime, updated_by: uuid|null}`

`GET /projects/{project_id}/work-items/several` Reads several work items of a project by their IDs.
- Needs: work:read; also for limited tokens
- Parameters: `exclude_meetings?: "1", fields?: string, filters?: string, issues: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: With `1`, without meetings.
  - `fields`: Only these fields, with commas between them.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `issues`: The IDs of the work items, with commas between them.
  - `no_due_date`: With `1`, only work items without a due date.
  - `order_by`: The field to sort by, with `-` before it for the other direction. Also `customproperty_<ID of the field>`.
  - `project`: Only this project.
- Answer: 200 `Page<{archived_at: date|null, assignee_ids: uuid[], attachment_count: int, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, issue_attachments?: IssueAttachment[], issue_link?: IssueLink[], issue_reactions?: {actor: uuid, display_name: string, id: uuid, issue: uuid, reaction: string}[], issue_related?: RelatedWorkItem[], issue_relation?: RelatedWorkItem[], label_ids: uuid[], labels?: Label[], link_count: int, module_ids: uuid[], name: string, parent?: uuid|null, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state?: {color: string, group: string, id: uuid, name: string}, state_id: uuid, sub_issues_count: int, target_date: date|null, updated_at: datetime, updated_by: uuid|null}>`

`GET /projects/{project_id}/work-items/detailed` Lists the work items of a project, with their relations if you ask for them.
- Needs: work:read; also for limited tokens
- `expand=issue_relation,issue_related` adds the relations: those written at this work item, and those written at the other one.
- Parameters: `description?: "true"|"false", exclude_meetings?: "1", fields?: string, filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `description`: With `true`, also the text of each work item.
  - `exclude_meetings`: With `1`, without meetings.
  - `fields`: Only these fields, with commas between them.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `no_due_date`: With `1`, only work items without a due date.
  - `order_by`: The field to sort by, with `-` before it for the other direction. Also `customproperty_<ID of the field>`.
  - `project`: Only this project.
- Answer: 200 `Page<{archived_at: date|null, assignee_ids: uuid[], attachment_count: int, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, issue_related?: RelatedWorkItem[], issue_relation?: RelatedWorkItem[], label_ids: uuid[], link_count: int, module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, sub_issues_count: int, target_date: date|null, updated_at: datetime, updated_by: uuid|null}>`

`GET /projects/{project_id}/work-items/{work_item_id}` Reads one work item with its description.
- Needs: work:read; also for limited tokens
- Answer: 200 `{archived_at: date|null, assignee_ids: uuid[], attachment_count: int|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, is_subscribed: boolean, issue_attachments?: IssueAttachment[], issue_link?: IssueLink[], issue_reactions?: {actor: uuid, display_name: string, id: uuid, issue: uuid, reaction: string}[], issue_related?: RelatedWorkItem[], issue_relation?: RelatedWorkItem[], label_ids: uuid[], labels?: Label[], link_count: int|null, module_ids: uuid[], name: string, parent?: uuid|null, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state?: {color: string, group: string, id: uuid, name: string}, state_id: uuid, sub_issues_count: int|null, target_date: date|null, updated_at: datetime, updated_by: uuid|null}`

`PATCH /projects/{project_id}/work-items/{work_item_id}` Changes a work item, for example its state, dates, labels or the people it is assigned to.
- Needs: work:write; also for limited tokens
- People who cannot edit in the project and labels of other projects are left out without an error. A work item in the archive or in the intake answers `404`.
- Body: `{state_id?: uuid|null, parent_id?: uuid|null, label_ids?: uuid[], assignee_ids?: uuid[], name?: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none", start_date?: date|null, target_date?: date|null, sort_order?: number, external_source?: string|null, external_id?: string|null, estimate_point?: uuid|null}`
- Example: `{"state_id": "<ID>", "target_date": "2026-06-07"}`
- Answer: 204

`DELETE /projects/{project_id}/work-items/{work_item_id}` Deletes a work item.
- Needs: work:write; also for limited tokens
- Its sub-items are deleted with it, a little later.
- Answer: 204

`GET /projects/{project_id}/work-items/{work_item_id}/archive` Reads one work item that is in the archive.
- Needs: work:read; also for limited tokens
- Answer: 200 `{archived_at: date|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, is_subscribed: boolean, name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, target_date: date|null, updated_at: datetime, updated_by: uuid|null}`

`POST /projects/{project_id}/work-items/{work_item_id}/archive` Archives a work item that is completed or cancelled.
- Needs: work:write; also for limited tokens
- Answer: 200 `{archived_at: date|null}`

`DELETE /projects/{project_id}/work-items/{work_item_id}/archive` Brings a work item back from the archive.
- Needs: work:write; also for limited tokens
- Answer: 204

`GET /projects/{project_id}/archived-work-items` Lists the work items of a project that are in the archive.
- Needs: work:read; also for limited tokens
- Parameters: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, show_sub_issues?: "true"|"false", limit?, cursor?`
  - `exclude_meetings`: With `1`, without meetings.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `no_due_date`: With `1`, only work items without a due date.
  - `order_by`: The field to sort by, with `-` before it for the other direction. Also `customproperty_<ID of the field>`.
  - `project`: Only this project.
  - `show_sub_issues`: With `false`, only work items that are not below another one.
- Answer: 200 `Page<WorkItemRow>`

`GET /projects/{project_id}/deleted-work-items` Lists the IDs of the work items that were deleted or archived, so that a copy elsewhere can drop them.
- Needs: work:read; also for limited tokens
- The list holds IDs. Deleted ones leave it after about 60 days. `updated_at__gt` misses those that `delete-several` deleted, so ask without it to be sure.
- Parameters: `updated_at__gt?: datetime, limit?, cursor?`
  - `updated_at__gt`: Only what changed after this moment.
- Answer: 200 `Page<uuid>`

`POST /projects/{project_id}/work-items/archive-several` Archives several work items at once.
- Needs: work:write
- Every one has to be completed or cancelled, otherwise none is archived.
- Body: `{issue_ids: uuid[]}`
- Answer: 200 `{archived_at: date|null}`

`DELETE /projects/{project_id}/work-items/delete-several` Deletes several work items at once.
- Needs: work:write; also for limited tokens
- IDs that are not found or archived are skipped, and only `message` says how many were deleted. Sub-items stay.
- Body: `{issue_ids: uuid[]}`
- Answer: 200 `{message: string|null}`

`POST /projects/{project_id}/work-items/dates` Changes the start and due dates of several work items at once.
- Needs: work:write; also for limited tokens
- `null` does not empty a date: use `PATCH` for that. IDs that are not in the project are skipped. If one start is after its due date, nothing is saved.
- Body: `{updates: {id: uuid, start_date?: date, target_date?: date}[]}`
- Example: `{"updates": [{"id": "<ID>", "start_date": "2026-05-18", "target_date": "2026-05-31"}]}`
- Answer: 200 `{message: string|null}`

`GET /projects/{project_id}/work-items/search` Finds work items to link, by words, for example as a parent or for a cycle.
- Needs: work:read
- At most 100 work items.
- Parameters: `cycle?: "true"|"false", issue_id?: uuid, issue_relation?: "true"|"false", module?: uuid, parent?: "true"|"false", search?: string, sub_issue?: "true"|"false", target_date?: "none", workspace_search?: "true"|"false", limit?, cursor?`
  - `cycle`: With `true`, only what is in no cycle.
  - `issue_id`: The work item that is to be linked. `parent`, `sub_issue` and `issue_relation` need it.
  - `issue_relation`: With `true`, only what has no relation to `issue_id` yet.
  - `module`: Only what is not in this module.
  - `parent`: With `true`, only what can become the parent of `issue_id`.
  - `search`: The words to look for.
  - `sub_issue`: With `true`, only what can be put below `issue_id`.
  - `target_date`: With `none`, only what has no due date.
  - `workspace_search`: With `true`, in all projects.
- Answer: 200 `Page<{id: uuid, name: string, project__identifier: string, project__name: string, project_id: uuid, sequence_id: int, start_date: date|null, state__color: string, state__group: string, state__name: string}>`

`GET /projects/{project_id}/work-items/{work_item_id}/description-versions` Lists the earlier versions of the description of a work item.
- Needs: work:read; also for limited tokens
- The newest version is the text as it is now. Changes by the same person within 10 minutes are one version.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<DescriptionVersion> & {cursor: string, page_count: int}`

`GET /projects/{project_id}/work-items/{work_item_id}/description-versions/{version_id}` Reads one earlier version of the description of a work item.
- Needs: work:read; also for limited tokens
- Answer: 200 `ProjectDescriptionVersion`

`GET /projects/{project_id}/comments/{comment_id}/reactions` Lists the reactions to a comment.
- Needs: work:read; also for limited tokens
- Parameters: `search?: string, limit?, cursor?`
  - `search`: The words to look for.
- Answer: 200 `Page<Reaction>`

`POST /projects/{project_id}/comments/{comment_id}/reactions` Adds your reaction to a comment.
- Needs: work:write; also for limited tokens
- `reaction` is the emoji as a decimal number, such as `128077` for thumbs up, with `-` between several. The same reaction twice is refused.
- Body: `{reaction: string}`
- Answer: 201 `Reaction`

`DELETE /projects/{project_id}/comments/{comment_id}/reactions/{reaction_code}` Takes back your reaction to a comment.
- Needs: work:write; also for limited tokens
- Answer: 204

`GET /projects/{project_id}/states` Lists the states that the work items of a project can have.
- Needs: work:read; also for limited tokens
- `group` can also be `blocked`, for work that has started and is stuck.
- Parameters: `search?: string, limit?, cursor?`
  - `search`: The words to look for.
- Answer: 200 `Page<State>`

`POST /projects/{project_id}/states` Makes a state in a project.
- Needs: work:write
- Projects usually share a set of statuses. If you may change the set, the change reaches every project that uses it, otherwise the answer is `409` with `statuses_come_from_a_set`.
- Body: `{name: string, color: string, group?: "backlog"|"unstarted"|"started"|"completed"|"cancelled"|"triage", description?: string, sequence?: number, order?: number, name_ar?: string}`
- Example: `{"name": "In review", "group": "started", "color": "#3366FF"}`
- Answer: 200 `ProjectState`

`GET /projects/{project_id}/states/{state_id}` Reads one state of a project.
- Needs: work:read; also for limited tokens
- Answer: 200 `ProjectState`

`PATCH /projects/{project_id}/states/{state_id}` Changes a state of a project.
- Needs: work:write
- Projects usually share a set of statuses. If you may change the set, the change reaches every project that uses it, otherwise the answer is `409` with `statuses_come_from_a_set`.
- Body: `{name?: string, color?: string, group?: "backlog"|"unstarted"|"started"|"completed"|"cancelled"|"triage", description?: string, sequence?: number, order?: number, name_ar?: string}`
- Answer: 200 `ProjectState`

`DELETE /projects/{project_id}/states/{state_id}` Deletes a state that no work item has.
- Needs: work:write
- `409` with `status_in_use` comes also when a work item of another project with the same set has it. The last state of the groups `unstarted` and `completed` cannot be deleted.
- Answer: 204

`POST /projects/{project_id}/states/{state_id}/mark-default` Makes this the state that new work items get.
- Needs: work:write
- Answer: 204

`GET /projects/{project_id}/labels` Lists the labels that the work items of a project can have.
- Needs: work:read; also for limited tokens
- `from` is set for labels that come from the organization or a department. Such a label cannot be changed or deleted here: `409` with `label_comes_from_above`.
- Parameters: `search?: string, limit?, cursor?`
  - `search`: The words to look for.
- Answer: 200 `Page<ProjectLabel>`

`POST /projects/{project_id}/labels` Makes a label in a project.
- Needs: work:write; also for limited tokens
- Body: `{parent?: uuid|null, name: string, color?: string, sort_order?: number, name_ar?: string}`
- Example: `{"name": "Print", "color": "#3366FF"}`
- Answer: 201 `ProjectLabel`

`PATCH /projects/{project_id}/labels/{label_id}` Changes a label of a project.
- Needs: work:write; also for limited tokens
- Body: `{parent?: uuid|null, name?: string, color?: string, sort_order?: number, name_ar?: string}`
- Answer: 200 `ProjectLabel`

`DELETE /projects/{project_id}/labels/{label_id}` Deletes a label of a project.
- Needs: work:write; also for limited tokens
- Answer: 204

`GET /projects/{project_id}/estimates` Lists the estimate scales of a project with their points.
- Needs: work:read; also for limited tokens
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Estimate>`

`POST /projects/{project_id}/estimates` Makes an estimate scale with its points.
- Needs: work:write
- The project uses the scale only after `PATCH /projects/{project_id}` with `estimate`. With the type `points`, every `value` has to be a number. `value` has up to 20 letters, and `key` is the order.
- Body: `{estimate: {name?: string, type?: "categories"|"points"|"time"}, estimate_points: {id?: uuid, key: int, value: string}[]}`
- Example: `{"estimate": {"name": "Points", "type": "points"}, "estimate_points": [{"key": 1, "value": "1"}, {"key": 2, "value": "3"}]}`
- Answer: 200 `Estimate`

`GET /projects/{project_id}/estimates/{estimate_id}` Reads one estimate scale with its points.
- Needs: work:read; also for limited tokens
- Answer: 200 `Estimate`

`PATCH /projects/{project_id}/estimates/{estimate_id}` Changes an estimate scale and its points.
- Needs: work:write
- `estimate_points` changes points that exist, found by `id`. It neither adds nor deletes any.
- Body: `{estimate?: {name?: string, type?: "categories"|"points"|"time"}, estimate_points: {id?: uuid, key: int, value: string}[]}`
- Answer: 200 `Estimate`

`DELETE /projects/{project_id}/estimates/{estimate_id}` Deletes an estimate scale.
- Needs: work:write
- Answer: 204

`POST /projects/{project_id}/estimates/{estimate_id}/points` Adds a point to an estimate scale.
- Needs: work:write
- Body: `{key: int, value: string}`
- Answer: 200 `Point`

`PATCH /projects/{project_id}/estimates/{estimate_id}/points/{point_id}` Changes a point of an estimate scale.
- Needs: work:write
- Body: `{key?: int, description?: string, value?: string}`
- Answer: 200 `Point`

`DELETE /projects/{project_id}/estimates/{estimate_id}/points/{point_id}` Deletes a point of an estimate scale, and may give its work items another one.
- Needs: work:write
- `new_estimate_id` is the ID of another point, not of a scale. Without it the work items lose their estimate.
- Body: `{new_estimate_id?: uuid}`
- Answer: 200 `Page<Point>`

`GET /projects/{project_id}/views` Lists the saved views of a project.
- Needs: work:read; also for limited tokens
- Parameters: `fields?: string, limit?, cursor?`
  - `fields`: Only these fields, with commas between them.
- Answer: 200 `Page<View>`

`POST /projects/{project_id}/views` Saves a view in a project.
- Needs: work:write
- A new view is private. `pz: {"sharing": "everyone"}` shares it, or `pz: {"sharing": "audience", "audience": [...]}` with chosen people, teams and departments.
- Body: `OrganizationViewBody`
- Example: `{"name": "Urgent work", "rich_filters": {"priority__in": "urgent,high"}}`
- Answer: 201 `View`

`GET /projects/{project_id}/views/{view_id}` Reads one saved view of a project.
- Needs: work:read; also for limited tokens
- Answer: 200 `View`

`PUT /projects/{project_id}/views/{view_id}` Replaces a saved view of a project.
- Needs: work:write
- Only `name` is required. What is left out stays as it is.
- Body: `OrganizationViewBody`
- Answer: 200 `View`

`PATCH /projects/{project_id}/views/{view_id}` Changes a saved view of a project.
- Needs: work:write
- Only the owner can change whom it is shared with. A locked view cannot be changed.
- Body: `OrganizationViewBody2`
- Answer: 200 `View`

`DELETE /projects/{project_id}/views/{view_id}` Deletes a saved view of a project.
- Needs: work:write
- Answer: 204

`GET /projects/{project_id}/cycles` Lists the cycles of a project with their progress.
- Needs: work:read; also for limited tokens
- `status` is `CURRENT`, `UPCOMING`, `COMPLETED`, or `DRAFT` for one without dates.
- Parameters: `cycle_view?: "all"|"current", search?: string, limit?, cursor?`
  - `cycle_view`: With `current`, only the cycle that is running.
  - `search`: The words to look for.
- Answer: 200 `Page<{assignee_ids: uuid[], cancelled_issues: int, completed_issues: int, created_by: uuid|null, description: string, end_date: datetime, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, status: string, total_issues: int, version: int}>`

`POST /projects/{project_id}/cycles` Makes a cycle in a project.
- Needs: work:write; also for limited tokens
- Send both `start_date` and `end_date` or neither. Dates that overlap another cycle are not refused, so ask `date-check` first. A list has no cycles: `409` with `list_has_no_cycles_or_modules`.
- Body: `{name: string, description?: string, start_date?: datetime|null, end_date?: datetime|null, sort_order?: number, external_source?: string|null, external_id?: string|null, progress_snapshot?: any, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, timezone?: string, version?: int}`
- Example: `{"name": "Sprint 12", "start_date": "2026-05-04", "end_date": "2026-05-15"}`
- Answer: 201 `Cycle`

`POST /projects/{project_id}/cycles/date-check` Says whether dates overlap with another cycle of the project.
- Needs: work:read; also for limited tokens
- `status` is true when the dates are free. Send `cycle_id` to leave out the cycle that you change.
- Body: `{start_date: date, end_date: date, cycle_id?: uuid}`
- Answer: 200 `{status: boolean}`

`GET /projects/{project_id}/cycles/{cycle_id}` Reads one cycle with its progress.
- Needs: work:read; also for limited tokens
- Answer: 200 `{assignee_ids: uuid[], completed_issues: int, created_by: uuid|null, description: string, end_date: datetime, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, status: string, sub_issues: int, total_issues: int, version: int}`

`PATCH /projects/{project_id}/cycles/{cycle_id}` Changes the name, the dates or the description of a cycle.
- Needs: work:write; also for limited tokens
- Of a cycle that has ended, only `sort_order` can be changed. Send both dates together.
- Body: `{name?: string, description?: string, start_date?: datetime|null, end_date?: datetime|null, sort_order?: number, external_source?: string|null, external_id?: string|null, progress_snapshot?: any, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, timezone?: string, version?: int}`
- Answer: 200 `Cycle`

`DELETE /projects/{project_id}/cycles/{cycle_id}` Deletes a cycle and keeps its work items.
- Needs: work:write; also for limited tokens
- Answer: 204

`GET /projects/{project_id}/cycles/{cycle_id}/analytics` Reads how the work of a cycle is spread over people and labels, and how it went day by day.
- Needs: work:read; also for limited tokens
- The cycle needs both dates. `type=points` counts estimate points and needs a scale of the type `points`.
- Parameters: `type?: "issues"|"points"`
  - `type`: What to count.
- Answer: 200 `{assignees: {assignee_id: uuid|null, avatar_url: string|null, completed_issues: int, display_name: string|null, pending_issues: int, total_issues: int}[], completion_chart: {[key]: int|null}, labels: ProjectLabel2[]}`

`GET /projects/{project_id}/cycles/{cycle_id}/progress` Counts the work items of a cycle by state.
- Needs: work:read; also for limited tokens
- Answer: 200 `{backlog_estimate_points: int, backlog_issues: int, cancelled_estimate_points: int, cancelled_issues: int, completed_estimate_points: int, completed_issues: int, started_estimate_points: int, started_issues: int, total_estimate_points: number, total_issues: int, unstarted_estimate_points: int, unstarted_issues: int}`

`POST /projects/{project_id}/cycles/{cycle_id}/archive` Archives a cycle that has ended.
- Needs: work:write
- Answer: 200 `{archived_at: datetime|null}`

`DELETE /projects/{project_id}/cycles/{cycle_id}/archive` Brings a cycle back from the archive.
- Needs: work:write
- Answer: 204

`GET /projects/{project_id}/cycles/{cycle_id}/work-items` Lists the work items of a cycle.
- Needs: work:read; also for limited tokens
- Parameters: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: With `1`, without meetings.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `no_due_date`: With `1`, only work items without a due date.
  - `order_by`: The field to sort by, with `-` before it for the other direction. Also `customproperty_<ID of the field>`.
  - `project`: Only this project.
- Answer: 200 `Page<WorkItemRow>`

`POST /projects/{project_id}/cycles/{cycle_id}/work-items` Adds work items to a cycle.
- Needs: work:write; also for limited tokens
- A work item is in one cycle at a time, so one from another cycle is moved. A cycle that has ended takes none. If one of `issues` is in this cycle already, the whole call answers `400`.
- Body: `{issues: uuid[]}`
- Example: `{"issues": ["<ID>"]}`
- Answer: 201 `{message: string|null}`

`DELETE /projects/{project_id}/cycles/{cycle_id}/work-items/{work_item_id}` Takes a work item out of a cycle.
- Needs: work:write; also for limited tokens
- Answer: 204

`POST /projects/{project_id}/cycles/{cycle_id}/transfer` Moves the unfinished work items of a cycle to another cycle that has not ended.
- Needs: work:write; also for limited tokens
- `new_cycle_id` is the target. The numbers of the old cycle stay as they were at that moment.
- Body: `{new_cycle_id: uuid}`
- Answer: 200 `{message: string|null}`

`GET /projects/{project_id}/archived-cycles` Lists the cycles of a project that are in the archive.
- Needs: work:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{archived_at: datetime|null, assignee_ids: uuid[], backlog_issues: int, cancelled_issues: int, completed_issues: int, description: string, end_date: datetime, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, started_issues: int, status: string, total_issues: int, unstarted_issues: int}>`

`GET /projects/{project_id}/archived-cycles/{cycle_id}` Reads one cycle that is in the archive.
- Needs: work:read
- Answer: 200 `{archived_at: datetime|null, assignee_ids: uuid[], backlog_issues: int, cancelled_issues: int, completed_estimate_points: number, completed_issues: int, created_by: uuid|null, description: string, distribution: {assignees: Assignee[], completion_chart: {[key]: int|null}, labels: ProjectLabel2[]}, end_date: datetime, estimate_distribution: {}, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, started_issues: int, status: string, sub_issues: int, total_estimate_points: number, total_issues: int, unstarted_issues: int}`

`GET /projects/{project_id}/modules` Lists the modules of a project with their progress.
- Needs: work:read; also for limited tokens
- Parameters: `fields?: string, limit?, cursor?`
  - `fields`: Only these fields, with commas between them.
- Answer: 200 `Page<Module>`

`POST /projects/{project_id}/modules` Makes a module in a project.
- Needs: work:write; also for limited tokens
- The name has to be the only one of its kind in the project. A list has no modules: `409` with `list_has_no_cycles_or_modules`.
- Body: `{lead_id?: uuid|null, member_ids?: uuid[], name: string, description?: string, description_html?: any, start_date?: date|null, target_date?: date|null, status?: "backlog"|"planned"|"in-progress"|"paused"|"completed"|"cancelled", sort_order?: number, external_source?: string|null, external_id?: string|null, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, lead?: uuid|null}`
- Example: `{"name": "Print", "start_date": "2026-05-04", "target_date": "2026-06-30", "member_ids": ["<ID>"]}`
- Answer: 201 `Module`

`GET /projects/{project_id}/modules/{module_id}` Reads one module with its links and progress.
- Needs: work:read; also for limited tokens
- Answer: 200 `ProjectModule`

`PATCH /projects/{project_id}/modules/{module_id}` Changes a module, for example its dates, lead or status.
- Needs: work:write; also for limited tokens
- `member_ids` replaces the whole list.
- Body: `{lead_id?: uuid|null, member_ids?: uuid[], name?: string, description?: string, description_html?: any, start_date?: date|null, target_date?: date|null, status?: "backlog"|"planned"|"in-progress"|"paused"|"completed"|"cancelled", sort_order?: number, external_source?: string|null, external_id?: string|null, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, lead?: uuid|null}`
- Answer: 200 `Module`

`DELETE /projects/{project_id}/modules/{module_id}` Deletes a module and keeps its work items.
- Needs: work:write; also for limited tokens
- Answer: 204

`POST /projects/{project_id}/modules/{module_id}/archive` Archives a module that is completed or cancelled.
- Needs: work:write
- Answer: 200 `{archived_at: datetime|null}`

`DELETE /projects/{project_id}/modules/{module_id}/archive` Brings a module back from the archive.
- Needs: work:write
- Answer: 204

`GET /projects/{project_id}/modules/{module_id}/work-items` Lists the work items of a module.
- Needs: work:read; also for limited tokens
- Parameters: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: With `1`, without meetings.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `no_due_date`: With `1`, only work items without a due date.
  - `order_by`: The field to sort by, with `-` before it for the other direction. Also `customproperty_<ID of the field>`.
  - `project`: Only this project.
- Answer: 200 `Page<WorkItemRow>`

`POST /projects/{project_id}/modules/{module_id}/work-items` Adds work items to a module.
- Needs: work:write; also for limited tokens
- Body: `{issues: uuid[]}`
- Example: `{"issues": ["<ID>"]}`
- Answer: 201 `{message: string|null}`

`DELETE /projects/{project_id}/modules/{module_id}/work-items/{work_item_id}` Takes a work item out of a module.
- Needs: work:write; also for limited tokens
- Answer: 204

`POST /projects/{project_id}/modules/{module_id}/links` Adds a link to a module.
- Needs: work:write; also for limited tokens
- Body: `{title?: string|null, url: url}`
- Answer: 201 `LinkModule`

`PATCH /projects/{project_id}/modules/{module_id}/links/{link_id}` Changes a link of a module.
- Needs: work:write; also for limited tokens
- Always send `url`, also when only `title` changes.
- Body: `{title?: string|null, url?: url}`
- Answer: 200 `LinkModule`

`DELETE /projects/{project_id}/modules/{module_id}/links/{link_id}` Deletes a link of a module.
- Needs: work:write; also for limited tokens
- Answer: 204

`GET /projects/{project_id}/archived-modules` Lists the modules of a project that are in the archive.
- Needs: work:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{archived_at: datetime|null, backlog_issues: int, cancelled_issues: int, completed_issues: int, created_at: datetime, description: string, description_html: string|null, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, lead_id: uuid|null, member_ids: uuid[], name: string, project_id: uuid, sort_order: number, start_date: date|null, started_issues: int, status: string, target_date: date|null, total_issues: int, unstarted_issues: int, updated_at: datetime}>`

`GET /projects/{project_id}/archived-modules/{module_id}` Reads one module that is in the archive.
- Needs: work:read
- Answer: 200 `ProjectModule`

`GET /projects/{project_id}/intake` Lists the work items in the intake of a project that wait to be accepted.
- Needs: work:read
- A project without an intake answers `404`. `PATCH /projects/{project_id}` with `inbox_view: true` turns it on.
- Parameters: `exclude_meetings?: "1", no_due_date?: "1", order_by?: string, project?: uuid, status?: string, limit?, cursor?`
  - `exclude_meetings`: With `1`, without meetings.
  - `no_due_date`: With `1`, only work items without a due date.
  - `order_by`: The field to sort by, such as `issue__created_at`, with `-` before it for the other direction.
  - `project`: Only this project.
  - `status`: Only these: `-2` waits, `-1` declined, `0` snoozed, `1` accepted, `2` a duplicate, with commas between them. Without it, only what waits.
- Answer: 200 `Page<{created_by: uuid|null, duplicate_to: uuid|null, id: uuid, issue: {created_at: datetime, created_by: uuid|null, id: uuid, label_ids: uuid[], name: string, priority: string, project_id: uuid, sequence_id: int}, snoozed_till: datetime|null, source: string, status: int}>`

`POST /projects/{project_id}/intake` Adds a work item to the intake of a project.
- Needs: work:write
- The fields of the work item go inside `issue`. The project needs `inbox_view: true`.
- Body: `{issue: {name: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none"}}`
- Example: `{"issue": {"name": "New logo", "description_html": "<p>For the fair.</p>", "priority": "low"}}`
- Answer: 200 `Intake`

`GET /projects/{project_id}/intake/{work_item_id}` Reads one work item in the intake.
- Needs: work:read
- Answer: 200 `Intake`

`PATCH /projects/{project_id}/intake/{work_item_id}` Accepts, declines, snoozes or changes a work item in the intake.
- Needs: work:write
- `status` 1 accepts, -1 declines, 0 snoozes until `snoozed_till`, 2 marks a duplicate of `duplicate_to`. Only a manager decides: from others, `status` is ignored without an error. Changes of the work item go inside `issue`.
- Body: `{status?: -2|-1|0|1|2, snoozed_till?: datetime|null, duplicate_to?: uuid|null, issue?: {name?: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none"}}`
- Example: `{"status": 1}`
- Answer: 200 `Intake`

`DELETE /projects/{project_id}/intake/{work_item_id}` Deletes a work item from the intake.
- Needs: work:write
- The work item is deleted too, except an accepted one, which stays in the project.
- Answer: 204

`GET /projects/{project_id}/intake/state` Reads the state that work items have while they wait in the intake.
- Needs: work:read; also for limited tokens
- Answer: 200 `ProjectState`

`GET /projects/{project_id}/intake/{work_item_id}/description-versions` Lists the earlier versions of the description of a work item in the intake.
- Needs: work:read
- The newest version is the text as it is now. Changes by the same person within 10 minutes are one version.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<DescriptionVersion> & {cursor: string, page_count: int}`

`GET /projects/{project_id}/intake/{work_item_id}/description-versions/{version_id}` Reads one earlier version of the description of a work item in the intake.
- Needs: work:read
- Answer: 200 `ProjectDescriptionVersion`

`GET /projects/{project_id}/analytics` Reads the totals of the work items of a project.
- Needs: work:read
- Parameters: `cycle_id?: uuid, date_filter?: string, module_id?: uuid, project_ids?: string`
  - `cycle_id`: Only the work items of this cycle.
  - `date_filter`: The period, such as `yesterday`, `last_7_days` or `last_30_days`.
  - `module_id`: Only the work items of this module.
  - `project_ids`: Only these projects: IDs with commas between them.
- Answer: 200 `{backlog_work_items: {count: int}, completed_work_items: {count: int}, started_work_items: {count: int}, total_work_items: {count: int}, un_started_work_items: {count: int}}`

`GET /projects/{project_id}/analytics/stats` Reads the numbers of each person in a project for a table.
- Needs: work:read
- A work item with several people counts for each of them, and `assignee_id: null` is work without a person.
- Parameters: `cycle_id?: uuid, date_filter?: string, module_id?: uuid, project_ids?: string, type?: "work-items", limit?, cursor?`
  - `cycle_id`: Only the work items of this cycle.
  - `date_filter`: The period, such as `yesterday`, `last_7_days` or `last_30_days`.
  - `module_id`: Only the work items of this module.
  - `project_ids`: Only these projects: IDs with commas between them.
  - `type`: Which numbers.
- Answer: 200 `Page<{assignee_id: uuid|null, avatar_url: string|null, backlog_work_items: int, cancelled_work_items: int, completed_work_items: int, display_name: string|null, started_work_items: int, un_started_work_items: int}>`

`GET /projects/{project_id}/analytics/charts` Reads the points of a chart about a project.
- Needs: work:read
- `type` is required. `cycle_id` or `module_id` narrows it and counts by day.
- Parameters: `cycle_id?: uuid, date_filter?: string, group_by?: "STATES"|"STATE_GROUPS"|"LABELS"|"ASSIGNEES"|"ESTIMATE_POINTS"|"CYCLES"|"MODULES"|"PRIORITY"|"START_DATE"|"TARGET_DATE"|"CREATED_AT"|"COMPLETED_AT"|"CREATED_BY", module_id?: uuid, project_ids?: string, type?: "work-items"|"custom-work-items", x_axis?: "STATES"|"STATE_GROUPS"|"LABELS"|"ASSIGNEES"|"ESTIMATE_POINTS"|"CYCLES"|"MODULES"|"PRIORITY"|"START_DATE"|"TARGET_DATE"|"CREATED_AT"|"COMPLETED_AT"|"CREATED_BY"`
  - `cycle_id`: Only the work items of this cycle.
  - `date_filter`: The period, such as `yesterday`, `last_7_days` or `last_30_days`.
  - `group_by`: With the type `custom-work-items`, how each point is split.
  - `module_id`: Only the work items of this module.
  - `project_ids`: Only these projects: IDs with commas between them.
  - `type`: Which numbers.
  - `x_axis`: With the type `custom-work-items`, what the points of the chart stand for.
- Answer: 200 `{data: Data[], schema: object}`

`GET /projects/{project_id}/work-items/{work_item_id}/history` Lists the comments and changes of a work item, oldest first.
- Needs: work:read; also for limited tokens
- Parameters: `activity_type?: "issue-property"|"issue-comment", created_at__gt?: datetime, limit?, cursor?`
  - `activity_type`: Only changes or only comments.
  - `created_at__gt`: Only what was made after this moment.
- Answer: 200 `Page<{access?: string, actor: uuid, actor_detail: ActorDetail, attachments: any[], comment?: string|null, comment_html?: string, comment_reactions?: Reaction[], created_at: datetime, created_by: uuid|null, description?: uuid, edited_at?: datetime|null, epoch?: number, external_id?: string|null, external_source?: string|null, field?: string|null, id: uuid, issue: uuid, issue_comment?: any, issue_detail: WorkItemDetail, new_identifier?: uuid|null, new_value?: string|null, old_identifier?: uuid|null, old_value?: string|null, parent?: uuid|null, project: uuid, project_detail: ProjectDetail, source_data?: any, updated_at: datetime, updated_by: uuid|null, verb?: string}>`

`GET /projects/{project_id}/work-items/{work_item_id}/meta` Reads the number of a work item and the identifier of its project.
- Needs: work:read; also for limited tokens
- Answer: 200 `{project_identifier: string, sequence_id: int}`

`POST /projects/{project_id}/work-items/{work_item_id}/comments` Adds a comment to a work item.
- Needs: work:write; also for limited tokens
- Body: `{comment_html?: string, external_source?: string|null, external_id?: string|null}`
- Example: `{"comment_html": "<p>Ordered.</p>"}`
- Answer: 201 `Comment`

`PATCH /projects/{project_id}/work-items/{work_item_id}/comments/{comment_id}` Changes a comment on a work item.
- Needs: work:write; also for limited tokens
- Body: `{comment_html?: string, external_source?: string|null, external_id?: string|null}`
- Answer: 200 `Comment`

`DELETE /projects/{project_id}/work-items/{work_item_id}/comments/{comment_id}` Deletes a comment on a work item.
- Needs: work:write; also for limited tokens
- Answer: 204

`GET /projects/{project_id}/work-items/{work_item_id}/links` Lists the links of a work item.
- Needs: work:read; also for limited tokens
- Parameters: `search?: string, limit?, cursor?`
  - `search`: The words to look for.
- Answer: 200 `Page<Link>`

`POST /projects/{project_id}/work-items/{work_item_id}/links` Adds a link to a work item.
- Needs: work:write; also for limited tokens
- The same `url` twice on one work item is refused.
- Body: `{title?: string|null, url: string}`
- Example: `{"url": "https://example.com/offer", "title": "The offer"}`
- Answer: 201 `Link`

`PATCH /projects/{project_id}/work-items/{work_item_id}/links/{link_id}` Changes a link of a work item.
- Needs: work:write; also for limited tokens
- Body: `{title?: string|null, url?: string}`
- Answer: 200 `Link`

`DELETE /projects/{project_id}/work-items/{work_item_id}/links/{link_id}` Deletes a link of a work item.
- Needs: work:write; also for limited tokens
- Answer: 204

`GET /projects/{project_id}/work-items/{work_item_id}/relations` Lists what a work item blocks, waits for, repeats or relates to.
- Needs: work:read; also for limited tokens
- The answer has one list for each kind. `blocked_by` holds those that this work item waits for.
- Answer: 200 `{blocked_by: ProjectRelatedWorkItem[], blocking: ProjectRelatedWorkItem[], duplicate: ProjectRelatedWorkItem[], finish_after: ProjectRelatedWorkItem[], finish_before: ProjectRelatedWorkItem[], relates_to: ProjectRelatedWorkItem[], start_after: ProjectRelatedWorkItem[], start_before: ProjectRelatedWorkItem[]}`

`POST /projects/{project_id}/work-items/{work_item_id}/relations` Relates a work item to others, for example as blocked by them.
- Needs: work:write; also for limited tokens
- `relation_type` is seen from the work item in the address: `blocked_by` means that it waits for those in `issues`. They may be in other projects. If two work items are related in this direction already, the new relation is skipped without an error, also when its kind differs.
- Body: `{relation_type: "blocking"|"blocked_by"|"relates_to"|"duplicate"|"start_before"|"start_after"|"finish_before"|"finish_after"|"implements"|"implemented_by", issues: uuid[]}`
- Example: `{"relation_type": "blocked_by", "issues": ["<ID>"]}`
- Answer: 201 `Page<RelatedWorkItem>`

`POST /projects/{project_id}/work-items/{work_item_id}/relations/remove` Takes away the relation between two work items.
- Needs: work:write; also for limited tokens
- `related_issue` is the ID of the other work item, not of the relation.
- Body: `{related_issue: uuid}`
- Answer: 204

`GET /projects/{project_id}/work-items/{work_item_id}/sub-items` Lists the work items below a work item.
- Needs: work:read; also for limited tokens
- All of them stand in `sub_issues`, without pages, and their IDs by group of state in `state_distribution`. Sub-items in other projects are left out.
- Parameters: `order_by?: string`
  - `order_by`: The field to sort by, with `-` before it for the other direction.
- Answer: 200 `{state_distribution: {started?: uuid[], unstarted?: uuid[]}, sub_issues: {archived_at: date|null, assignee_ids: uuid[], attachment_count: int, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], link_count: int, module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_group: string, state_id: uuid, sub_issues_count: int, target_date: date|null, updated_at: datetime, updated_by: uuid|null}[]}`

`POST /projects/{project_id}/work-items/{work_item_id}/sub-items` Puts existing work items below a work item.
- Needs: work:write; also for limited tokens
- Adds to those that are there, and takes each one from the parent it had. IDs of other projects are skipped without an error. To take one out, `PATCH` it with `parent_id: null`.
- Body: `{sub_issue_ids: uuid[]}`
- Example: `{"sub_issue_ids": ["<ID>"]}`
- Answer: 200 `{state_distribution: {unstarted?: uuid[]}, sub_issues: {archived_at: date|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, estimate_point: uuid|null, id: uuid, name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, target_date: date|null, updated_at: datetime, updated_by: uuid|null}[]}`

`POST /projects/{project_id}/work-items/{work_item_id}/modules` Adds a work item to modules and takes it out of others.
- Needs: work:write; also for limited tokens
- `modules` only adds, and what should go stands in `removed_modules`. Modules in neither list stay.
- Body: `{modules?: uuid[], removed_modules?: uuid[]}`
- Answer: 201 `{message: string|null}`

`GET /projects/{project_id}/work-items/{work_item_id}/reactions` Lists the reactions to a work item.
- Needs: work:read; also for limited tokens
- Parameters: `search?: string, limit?, cursor?`
  - `search`: The words to look for.
- Answer: 200 `Page<ProjectReaction>`

`POST /projects/{project_id}/work-items/{work_item_id}/reactions` Adds your reaction to a work item.
- Needs: work:write; also for limited tokens
- `reaction` is the emoji as a decimal number, such as `128077` for thumbs up, with `-` between several. The same reaction twice is refused.
- Body: `{reaction: string, created_by?: uuid|null, updated_by?: uuid|null}`
- Example: `{"reaction": "128077"}`
- Answer: 201 `ProjectReaction`

`DELETE /projects/{project_id}/work-items/{work_item_id}/reactions/{reaction_code}` Takes back your reaction to a work item.
- Needs: work:write; also for limited tokens
- Answer: 204

`GET /projects/{project_id}/work-items/{work_item_id}/subscribe` Says whether you follow a work item.
- Needs: work:read; also for limited tokens
- Answer: 200 `{subscribed: boolean}`

`POST /projects/{project_id}/work-items/{work_item_id}/subscribe` Follows a work item, so that you get its notices.
- Needs: work:write; also for limited tokens
- Answers `400` when you follow it already.
- Answer: 201 `{created_at: datetime, created_by: uuid|null, id: uuid, issue: uuid, project: uuid, subscriber: uuid, updated_at: datetime, updated_by: uuid|null}`

`DELETE /projects/{project_id}/work-items/{work_item_id}/subscribe` Stops following a work item.
- Needs: work:write; also for limited tokens
- Answers `404` when you do not follow it.
- Answer: 204

`GET /tree` Reads the tree of departments, folders, projects, lists and request types that you can open.
- Needs: work:read; also for limited tokens
- What belongs to no department stands in `projects`, folders too. Archived projects are left out, and types of requests come only with a token for the area `requests` that is not limited to places.
- Answer: 200 `{can: string[], departments: {can: string[], children: {can: string[], category?: string, children?: {can: string[], category?: string, code?: string, id: uuid, kind: string, label: string, logo_props: object}[], code?: string, id: uuid, kind: string, label: string, logo_props?: object}[], code: string, id: uuid, label: string, requests: {open: int}|null}[], projects: {can: string[], children?: {can: string[], id: uuid, kind: string, label: string, logo_props: object}[], code?: string, id: uuid, kind: string, label: string, logo_props?: object}[]}`

`GET /views` Lists the saved views that you can open, of single projects and of the whole organization.
- Needs: work:read
- `project_id` is null for a view of the whole organization.
- Parameters: `project?: uuid, q?: string, tab?: "all"|"mine"|"shared"|"favorites", limit?, cursor?`
  - `project`: Only this project.
  - `q`: Words that the name has.
  - `tab`: Which ones.
- Answer: 200 `Page<{id: uuid, is_favorite: boolean, is_mine: boolean, layout: string, name: string, name_ar: string, project_id: uuid|null, projects: {id: uuid, label: string}[]}>`

`POST /timeline` Reads how work items wait for each other, or changes that and moves their dates, depending on `action`.
- Needs: work:write
- `read` takes up to 1,000 `ids` and gives `edges`, `writable` and `milestones`. `link` and `unlink` take `from`, `to`, `type` (`FS`, `SS`, `FF` or `SF`) and `delay` in days. `preview` and `move` take `id`, `start_date`, `target_date` and in `previous` both dates as they are now, otherwise the answer is `409` with `stale`. To move the work items that follow too, send the `cascade` of the preview with `move`. A token that may only read uses `GET /projects/{project_id}/work-items/{work_item_id}/relations`.
- Body: `{action: "read"|"link"|"unlink"|"preview"|"move", ids?: uuid[], from?: uuid, to?: uuid, type?: "FS"|"SS"|"FF"|"SF", delay?: int, id?: uuid, start_date?: date|null, target_date?: date|null, previous?: {start_date: date|null, target_date: date|null}, cascade?: string}`
- Example: `{"action": "move", "id": "<ID>", "start_date": "2026-05-18", "target_date": "2026-05-31", "previous": {"start_date": "2026-05-11", "target_date": "2026-05-24"}}`
- Answer: 200 `{cascade?: string|null, changes?: {id: uuid, name: string, start_date: date|null, target_date: date|null}[], edge?: {delay: int, from: uuid, to: uuid, type: string}, edges?: {delay: int, from: uuid, to: uuid, type: string}[], visible?: uuid[], writable?: uuid[]}`

`POST /folders` Makes a folder at the top of the tree, outside the departments.
- Needs: work:write
- Send `{"name": {"en": "...", "ar": "..."}}`; one language is enough. A name that is taken beside it answers `409` with `name_taken`.
- Body: `{name: {en?: string, ar?: string}}`
- Example: `{"name": {"en": "Campaigns", "ar": "الحملات"}}`
- Answer: 201 `{id: uuid, name: {ar: string, en: string, label: string}}`

`GET /folders/{folder_id}` Reads the names of a folder in both languages.
- Needs: work:read
- Answer: 200 `{id: uuid, name: {ar: string, en: string, label: string}}`

`PATCH /folders/{folder_id}` Changes the names of a folder.
- Needs: work:write
- Send both languages in `name`: one that is left out becomes empty.
- Body: `{name: {en?: string, ar?: string}}`
- Answer: 200 `{id: uuid, name: {ar: string, en: string, label: string}}`

`DELETE /folders/{folder_id}` Deletes a folder.
- Needs: work:write
- Only an empty folder can be deleted, otherwise the answer is `409` with `folder_not_empty`. It may hold things that you cannot see.
- Answer: 204

`POST /departments/{department_id}/folders` Makes a folder in a department.
- Needs: work:write
- Send `{"name": {"en": "...", "ar": "..."}}`; one language is enough. A name that is taken beside it answers `409` with `name_taken`.
- Body: `{name: {en?: string, ar?: string}}`
- Answer: 201 `{id: uuid, name: {ar: string, en: string, label: string}}`

`PUT /projects/{project_id}/kind` Turns a list into a project, or a project into a list.
- Needs: work:write
- `kind` is `project` or `list`. A project with cycles or modules, archived ones too, cannot become a list: `409` with `has_cycles_or_modules`.
- Body: `{kind: "project"|"list"}`
- Answer: 200 `{kind: string}`

`PUT /projects/{project_id}/health` Says how a project is doing, with a note.
- Needs: work:write
- `status` is `on_track`, `at_risk` or `late`, with a `reason` of up to 500 letters. `null` takes it back, so that the suggested status counts again.
- Body: `{status: "on_track"|"at_risk"|"late"|null, reason?: string}`
- Example: `{"status": "at_risk", "reason": "The pictures are late."}`
- Answer: 200 `ProjectRow`

`GET /projects/{project_id}/status-set` Reads which set of statuses a project uses.
- Needs: work:read
- Answer: 200 `{can: string[], set: StatusSet}`

`PUT /projects/{project_id}/status-set` Gives a project another set of statuses and moves its work items to them.
- Needs: work:write
- Send `set`, the `token` of the preview and a `map` from every old status ID to a new one. `409` with `preview_changed` brings a new preview. Afterwards all states of the project have new IDs.
- Body: `{set: uuid, token: string, map: {[key]: uuid}}`
- Answer: 200 `{can: string[], set: StatusSet}`

`GET /projects/{project_id}/status-set/preview` Shows what another set of statuses would change in a project.
- Needs: work:read
- The answer has the `token` and the `map` for the change. Where `to` is null, choose the new status.
- Parameters: `set: uuid`
  - `set`: The set of statuses to look at.
- Answer: 200 `{map: {from: {group: string, id: uuid, label: string}, items: int, to: {group: string, id: uuid, label: string}|null}[], token: string}`

`GET /projects/{project_id}/task-types` Lists the types of work items in a project.
- Needs: work:read; also for limited tokens
- Types that were switched off are in it with `is_active: false`. The plain “Task” is not in it: such work items have the type null.
- Parameters: `template?: "1", limit?, cursor?`
  - `template`: With `1`, the types that a template for this project can use.
- Answer: 200 `Page<TaskType> & {can_manage: boolean}`

`POST /projects/{project_id}/task-types` Makes a type of work items in a project.
- Needs: work:write
- `name_en`, `name_ar` and `is_milestone` have to be sent, and one of the names may be empty text. `color` looks like `#3366FF`.
- Body: `{name_en: string, name_ar: string, is_milestone: boolean, color?: string, is_active?: boolean}`
- Example: `{"name_en": "Order", "name_ar": "طلب شراء", "is_milestone": false, "color": "#3366FF"}`
- Answer: 201 `TaskType`

`PUT /projects/{project_id}/task-types` Changes the order in which the types of a project are offered.
- Needs: work:write
- `order` holds the IDs of all types of the project, also of those that are switched off. Otherwise the answer is `409` with `order_changed`.
- Body: `{order: uuid[]}`
- Answer: 200 `Page<TaskType> & {can_manage: boolean}`

`PUT /projects/{project_id}/task-types/{task_type_id}` Changes a type of work items.
- Needs: work:write
- Always send `name_en`, `name_ar` and `is_milestone`. `color` and `is_active` stay when left out. A type is not deleted but switched off with `is_active: false`.
- Body: `{name_en: string, name_ar: string, is_milestone: boolean, color?: string, is_active?: boolean}`
- Answer: 200 `TaskType`

`GET /projects/{project_id}/work-items/{work_item_id}/task-type` Reads the type of a work item.
- Needs: work:read; also for limited tokens
- Answer: 200 `{applicable: boolean, can_edit: boolean, type_id: uuid|null}`

`PUT /projects/{project_id}/work-items/{work_item_id}/task-type` Gives a work item another type.
- Needs: work:write; also for limited tokens
- `type_id: null` is the plain task. A type that is switched off cannot be given, and a meeting has no type.
- Body: `{type_id: uuid|null}`
- Answer: 200 `{applicable: boolean, can_edit: boolean, type_id: uuid|null}`

`GET /projects/overview` Lists the projects that you can open with their health, progress, dates and budget.
- Needs: work:read
- Lists and archived projects are not in it. `money` comes only with a token for the area `time`, and `clients` only with the area `clients`. Cancelled work items count neither in `done` nor in `total`. Your saved views stand in `views`.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<ProjectRow> & {views: {id: uuid, name: string, query: string}[]}`

`POST /projects/overview/export` Reads the overview of projects as a file for spreadsheets.
- Needs: work:read
- `projects` holds the IDs in the order of the rows, up to 5,000. `format` is `xlsx` (when left out) or `csv`. The answer is the file itself.
- Body: `{projects: uuid[], format?: "xlsx"|"csv"}`
- Answer: 200 text/csv

`POST /projects/overview/views` Saves filters and an order for the overview of projects under a name, only for you.
- Needs: work:write
- `query` is what stands after the `?` in the address of the page, for example `health=late,at_risk&sort=-ends`. Up to 30 views, each with its own name.
- Body: `{name: string, query?: string}`
- Answer: 201 `{id: uuid, name: string, query: string}`

`DELETE /projects/overview/views/{view_id}` Deletes a saved view of the overview of projects.
- Needs: work:write
- Answer: 204

`POST /work-items/values/read` Reads the values of custom fields for several work items.
- Needs: work:read; also for limited tokens
- Values of the types `relation`, `department` and `file` come back as objects with `id` and `name`. A related work item that you cannot open is `{"private": true}`, and a formula that failed has `error` and `message`.
- Body: `{ids: uuid[]}`
- Example: `{"ids": ["<ID>"]}`
- Answer: 200 `{values: object}`

`PUT /work-items/{work_item_id}/values` Changes the values of custom fields of a work item.
- Needs: work:write; also for limited tokens
- All values are saved or none: `invalid_answers` names what is wrong for each field. A field that is `required` cannot be emptied. Lists of labels, people and files are replaced as a whole.
- Body: `object`
- Example: `{"<ID of the field>": "PO-2041"}`
- Answer: 200 `{values: object}`

`POST /work-items/effort/read` Reads the effort of several work items.
- Needs: work:read; also for limited tokens
- Up to 500 `ids`. `estimate` and `logged` are minutes, though the filter `effort` counts in hours.
- Body: `{ids: uuid[]}`
- Answer: 200 `{items: {[key]: {estimate: int|null, logged: int}}, minutes_a_day: int}`

`PUT /work-items/{work_item_id}/effort` Changes the effort of a work item.
- Needs: work:write; also for limited tokens
- `minutes` is 1 to 600,000, and null takes the effort away. This is not the `estimate_point` of a scale.
- Body: `{minutes: int|null}`
- Example: `{"minutes": 90}`
- Answer: 200 `{estimate: int|null, logged: int}`

`GET /work-items/team-options` Lists the teams that work items can be given to.
- Needs: work:read
- Send either `project` or `type`, not both.
- Parameters: `project?: uuid, type?: uuid, limit?, cursor?`
  - `project`: The project of the work item. Either this or `type`.
  - `type`: The type of request. Either this or `project`.
- Answer: 200 `Page<{department: any, id: uuid, label: string}>`

`GET /work-items/{work_item_id}/team` Reads which team a work item was given to, and all people assigned to it.
- Needs: work:read; also for limited tokens
- Answer: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}|null}`

`PUT /work-items/{work_item_id}/team` Gives a work item to a team, or takes it away from one.
- Needs: work:write
- `team` is an ID from `GET /work-items/team-options`, or null to take it away. The assigned people stay as they are.
- Body: `{team: uuid|null}`
- Example: `{"team": "<ID>"}`
- Answer: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}|null}`

`POST /work-items/{work_item_id}/team/join` Adds you to the people who are already assigned to a work item.
- Needs: work:write
- Somebody has to be assigned already, otherwise the answer is `409` with `assignment_changed`. If the work item was given to a team, you have to be in it.
- Answer: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}|null}`

`POST /work-items/{work_item_id}/team/leave` Takes you off the people assigned to a work item.
- Needs: work:write
- Answer: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}}`

`POST /work-items/{work_item_id}/team/take` Assigns a work item to you when nobody is assigned to it yet.
- Needs: work:write
- If somebody has it by now, the answer is `409` with `already_taken`. If the work item was given to a team, you have to be in it.
- Answer: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}|null}`

`GET /fields` Lists the custom fields of a place with their types and options.
- Needs: work:read
- A project also shows the fields of the organization. A department needs a token for the area `requests` too. Options with `archived: true` cannot be chosen any more.
- Parameters: `manage?: "1", place: string, limit?, cursor?`
  - `manage`: With `1`, the fields that you may change there.
  - `place`: The place, as JSON: `{"organization": true}`, `{"department": "<ID>"}`, `{"folder": "<ID>"}`, `{"project": "<ID>"}` or `{"type": "<ID>"}`.
- Answer: 200 `Page<Field> & {can_manage: {here: boolean, organization: boolean}}`

`GET /labels` Lists the labels that several projects share.
- Needs: work:read
- These IDs do not work in `label_ids`: every project has its own copy, see `GET /projects/{project_id}/labels`.
- Parameters: `place: string, limit?, cursor?`
  - `place`: The place, as JSON: `{"organization": true}`, `{"department": "<ID>"}`, `{"folder": "<ID>"}`, `{"project": "<ID>"}` or `{"type": "<ID>"}`.
- Answer: 200 `Page<Label2>`

`GET /status-sets` Lists the sets of statuses that projects can use.
- Needs: work:read
- The IDs of statuses here are not the `state_id` of work items: each project has its own, see `GET /projects/{project_id}/states`.
- Parameters: `place: string, limit?, cursor?`
  - `place`: The place, as JSON: `{"organization": true}`, `{"department": "<ID>"}`, `{"folder": "<ID>"}`, `{"project": "<ID>"}` or `{"type": "<ID>"}`.
- Answer: 200 `Page<StatusSet>`

`GET /service-accounts/names` Lists the names and pictures of the service accounts whose work you can see.
- Needs: work:read; also for limited tokens
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{avatar_url: string|null, display_name: string, id: uuid}>`

`POST /formulas/check` Says whether a formula is right, and which type its result has.
- Needs: work:read
- Send the formula as `source` and the place as `scope`, for example `{"project": "<ID>"}`. A wrong formula also answers `200`, with `ok: false` and `errors`.
- Body: `{source: string, scope: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}, field_id?: uuid|null, sample_item?: uuid|null}`
- Answer: 200 `{errors: {code: string, from: int, message: string|null, to: int}[], ok: boolean, result_type: string|null, sample_result: any}`

`GET /formulas/functions` Lists the functions that formulas can use.
- Needs: work:read
- Answer: 200 `{built_ins: {key: string, name: string, type: string}[], functions: {example: string, help: string, name: string, signature: string}[]}`

`GET /me/team-work` Lists the open work items and requests given to your teams, also those that somebody already works on.
- Needs: work:read + requests:read
- Answer: 200 `{teams: {items: {assignees: {display_name: string, id: uuid}[], can: string[], due: date|null, id: uuid, kind: string, name: string, place: {id: uuid, kind: string, label: string}, ref: string, status: {group: string, label: string}, target: {due_at: null, minutes: null, state: string}|null}[], team: {id: uuid, label: string}}[]}`

### Docs

`GET /projects/{project_id}/docs` Lists the docs of a project.
- Needs: docs:read; also for limited tokens
- Archived docs are in it too, with `archived_at` set.
- Parameters: `order_by?: string, search?: string, limit?, cursor?`
  - `order_by`: The field to sort by, with `-` before it for the other direction.
  - `search`: Words that the title has.
- Answer: 200 `Page<{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, id: uuid, is_favorite: boolean, is_locked: boolean, label_ids: uuid[], logo_props: object, name: string, owned_by: uuid, parent: uuid|null, project_ids: uuid[], updated_at: datetime, updated_by: uuid|null}>`

`POST /projects/{project_id}/docs` Makes a doc in a project.
- Needs: docs:write; also for limited tokens
- Body: `{name?: string, access?: 0|1, color?: string, labels?: uuid[], logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, description_html?: string}`
- Example: `{"name": "Handbook", "description_html": "<h2>Welcome</h2>"}`
- Answer: 201 `{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, is_favorite: boolean, is_locked: boolean, label_ids: uuid[], logo_props: object, name: string, owned_by: uuid, parent: uuid|null, project_ids: uuid[], updated_at: datetime, updated_by: uuid|null}`

`GET /projects/{project_id}/docs/{doc_id}` Reads one doc with its text as HTML.
- Needs: docs:read; also for limited tokens
- Parameters: `track_visit?: "true"|"false"`
  - `track_visit`: With `false`, the doc does not appear among the ones opened last.
- Answer: 200 `{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, is_favorite: boolean, is_locked: boolean, issue_ids: uuid[], label_ids: uuid[], logo_props: object, name: string, owned_by: uuid, parent: uuid|null, project_ids: uuid[], updated_at: datetime, updated_by: uuid|null}`

`PATCH /projects/{project_id}/docs/{doc_id}` Changes the title, the labels or the access of a doc.
- Needs: docs:write
- The text is changed with `PATCH /projects/{project_id}/docs/{doc_id}/content` and not here. `labels` replaces all labels. While somebody has the doc open, a new `name` is refused with `409` and `doc_is_open`.
- Body: `{name?: string, access?: 0|1, color?: string, labels?: uuid[], logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}}`
- Answer: 200 `{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, is_locked: boolean, logo_props: object, name: string, owned_by: uuid, parent: uuid|null, updated_at: datetime, updated_by: uuid|null}`

`DELETE /projects/{project_id}/docs/{doc_id}` Deletes a doc that is in the archive.
- Needs: docs:write
- Archive the doc first, otherwise the answer is `400`.
- Answer: 204

`PATCH /projects/{project_id}/docs/{doc_id}/content` Replaces the text of a doc.
- Needs: docs:write; also for limited tokens
- Body: `{description_html: string}`
- Example: `{"description_html": "<h2>Welcome</h2><p>Start here.</p>"}`
- Answer: 200 `{message: string|null}`

`POST /projects/{project_id}/docs/{doc_id}/access` Makes a doc private or open to the project.
- Needs: docs:write
- `access` is 0 for open to the project and 1 for private. Only the owner can change it, and it ends sharing with chosen people.
- Body: `{access: 0|1}`
- Answer: 204

`POST /projects/{project_id}/docs/{doc_id}/archive` Archives a doc with the docs below it.
- Needs: docs:write
- Answer: 200 `{archived_at: datetime|null}`

`DELETE /projects/{project_id}/docs/{doc_id}/archive` Brings a doc back from the archive.
- Needs: docs:write
- Answer: 204

`POST /projects/{project_id}/docs/{doc_id}/duplicate` Makes a copy of a doc.
- Needs: docs:write
- Answer: 201 `{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, is_locked: boolean, logo_props: object, name: string, owned_by: uuid, parent: uuid|null, project_ids: uuid[], updated_at: datetime, updated_by: uuid|null}`

`POST /projects/{project_id}/docs/{doc_id}/lock` Locks a doc, so that nobody changes it.
- Needs: docs:write
- Answer: 204

`DELETE /projects/{project_id}/docs/{doc_id}/lock` Unlocks a doc.
- Needs: docs:write
- Answer: 204

`GET /projects/{project_id}/docs/{doc_id}/versions` Lists the last 20 saved versions of a doc, newest first, with the present one.
- Needs: docs:read; also for limited tokens
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{created_at: datetime, created_by: uuid|null, id: uuid, last_saved_at: datetime, owned_by: uuid, page: uuid, updated_at: datetime, updated_by: uuid|null}>`

`GET /projects/{project_id}/docs/{doc_id}/versions/{version_id}` Reads one earlier version of a doc with its text.
- Needs: docs:read; also for limited tokens
- Answer: 200 `{created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, last_saved_at: datetime, owned_by: uuid, page: uuid, updated_at: datetime, updated_by: uuid|null}`

`GET /docs` Lists the docs that you can open in all projects, last changed first.
- Needs: docs:read; also for limited tokens
- Docs in the archive are left out.
- Parameters: `project?: uuid, q?: string, tab?: "all"|"mine"|"shared"|"favorites", limit?, cursor?`
  - `project`: Only this project.
  - `q`: Words that the name has.
  - `tab`: Which ones.
- Answer: 200 `Page<{has_audience: boolean, id: uuid, is_favorite: boolean, is_mine: boolean, is_private: boolean, name: string, owner_label: string, project: {id: uuid, identifier: string, label: string}, updated_at: datetime}>`

`GET /docs/{doc_id}/sharing` Reads whom a doc is shared with.
- Needs: docs:read
- `audience` is empty unless the doc is yours.
- Parameters: `project?: uuid`
  - `project`: The project through which the doc is opened, when it is in several.
- Answer: 200 `{audience: {kind: string, id: uuid, label: string}[], can_share: boolean, sharing: string}`

`PUT /docs/{doc_id}/sharing` Changes whom a doc is shared with.
- Needs: docs:write
- Only the owner can. `audience` replaces the whole list and is sent only with `sharing: "audience"`.
- Parameters: `project?: uuid`
  - `project`: The project through which the doc is opened, when it is in several.
- Body: `{sharing: "private"|"project"|"audience", audience?: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[]}`
- Example: `{"sharing": "audience", "audience": [{"kind": "team", "id": "<ID>"}]}`
- Answer: 200 `{audience: {id: uuid, kind: string, label: string}[], can_share: boolean, sharing: string}`

### Requests

`POST /requests` Makes a draft of a request of one type, which is then sent with `submit`.
- Needs: requests:write
- Body: `{title?: string, answers?: object, requester?: uuid, type: uuid}`
- Example: `{"type": "<ID>", "title": "Laptop for a new colleague", "answers": {"<field_id of a text>": "For Omar, from June", "<field_id of a dropdown>": "<ID of the option>"}}`
- Answer: 201 `{id: uuid, number: string, status: {label: string, standard: string}}`

`GET /requests/{ref}` Reads one request by its ID or its number, such as IT-142, with its answers and approvals.
- Needs: requests:read
- Answer: 200 `Request`

`PATCH /requests/{ref}` Changes the answers of a request that is still a draft or was sent back to you.
- Needs: requests:write
- Answers that are not sent stay as they are, and so do `title` and `requester`.
- Body: `{title?: string, answers?: object, requester?: uuid}`
- Answer: 200 `{id: uuid, number: string, status: {label: string, standard: string}}`

`POST /requests/{ref}/ask-to-delete` Asks the managers of the department to delete a request for good.
- Needs: requests:write
- `ref` has to be the number, such as `IT-142`, and not the ID. `reason` has to be sent. Nothing is deleted until another manager agrees with `POST /requests/{request_id}/deletion`.
- Body: `{reason?: string}`
- Answer: 204

`GET /requests/{request_id}/activity` Lists what happened to a request, oldest first.
- Needs: requests:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{also_for?: any[], at: datetime, by: {display_name: string, id: uuid}|null, comment?: string|null, decision?: string, for?: {display_name: string, id: uuid}|null, id: uuid, kind: string, reason?: string, step?: {name: {ar: string, en: string, label: string}, number: int}}>`

`POST /requests/{request_id}/ask-again` Makes a new draft with the answers of a closed request, without its files.
- Needs: requests:write
- Called again, it answers with the draft that is there already.
- Answer: 201 `{id: uuid, number: string, status: {label: string, standard: string}}`

`POST /requests/{request_id}/assign` Gives a request to a resolver, or puts it back into the queue.
- Needs: requests:write
- `resolver` replaces everybody who works on it, and `null` puts it back into the queue.
- Body: `{resolver: uuid|null}`
- Example: `{"resolver": "<ID>"}`
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/cancel` Cancels a request that you asked for.
- Needs: requests:write
- Answer: 200 `{id: uuid, number: string, status: {label: string, standard: string}}`

`GET /requests/{request_id}/comments` Lists the comments on a request that you may read.
- Needs: requests:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<RequestComment>`

`POST /requests/{request_id}/comments` Adds a comment to a request, or a note that only its department reads.
- Needs: requests:write
- `body` is HTML, and `private` always has to be sent. `files` holds IDs of files that were sent before with `comment: true`. A comment of the requester moves a request that waits for them back to in progress. `<mention-component entity_name="user_mention" entity_identifier="<ID>"></mention-component>` mentions somebody.
- Body: `{body: string, files?: uuid[], private: boolean}`
- Example: `{"body": "<p>It arrives on Monday.</p>", "private": false}`
- Answer: 201 `RequestComment`

`PATCH /requests/{request_id}/comments/{comment_id}` Changes your comment on a request while that is still possible.
- Needs: requests:write
- Possible for 15 minutes. `files` is the whole list: files that are left out are deleted, also when `files` is not sent at all.
- Body: `{body: string, files?: uuid[]}`
- Answer: 200 `RequestComment`

`DELETE /requests/{request_id}/comments/{comment_id}` Deletes your comment on a request while that is still possible.
- Needs: requests:write
- Possible for 15 minutes, then the answer is `409` with `too_late`.
- Answer: 204

`POST /requests/{request_id}/confirm` Confirms that your resolved request is done, which closes it.
- Needs: requests:write
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/deletion` Agrees, as a manager of the department, to delete a request for good.
- Needs: requests:write
- Deletes the request, its files, comments and decisions at once. Whoever asked for it cannot agree.
- Answer: 204

`DELETE /requests/{request_id}/deletion` Keeps a request that somebody asked to delete.
- Needs: requests:write
- Answer: 204

`POST /requests/{request_id}/give-to-team` Gives a request to a team, or takes it away from one.
- Needs: requests:write
- `team: null` takes it away from the team. Whoever works on it stays.
- Body: `{team: uuid|null}`
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/join` Joins the resolvers who work on a request.
- Needs: requests:write
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/leave` Stops working on a request, and leaves it with the others if there are any.
- Needs: requests:write
- Answer: 200 `RequestRow`

`GET /requests/{request_id}/mentions` Lists the people whom a comment on a request can mention.
- Needs: requests:read
- At most 20 people.
- Parameters: `private?: boolean, q?: string, limit?, cursor?`
  - `private`: With `true`, only people who may read notes of the department.
  - `q`: Letters that the name has.
- Answer: 200 `Page<{display_name: string, id: uuid}>`

`POST /requests/{request_id}/priority` Changes the priority of a request.
- Needs: requests:write
- Body: `{priority: "urgent"|"high"|"medium"|"low"|"none"}`
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/rating` Rates how a request of yours was resolved.
- Needs: requests:write
- Can be sent again within 7 days to change it.
- Body: `{score: int, comment?: string}`
- Example: `{"score": 5, "comment": "Fast."}`
- Answer: 200 `Request`

`POST /requests/{request_id}/release` Gives back a request that you have. It returns to the queue when nobody else has it.
- Needs: requests:write
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/reopen` Opens your resolved request again.
- Needs: requests:write
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/resolve` Marks a request as resolved.
- Needs: requests:write
- The request closes by itself after 7 days if the requester says nothing.
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/resubmit` Sends a request again after it was sent back to you.
- Needs: requests:write
- Headers: `Idempotency-Key`. Any text that is new for each thing to do. A second call with the same text changes nothing and gives the answer of the first.
- Answer: 200 `{id: uuid, next: {kind: string, step: int, waiting_for: {display_name: string, id: uuid}[]}, number: string, status: {label: string, standard: string}, steps: RequestStep[]}`

`POST /requests/{request_id}/share` Lets the administrators of the organization read a request.
- Needs: requests:write
- `reason` has to be sent. It is kept in the history of the request and in the audit log.
- Body: `{reason?: string}`
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/status` Changes the status of a request that is being worked on.
- Needs: requests:write
- `status` is `open`, `in_progress`, `waiting_for_requester` or `resolved`. `id` chooses a status of the department that means the same.
- Body: `{status: "draft"|"waiting_for_approval"|"changes_requested"|"open"|"in_progress"|"waiting_for_requester"|"resolved"|"closed"|"rejected"|"cancelled", id?: uuid}`
- Example: `{"status": "in_progress"}`
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/submit` Sends a draft of a request.
- Needs: requests:write
- Use another `Idempotency-Key` for each draft: a key that was used answers with the first request and sends nothing.
- Headers: `Idempotency-Key`. Any text that is new for each thing to do. A second call with the same text changes nothing and gives the answer of the first.
- Answer: 200 `{id: uuid, next: {department?: {ar: string, en: string, label: string}, kind: string, step?: int, waiting_for?: {display_name: string, id: uuid}[]}, number: string, status: {label: string, standard: string}, steps: RequestStep[]}`

`POST /requests/{request_id}/take` Takes a request from the queue.
- Needs: requests:write
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/unshare` Stops the administrators of the organization from reading a request.
- Needs: requests:write
- Answer: 200 `RequestRow`

`GET /me/requests` Lists the requests that you asked for or sent for somebody else, newest first, with your drafts.
- Needs: requests:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<RequestRow>`

`GET /me/to-resolve` Lists the requests that you have to resolve or can take.
- Needs: requests:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{assignee_ids: uuid[], assignees: {display_name: string, id: uuid}[], attachment_count: int, can: string[], created_at: datetime, created_by: uuid|null, id: uuid, label_ids: uuid[], link_count: int, name: string, priority: string, project_id: uuid, pz: {assignee: {display_name: string, id: uuid}|null, assignees: {display_name: string, id: uuid}[], can_take: boolean, cycle: int, department: {code: string, id: uuid, label: string}, group: string, number: string, requester: {display_name: string, id: uuid}, status: {label: string, phrase: string, standard: string}, step: any, target: {due_at: null, minutes: null, state: string}|null, team: {id: uuid, label: string}|null, type: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, label: string}, waiting_for: {display_name: string, id: uuid}[]}, ref: string, requester: {display_name: string, id: uuid}, sequence_id: int, start_date: date|null, state_id: uuid, status: {label: string, standard: string}, step: any, sub_issues_count: int, target: {due_at: null, minutes: null, state: string}|null, target_date: date|null, team: {id: uuid, label: string}|null, type: {category: string, id: uuid, label: string, logo_props: object}, type_id: uuid, updated_at: datetime}>`

`GET /portal/departments` Lists the departments that a question about a department offers.
- Needs: requests:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{id: uuid, label: string}>`

`GET /portal/types` Lists the types of requests that you can send.
- Needs: requests:read
- Parameters: `q?: string, limit?, cursor?`
  - `q`: Words that the name has.
- Answer: 200 `Page<{department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}, types: {for_others: boolean, for_you: boolean, icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, name: {ar: string, en: string, label: string}, steps: int}[]}>`

`GET /portal/types/{type_id}` Reads what a type of request asks, with its questions and who approves.
- Needs: requests:read
- A section, a question or a step with `only_when` counts only while the condition is met. It names the `key` of an earlier question and of its options, such as `{"q2__in": "o1"}`, joined with `and`, `or` and `not`. `{"and": []}` is always met and `{"or": []}` never.
- Parameters: `for?: uuid`
  - `for`: The ID of the person for whom the request will be sent, if not for you.
- Answer: 200 `{department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}, file_limits: {bytes: int, most: int|null, refused: string[]}, for_others: boolean, for_you: boolean, form: {calendar: {timezone: string, today: date, week_starts: int}, sections: {key: string, questions: {config: object, field_id: uuid, help: {ar: string, en: string, label: string}, key: string, label: {ar: string, en: string, label: string}, only_when?: object, options: {id: uuid, key: string, label: {ar: string, en: string, label: string}}[], required: boolean, type: string}[], title: {ar: string, en: string, label: string}}[]}, help_links: {title_ar: string, title_en: string, url: string}[], icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, name: {ar: string, en: string, label: string}, readers: {admins_can_read: boolean, groups: {items: {count: int|null, id?: uuid, label: string, steps?: int[]}[], kind: string}[]}, steps: {approvers: {count: int|null, id?: uuid, label: string}[], name: {ar: string, en: string, label: string}, number: int, only_when?: object, rule: string}[], version: int}`

`GET /departments/{department_id}/requests` Lists the requests sent to a department, late ones first, then those that wait longest.
- Needs: requests:read
- Parameters: `filter?: "all"|"waiting_for_approval"|"open"|"in_progress"|"resolved"|"late", team?: uuid, type?: uuid, limit?, cursor?`
  - `filter`: Which ones.
  - `team`: Only what this team has.
  - `type`: Only this type of request.
- Answer: 200 `Page<{assignees: {display_name: string, id: uuid}[], can: string[], id: uuid, name: string, priority: string, ref: string, requester: {display_name: string, id: uuid}, status: {label: string, standard: string}, step: any, target: {due_at: null, minutes: null, state: string}|null, team: {id: uuid, label: string}|null, type: {category: string, id: uuid, label: string, logo_props: object}}> & {counts: {all: int, in_progress: int, late: int, open: int, resolved: int, waiting_for_approval: int}}`

`GET /departments/{department_id}/request-types` Lists the types of requests of a department, for whoever builds them.
- Needs: requests:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{department_id: uuid, icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, name: {ar: string, en: string, label: string}, state: string, unpublished_changes: boolean, updated_at: datetime, version: any}>`

`POST /departments/{department_id}/request-types` Makes a type of request in a department, as a draft.
- Needs: requests:write
- Body: `{name: {en: string, ar: string}, icon: {in_use: "icon"|"emoji", icon?: {name: string, color: string}, emoji?: {value: string}}, folder?: uuid|null}`
- Example: `{"name": {"en": "New laptop", "ar": "حاسوب جديد"}, "icon": {"in_use": "icon", "icon": {"name": "laptop", "color": "#6d7b8a"}}}`
- Answer: 201 `RequestType`

`GET /departments/{department_id}/request-statuses` Lists the statuses that a department uses while it works on requests, from open to resolved.
- Needs: requests:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{id: uuid, is_system: boolean, name: {ar: string, en: string, label: string}, standard: string}>`

`PUT /departments/{department_id}/request-statuses` Replaces the statuses of a department for its requests.
- Needs: requests:write
- `statuses` is the whole list in order: one that is left out is deleted, and `id: null` makes a new one. `move` says `{"<deleted ID>": "<kept ID>"}` for its requests. Those with `is_system` have to stay. At most 30.
- Body: `{statuses: {id: uuid|null, standard: "open"|"in_progress"|"waiting_for_requester"|"resolved", name: {en: string, ar: string}}[], move?: {[key]: uuid}}`
- Answer: 200 `Page<{id: uuid, is_system: boolean, name: {ar: string, en: string, label: string}, standard: string}>`

`GET /departments/{department_id}/working-days` Reads the working days and holidays that the time targets and the closing of requests in a department count.
- Needs: requests:read
- `own` is false while the department works on the organization's days, and then these are in the answer. In `working_days` and `week_starts`, 0 is Monday and 6 is Sunday.
- Answer: 200 `{holidays: {name: {ar: string, en: string}, on: date}[], own: boolean, week_starts: int, working_days: int[]}`

`PUT /departments/{department_id}/working-days` Gives a department working days and holidays of its own, or the organization's again.
- Needs: requests:write
- `own: false` puts the department back on the organization's days and deletes its own. With `own: true`, `holidays` replaces the whole list. In `working_days`, 0 is Monday and 6 is Sunday.
- Body: `{own: boolean, working_days?: int[], holidays?: {on: date, name: {en?: string, ar?: string}}[]}`
- Example: `{"own": true, "working_days": [6, 0, 1, 2, 3], "holidays": [{"on": "2026-09-23", "name": {"en": "National Day", "ar": "اليوم الوطني"}}]}`
- Answer: 200 `{holidays: {name: {ar: string, en: string}, on: date}[], own: boolean, week_starts: int, working_days: int[]}`

`GET /departments/{department_id}/purge` Says how many closed requests of a department ended before a day, and whether somebody asked to delete them.
- Needs: requests:read
- Parameters: `before?: date`
  - `before`: A day such as `2025-01-31`: the answer counts the closed requests that ended before it.
- Answer: 200 `{asked: {agreed: boolean, before: date, by: {display_name: string, id: uuid}, count: int}|null, count: int|null, may: string[]}`

`POST /departments/{department_id}/purge` Asks, as a manager of the department, to delete for good its closed requests that ended before a day.
- Needs: requests:write
- Body: `{before: date}`
- Answer: 200 `{asked: {agreed: boolean, before: date, by: {display_name: string, id: uuid}, count: int}, count: int|null, may: string[]}`

`DELETE /departments/{department_id}/purge` Keeps the closed requests of a department that somebody asked to delete.
- Needs: requests:write
- Answer: 204

`POST /departments/{department_id}/purge/agree` Agrees, as another manager of the department or an org admin, to delete its closed requests for good.
- Needs: requests:write
- Answer: 204

`GET /request-types/{type_id}` Reads a type of request with its draft, for whoever builds it.
- Needs: requests:read
- Answer: 200 `RequestType`

`PATCH /request-types/{type_id}` Changes a type of request: its draft, its name, its icon or its help links.
- Needs: requests:write
- `draft` is replaced as a whole and counts only after publishing. New questions have `field_id: null` and a `key` of your own. All else applies at once.
- Body: `{reason?: string, name?: {en: string, ar: string}, icon?: {in_use: "icon"|"emoji", icon?: {name: string, color: string}, emoji?: {value: string}}, draft?: {form: {sections: {key: string, only_when?: object, title: {en: string, ar: string}, questions: {key: string, only_when?: object, field_id: string|null, type: string, label: {en: string, ar: string}, help: {en: string, ar: string}, required: boolean, options: {key: string, id: string|null, label: {en: string, ar: string}}[], config?: {currency: string}}[]}[]}, chain: {only_when?: object, steps: {key: string, only_when?: object, name: {en: string, ar: string}, rule: "all"|"any", approvers: {kind: "person"|"team"|"role", id?: uuid, role?: "requester_manager"|"department_manager"}[], alternative?: {kind: "person"|"team", id?: uuid, role?: "requester_manager"|"department_manager"}[], target?: {minutes: int}|null, hand_over?: boolean, escalate_after?: int|null}[]}, targets?: object}, admins_can_read?: boolean, help_links?: {title_en?: string, title_ar?: string, url: string}[]}`
- Answer: 200 `RequestType`

`DELETE /request-types/{type_id}` Deletes a type of request that was never published.
- Needs: requests:write
- Answer: 204

`POST /request-types/{type_id}/copy` Makes a copy of a type of request as a new draft.
- Needs: requests:write
- Body: `{name: {en: string, ar: string}, department: uuid, folder?: uuid|null}`
- Answer: 201 `RequestType`

`POST /request-types/{type_id}/publish` Publishes the draft of a type of request, so that people can send it.
- Needs: requests:write
- Also opens a retired type again. When something is missing, `details.problems` says what.
- Body: `{reason?: string}`
- Answer: 200 `RequestType`

`POST /request-types/{type_id}/retire` Ends that a type of request can be sent, and keeps the requests there are.
- Needs: requests:write
- Answer: 200 `RequestType`

`POST /requests/{request_id}/link-task` Links a work item of a project to a request, for those who resolve or manage such requests.
- Needs: requests:write + work:write
- Body: `{task: uuid}`
- Answer: 200 `RequestRow`

`POST /requests/{request_id}/unlink-task` Removes the link between a request and a work item.
- Needs: requests:write + work:write
- Body: `{link: uuid}`
- Answer: 200 `RequestRow`

`GET /work-items/{work_item_id}/requests` Lists the requests that a work item is linked to. A request that you cannot open has no number and no title.
- Needs: requests:read + work:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{id: uuid, request: {id: uuid, name: string, number: string}|null}>`

`POST /requests/{request_id}/files` Says where to send a file for a request.
- Needs: requests:write + files:write
- With `field_id` the file is for a question (then put its ID into `answers`), with `comment: true` for a comment. Without both it is for the request itself, which has to be sent already. At most 25 MB for a file and 20 files.
- Body: `{name: string, size: int, field_id?: uuid|null, comment?: boolean}`
- Example: `{"name": "offer.pdf", "size": 48213, "comment": false}`
- Answer: 201 `{file: {id: uuid, name: string, size: int}, upload: {fields: object, url: string}}`

`GET /requests/{request_id}/files/{file_id}` Downloads a file of a request.
- Needs: requests:read + files:read
- Answer: 200 application/octet-stream

`POST /requests/{request_id}/files/{file_id}` Says that the file of a request has arrived in the storage.
- Needs: requests:write + files:write
- Answer: 200 `{id: uuid, name: string, size: int}`

`DELETE /requests/{request_id}/files/{file_id}` Deletes a file that you added to a request less than 15 minutes ago.
- Needs: requests:write + files:write
- Answer: 204

### Approvals

`GET /me/approvals` Lists the requests that wait for your decision, or those you have decided.
- Needs: approvals:read
- The ID for `POST /approvals/{assignment_id}/decide` is `pz.assignment.id`, not `id`.
- Parameters: `decided?: boolean, limit?, cursor?`
  - `decided`: With `true`, those that you have decided.
- Answer: 200 `Page<RequestRow>`

`POST /approvals/{assignment_id}/decide` Approves a request, rejects it or sends it back.
- Needs: approvals:write
- `comment` has to be sent to reject or to send back. A decision is final.
- Body: `{decision: "approve"|"reject"|"send_back", comment?: string}`
- Example: `{"decision": "approve"}`
- Answer: 200 `{next_assignment_id: uuid|null, recorded: {at: datetime, decision: string}, request: RequestRow}`

`GET /me/requests-overview` Counts the requests of each department that you work for, with the one that waited longest.
- Needs: approvals:read + requests:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{code: string, id: uuid, in_progress: int, label: string, late: int, longest: {number: string, since: datetime}, older: int, open: int, resolved: int, waiting: int}>`

`GET /automation/approvals` Lists the questions that automations wait for you to answer.
- Needs: approvals:read + automations:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Approval>`

`GET /automation/approvals/{approval_id}` Reads one question of an automation.
- Needs: approvals:read + automations:read
- Answer: 200 `Approval`

`POST /automation/approvals/{approval_id}` Says yes or no to the question of an automation.
- Needs: approvals:write + automations:write
- Send `approve` as `true` or `false`, and a `note` if you want. One no ends it; `need` says whether everybody has to say yes. An answer cannot be changed.
- Body: `{approve: boolean, note?: string}`
- Answer: 200 `Approval`

### Forms

`GET /forms` Lists the forms that you own, may change or may read the answers of.
- Needs: forms:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{anonymous: boolean, answers: int, can_edit: boolean, color: string|null, drawing: {options: int, title: string, type: string}[], id: uuid, is_mine: boolean, is_shared: boolean, language: string, name: string, owner: {display_name: string, id: uuid}, owner_gone: boolean, state: string, updated_at: datetime, who: string}> & {without_owner: {id: uuid, name: string, updated_at: datetime}[]}`

`POST /forms` Makes a form, empty or from an example.
- Needs: forms:write
- Body: `{example?: "event"|"satisfaction"|"feedback"|"quiz"|"order"|"holiday"|"onboarding"|"inventory"}`
- Example: `{"example": "event"}`
- Answer: 201 `Form`

`GET /forms/examples` Lists the examples that a form can start from.
- Needs: forms:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{about: string, drawing: {options: int, title: string, type: string}[], icon: string, key: string, name: string, questions: int}> & {can_describe: boolean}`

`GET /forms/{form_id}` Reads a form with its questions and settings.
- Needs: forms:read
- Answer: 200 `Form`

`PATCH /forms/{form_id}` Changes the draft or the settings of a form, and opens or closes it.
- Needs: forms:write
- `is_open` opens or closes the form. With `draft`, send the `revision` that you read, otherwise the answer is `409` with `changed_elsewhere`; the draft counts only after publishing. `audience` and `sharing` replace whole lists.
- Body: `{draft?: object, revision?: int, settings?: {who?: "anybody"|"signed_in"|"chosen", anonymous?: boolean, once?: boolean, change?: boolean, opens_at?: datetime|null, closes_at?: datetime|null, most?: int|null, closed_text?: string, copy?: boolean, notify?: "off"|"each"|"daily"}, audience?: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], sharing?: {edit: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], read: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[]}, is_open?: boolean, new_address?: boolean, results_shown?: boolean, owner?: "me", reason?: string}`
- Example: `{"is_open": false}`
- Answer: 200 `Form`

`DELETE /forms/{form_id}` Deletes a form with all its answers.
- Needs: forms:write
- Answer: 204

`GET /forms/{form_id}/answers` Lists the answers that a form got.
- Needs: forms:read
- An anonymous form shows no answers until there are 5 (`hidden` is `true`), and new ones appear 5 at a time.
- Parameters: `from?: date, q?: string, question?: string, to?: date, value?: string, limit?, cursor?`
  - `from`: Only from this day on.
  - `q`: Words that an answer has.
  - `question`: The ID of a question. Together with `value`.
  - `to`: Only until this day.
  - `value`: Only answers that have this at the question: the ID of an option, a number, or `true` or `false`.
- Answer: 200 `Page<{changed_at: datetime|null, day: date, files: any[], id: uuid, person: {display_name: string, id: uuid}|null, score: int|null, seconds: int|null, sent_at: datetime|null, values: object, version: int}> & {count: int, hidden: boolean}`

`DELETE /forms/{form_id}/answers` Deletes all answers of a form.
- Needs: forms:write
- Answer: 204

`GET /forms/{form_id}/answers/{answer_id}` Reads one answer to a form.
- Needs: forms:read
- Answer: 200 `{changed_at: datetime|null, day: date, files: any[], id: uuid, items: {end_if: any, help: string, high?: int, high_label?: string, id: string, longest?: {number: string, since: datetime}|null, low?: int, low_label?: string, options?: {id: string, label: string}[], other?: boolean, pattern?: any, points?: int, required: boolean, right?: any, shortest?: any, show_if: any, title: string, type: string}[], person: {display_name: string, id: uuid}|null, score: int|null, seconds: int|null, sent_at: datetime|null, values: object, version: int}`

`DELETE /forms/{form_id}/answers/{answer_id}` Deletes one answer to a form.
- Needs: forms:write
- Answer: 204

`POST /forms/{form_id}/answers/export` Reads the answers of a form as a file for spreadsheets.
- Needs: forms:read
- `format` has to be sent: `csv` or `xlsx`, the latter with at most 20,000 rows. The answer is the file itself.
- Body: `{question?: string, value?: string, to?: date, q?: string, offset?: int, format?: "xlsx"|"csv", from?: date}`
- Example: `{"format": "xlsx"}`
- Answer: 200 application/vnd.openxmlformats-officedocument.spreadsheetml.sheet / 200 text/csv

`POST /forms/{form_id}/copy` Makes a copy of a form without its answers.
- Needs: forms:write
- Answer: 201 `Form`

`GET /forms/{form_id}/count` Counts the answers of a form.
- Needs: forms:read
- Answer: 200 `{count: int}`

`POST /forms/{form_id}/invite` Tells people about a form and asks them to answer it.
- Needs: forms:write
- The form has to be open. `to` can be left out only when chosen people answer the form; then all of them are asked.
- Body: `{to?: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], message?: string}`
- Answer: 200 `{told: int}`

`POST /forms/{form_id}/publish` Publishes the draft of a form and opens the form for answers.
- Needs: forms:write
- Answer: 200 `Form`

`POST /forms/{form_id}/remind` Reminds the people who have not answered a form yet.
- Needs: forms:write
- Once a day, and only for an open form that is not anonymous.
- Answer: 200 `{reminded_at: datetime|null, told: int}`

`GET /forms/{form_id}/summary` Reads what the answers of a form add up to, question by question.
- Needs: forms:read
- An anonymous form shows no answers until there are 5 (`hidden` is `true`), and new ones appear 5 at a time.
- Answer: 200 `{count: int, first?: date, hidden: boolean, last?: date, questions: {answers: int, asked: boolean, average?: number, bars?: {count: int, from?: number, key: boolean|int|string, label?: string, to?: number}[], columns?: {key: string, label: string}[], id: string, least?: number, middle?: number, most?: int|null, nps?: {detractors: int, passives: int, promoters: int, score: int|null}, ranked?: {first: int, key: string, label: string, place: number}[], rows?: {counts: int[], key: string, label: string}[], sum?: number, texts?: string[], title: string, total?: int, type: string, unit?: string}[], score?: int|null, seconds?: int|null, waiting: int}`

`GET /forms/{form_id}/files/{file_id}` Downloads a file that came with an answer.
- Needs: forms:read + files:read
- Answer: 200 application/octet-stream

`POST /forms/{form_id}/pictures` Adds a picture to a form.
- Needs: forms:write + files:write
- Then put the `id` as `picture` of a question into `draft`.
- Body: multipart/form-data `{file: string}`
- Answer: 201 `{id: uuid}`

`GET /forms/{form_id}/pictures/{picture_id}` Downloads a picture of a form.
- Needs: forms:read + files:read
- Answer: 200 image/png

`POST /forms/import` Makes a form from a file.
- Needs: forms:write + files:write
- A CSV or .xlsx file of at most 10 MB, 5,000 rows and 100 columns. `columns` is JSON as text: `[{"at": 0, "type": "..."}]`. `answers: true` keeps the rows as answers.
- Body: multipart/form-data `{file: string, sheet?: string, columns?: string, title?: string, answers?: boolean}`
- Answer: 201 `Form`

`POST /forms/import/look` Shows which form a file would become, and keeps nothing.
- Needs: forms:read + files:read
- A CSV or .xlsx file of at most 10 MB, 5,000 rows and 100 columns. Nothing is kept.
- Body: multipart/form-data `{file: string, sheet?: string, columns?: string, title?: string, answers?: boolean}`
- Answer: 200 `{columns: {at: int, examples: string[], filled: int, left_out: int, name: string, options: string[], order: string|null, type: string}[], layout: string, rows: int, sheet: any, sheets: string[], title: string}`

### Dashboards

`GET /dashboards` Lists the dashboards that you can open.
- Needs: dashboards:read
- Ready-made ones come only with `tab=ready_made`.
- Parameters: `tab?: "all"|"mine"|"shared"|"ready_made", limit?, cursor?`
  - `tab`: Which ones.
- Answer: 200 `Page<{can_edit: boolean, can_publish: boolean, card_count: int, description: string, drawing: {display: string|null, group: string|null, kind: string, layout: {h: int, w: int, x: int, y: int}, title: string}[], group?: string, id: uuid, is_mine: boolean, is_pinned: boolean, is_shared: boolean, name: {ar: string, en: string, label: string}, order?: int, owner: {display_name: string, id: uuid}|null, owner_gone: boolean, project: {id: uuid, label: string}|null, question?: string, ready_made: string|null, sharing: {edit: {id: uuid, kind: string, label: string}[], view: {id: uuid, kind: string, label: string}[]}, source_projects: {id: uuid, label: string}[], updated_at: datetime, version: int}>`

`POST /dashboards` Makes a dashboard, empty or from an example.
- Needs: dashboards:write
- Body: `{name: {en?: string, ar?: string}, starter?: "work_items"|"requests"|null}`
- Answer: 201 `Dashboard`

`POST /dashboards/preview` Works out the numbers of a card that is not saved yet.
- Needs: dashboards:read
- Send `kind`, `spec` and `filters` as for a card. A card that cannot be worked out answers `200` with `error`.
- Parameters: `compare?: "0"|"1", month?: string, period?: string, person?: string, project?: string`
  - `compare`: With `1`, also the numbers of the period before. Only together with `period`.
  - `month`: The month that a card with a calendar shows, such as `2026-05`.
  - `period`: The days to count instead of those of the card: `this_week`, `this_month`, `this_quarter`, `last_30_days`, or two dates such as `2026-05-01..2026-05-31`.
  - `person`: Only these people: IDs with commas between them, or `@me`.
  - `project`: Only these projects: IDs with commas between them.
- Body: `{kind: "number"|"bar"|"line"|"pie"|"table"|"progress"|"text"|"group"|"task_list"|"calendar"|"goal"|"timeline"|"workload", spec: object, filters?: object}`
- Example: `{"kind": "number", "spec": {"source": "requests", "measures": [{"fn": "avg", "key": "time_to_resolve_hours"}]}, "filters": {}}`
- Answer: 200 `{bars?: {done: int, end: date, key: uuid, label: string, late: int, place?: string, project_id: uuid, ref?: string, sequence_id?: int, start: date|null, state_group?: string, total: int}[], columns?: string[], combined: {op: string, unit: string|null}|null, comparison?: {changes: {absolute: string, relative: string|null}[], current: {from: date, to: date}, date_key: string, days: int, previous: {from: date, to: date, total: {combined: any, count: int, empty_count: int, values: int[]}}}, computed_at: datetime, days?: {[key]: int}, error: {code: string, message: string|null}|null, from?: date, groups: Group[], ignored: string[], kind: string, measures: {fn: string, label: string, unit: string|null}[], more?: boolean, people?: {cells: {limit: string, over: boolean, value: string, week: date}[], key: uuid, label: string}[], period?: {date_key: string, from: date, to: date}, rows?: {assignee_ids: uuid[], assignees: string[], due: date|null, id: uuid, name: string, place: string, priority: string, project_id: uuid, project_identifier: string, ref: string, sequence_id: int, state_id: uuid, status: string, target_date: date|null}[], scope_notice: boolean, share?: number, to?: date, today?: date, total: {combined: any, count: int, empty_count: int, values: (int|string|null)[]}|null, trend?: {from: date, to: date, value: int}[], truncated: boolean, undated?: int, unestimated?: int, unit?: string, weeks?: {from: date, to: date}[]}`

`GET /dashboards/{dashboard_id}` Reads a dashboard with its cards and filters.
- Needs: dashboards:read
- Answer: 200 `Dashboard`

`PATCH /dashboards/{dashboard_id}` Changes a dashboard: its name, filters, layout or whom it is shared with.
- Needs: dashboards:write
- `filters` and `sharing` are replaced as a whole, and only the owner can share. With the `version` that you read, the answer is `409` with `changed_elsewhere` when somebody changed the dashboard meanwhile.
- Body: `{name?: {en?: string, ar?: string}, description?: string, filters?: object, sharing?: {view: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], edit: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[]}, layout?: {x: int, y: int, w: int, h: int, card: uuid}[], version?: int, owner?: "me"}`
- Answer: 200 `Dashboard`

`DELETE /dashboards/{dashboard_id}` Deletes a dashboard with its cards.
- Needs: dashboards:write
- Answer: 204

`POST /dashboards/{dashboard_id}/copy` Makes a copy of a dashboard that belongs to you.
- Needs: dashboards:write
- Body: `{name?: {en?: string, ar?: string}}`
- Answer: 201 `{can_edit: boolean, can_publish: boolean, cards: Card[], description: string, filters: object, id: uuid, is_mine: boolean, is_pinned: boolean, is_shared: boolean, name: {ar: string, en: string, label: string}, owner: {display_name: string, id: uuid}, owner_gone: boolean, project: uuid|null, ready_made: string|null, sharing: {edit: {id: uuid, kind: string, label: string}[], view: {id: uuid, kind: string, label: string}[]}, source_projects: {id: uuid, label: string}[], updated_at: datetime, version: int}`

`GET /dashboards/{dashboard_id}/pdf` Downloads a dashboard as a PDF with your numbers.
- Needs: dashboards:read
- Parameters: `compare?: "0"|"1", filters?: string, months?: string, orientation?: "landscape"|"portrait", period?: string, person?: string, project?: string, size?: "A4"|"LETTER"`
  - `compare`: With `1`, also the numbers of the period before. Only together with `period`.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `months`: For cards with a calendar, the month of each as JSON: `{"<ID of the card>": "2026-05"}`.
  - `orientation`: How the paper lies.
  - `period`: The days to count instead of those of the card: `this_week`, `this_month`, `this_quarter`, `last_30_days`, or two dates such as `2026-05-01..2026-05-31`.
  - `person`: Only these people: IDs with commas between them, or `@me`.
  - `project`: Only these projects: IDs with commas between them.
  - `size`: The size of the paper.
- Answer: 200 application/pdf

`PUT /dashboards/{dashboard_id}/pin` Keeps a dashboard at the top of your list.
- Needs: dashboards:write
- Answer: 204

`DELETE /dashboards/{dashboard_id}/pin` Stops keeping a dashboard at the top of your list.
- Needs: dashboards:write
- Answer: 204

`POST /dashboards/{dashboard_id}/cards` Adds a card to a dashboard.
- Needs: dashboards:write
- `spec` depends on `kind`: read a card that exists to see its form, and `details.path` names what is wrong. `layout` is a place in 12 columns. At most 30 cards.
- Body: `{kind: "number"|"bar"|"line"|"pie"|"table"|"progress"|"text"|"group"|"task_list"|"calendar"|"goal"|"timeline"|"workload", title?: string, spec: object, layout: {x: int, y: int, w: int, h: int}}`
- Example: `{"kind": "bar", "title": "Open work by person", "layout": {"x": 0, "y": 0, "w": 6, "h": 4}, "spec": {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "assignees__id"}, "filters": {"state_group__in": "unstarted,started"}}}`
- Answer: 201 `Card`

`PATCH /dashboards/{dashboard_id}/cards/{card_id}` Changes a card of a dashboard.
- Needs: dashboards:write
- `spec` and `layout` are replaced as a whole.
- Body: `{kind?: "number"|"bar"|"line"|"pie"|"table"|"progress"|"text"|"group"|"task_list"|"calendar"|"goal"|"timeline"|"workload", title?: string, spec?: object, layout?: {x: int, y: int, w: int, h: int}}`
- Answer: 200 `Card`

`DELETE /dashboards/{dashboard_id}/cards/{card_id}` Deletes a card of a dashboard.
- Needs: dashboards:write
- Answer: 204

`POST /dashboards/{dashboard_id}/cards/{card_id}/data` Works out the numbers of a card for you, with the filters you send.
- Needs: dashboards:read
- `filters` are added to those of the dashboard and the card. A card that cannot be worked out answers `200` with `error`.
- Parameters: `compare?: "0"|"1", month?: string, period?: string, person?: string, project?: string`
  - `compare`: With `1`, also the numbers of the period before. Only together with `period`.
  - `month`: The month that a card with a calendar shows, such as `2026-05`.
  - `period`: The days to count instead of those of the card: `this_week`, `this_month`, `this_quarter`, `last_30_days`, or two dates such as `2026-05-01..2026-05-31`.
  - `person`: Only these people: IDs with commas between them, or `@me`.
  - `project`: Only these projects: IDs with commas between them.
- Body: `{filters?: object, refresh?: boolean}`
- Answer: 200 `{combined: {op: string, unit: string}|null, comparison?: {changes: {absolute: string, relative: string|null}[], current: {from: date, to: date}, date_key: string, days: int, previous: {from: date, to: date, total: {combined: any, count: int, empty_count: int, values: int[]}}}, computed_at: datetime, error: {code: string, message: string|null}|null, group_label?: string, groups: Group[], ignored: string[], kind: string, measures: {fn: string, label: string, unit: string|null}[], period?: {date_key: string, from: date, to: date}, scope_notice: boolean, total: {combined: string|null, count: int, empty_count: int, values: (int|string)[]}|null, trend?: {from: date, to: date, value: int}[], truncated: boolean}`

`GET /dashboards/{dashboard_id}/cards/{card_id}/data.csv` Downloads the numbers of a card as CSV.
- Needs: dashboards:read
- Parameters: `compare?: "0"|"1", filters?: string, month?: string, period?: string, person?: string, project?: string`
  - `compare`: With `1`, also the numbers of the period before. Only together with `period`.
  - `filters`: Conditions as JSON, as the guide describes under “Finding work items”.
  - `month`: The month that a card with a calendar shows, such as `2026-05`.
  - `period`: The days to count instead of those of the card: `this_week`, `this_month`, `this_quarter`, `last_30_days`, or two dates such as `2026-05-01..2026-05-31`.
  - `person`: Only these people: IDs with commas between them, or `@me`.
  - `project`: Only these projects: IDs with commas between them.
- Answer: 200 text/csv

`POST /dashboards/{dashboard_id}/cards/{card_id}/work-items` Lists what is behind the number of a card or behind one of its groups.
- Needs: dashboards:read
- `group` is `{"key": ...}` with the key of a group from the data. Without it you get everything behind the card.
- Parameters: `compare?: "0"|"1", period?: string, person?: string, project?: string`
  - `compare`: With `1`, also the numbers of the period before. Only together with `period`.
  - `period`: The days to count instead of those of the card: `this_week`, `this_month`, `this_quarter`, `last_30_days`, or two dates such as `2026-05-01..2026-05-31`.
  - `person`: Only these people: IDs with commas between them, or `@me`.
  - `project`: Only these projects: IDs with commas between them.
- Body: `{filters?: object|null, group?: {key?: string|null, empty?: boolean}|null, cursor?: int|null, per_page?: int}`
- Answer: 200 `Page<{assignee_ids: uuid[], attachment_count?: int, created_at?: datetime, created_by?: uuid|null, id: uuid, label_ids?: uuid[], link_count?: int, name: string, priority: string, project_id: uuid, project_identifier?: string, pz?: {assignee: {display_name: string, id: uuid}|null, assignees: {display_name: string, id: uuid}[], cycle: int, department: {code: string, id: uuid, label: string}, group: string, number: string, requester: {display_name: string, id: uuid}, status: {label: string, phrase: string, standard: string}, step: Step|null, target: {due_at: null, minutes: null, state: string}|null, team: {id: uuid, label: string}|null, type: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, label: string}, waiting_for: {display_name: string, id: uuid}[]}, sequence_id: int, start_date?: date|null, state_id: uuid, sub_issues_count?: int, target_date: date|null, type_id?: uuid, updated_at?: datetime}> & {computed_at: datetime, error: {code: string, message: string}|null, scope_notice: boolean, source: string}`

### Time and workload

`GET /work-items/{work_item_id}/time` Lists the time entries of a work item with their total.
- Needs: time:read; also for limited tokens
- `entries` has at most the 200 newest, and `total_minutes` counts all.
- Answer: 200 `{can_log: boolean, can_manage: boolean, cost: {amount: string, currency: string}|null, count: int, entries: Entry[], locked_until: date|null, on: boolean, total_minutes: int}`

`POST /work-items/{work_item_id}/time` Adds time to a work item.
- Needs: time:write; also for limited tokens
- `entry_date` cannot be in the future, and `minutes` is 1 to 1440. The time is always yours.
- Body: `{entry_date: date, minutes: int, note?: string}`
- Example: `{"entry_date": "2026-05-25", "minutes": 90, "note": "Compared the offers"}`
- Answer: 201 `Entry`

`POST /work-items/{work_item_id}/time/timer` Starts a timer on a work item.
- Needs: time:write
- Timers on other work items go on. Each stops by itself after 12 hours.
- Body: `{note?: string}`
- Answer: 201 `{entry: Entry, stopped: any}`

`PATCH /time/entries/{entry_id}` Changes a time entry.
- Needs: time:write
- A timer that is still open answers `409` with `running`.
- Body: `{entry_date?: date, minutes?: int, note?: string}`
- Answer: 200 `Entry`

`DELETE /time/entries/{entry_id}` Deletes a time entry.
- Needs: time:write
- Answer: 204

`GET /time/timer` Reads your open timers, running and paused, and those that stopped by themselves.
- Needs: time:read
- Answer: 200 `{asks: Timer[], can_log: boolean, running: Timer|null, timers: Timer[]}`

`POST /time/timer/pause` Pauses your timer.
- Needs: time:write
- Body: `{entry_id?: uuid}`
- Answer: 200 `Entry`

`POST /time/timer/resume` Goes on with your paused timer.
- Needs: time:write
- Body: `{entry_id?: uuid}`
- Answer: 200 `Entry`

`POST /time/timer/stop` Stops your timer and keeps its time as an entry.
- Needs: time:write
- Send `entry_id`; without it the answer is `409` with `choose_timer` when more than one is open.
- Body: `{entry_id?: uuid, note?: string}`
- Answer: 200 `Entry`

`GET /time/week` Reads how many minutes you worked on each work item on each day of one week.
- Needs: time:read
- Parameters: `start?: date`
  - `start`: The first day of the week. Without it, this week.
- Answer: 200 `{days: date[], rows: {item: {id: uuid, name: string|null, project_id: uuid, project_identifier: string|null, sequence_id: int|null}, minutes: int[], running: boolean, total: int}[], start: date|null, today: date, total: int, totals: int[]}`

`GET /projects/{project_id}/time/lock` Reads up to which day the time of a project is locked.
- Needs: time:read; also for limited tokens
- Answer: 200 `{can_manage: boolean, locked_until: date|null}`

`PUT /projects/{project_id}/time/lock` Locks the time of a project up to a day, or unlocks it.
- Needs: time:write
- `locked_until` is the last locked day, today or earlier, and `null` unlocks. The answer is `409` with `open_timers` while a timer from those days is open.
- Body: `{locked_until: date|null}`
- Example: `{"locked_until": "2026-04-30"}`
- Answer: 200 `{can_manage: boolean, locked_until: date|null}`

`GET /projects/{project_id}/budget` Reads the budget of a project with its expenses, rates and what is spent.
- Needs: time:read
- Answer: 200 `Budget`

`PUT /projects/{project_id}/budget` Changes the budget of a project.
- Needs: time:write
- `amount` is text such as `"1250.50"`. `currency` cannot change once there are expenses or rates.
- Body: `{currency: string, amount: number|string}`
- Example: `{"amount": "12500.00", "currency": "SAR"}`
- Answer: 200 `Budget`

`POST /projects/{project_id}/budget/expenses` Adds an expense to the budget of a project.
- Needs: time:write
- There has to be a budget first, in the same `currency`. `spent_on` cannot be in the future. The answer is the whole budget.
- Body: `{currency: string, amount: number|string, spent_on: date, note?: string}`
- Example: `{"amount": "450.00", "currency": "SAR", "spent_on": "2026-05-25", "note": "Samples"}`
- Answer: 201 `Budget`

`PUT /projects/{project_id}/budget/expenses/{expense_id}` Changes an expense in the budget of a project.
- Needs: time:write
- `spent_on` cannot be in the future. The answer is the whole budget.
- Body: `{currency: string, amount: number|string, spent_on: date, note?: string}`
- Answer: 200 `Budget`

`POST /projects/{project_id}/budget/rates` Adds the hourly rate of a person, from a day on, to the budget of a project.
- Needs: time:write
- There has to be a budget first, in the same `currency`. After the first rate of a person, a new one has to begin today or later and after all earlier ones. The answer is the whole budget.
- Body: `{currency: string, amount: number|string, user_id: uuid, starts_on: date}`
- Example: `{"user_id": "<ID>", "amount": "180.00", "currency": "SAR", "starts_on": "2026-05-01"}`
- Answer: 201 `Budget`

`PUT /projects/{project_id}/budget/rates/{rate_id}` Changes an hourly rate of a project budget before the day it begins.
- Needs: time:write
- `user_id` and `starts_on` have to be the ones it has. The answer is the whole budget.
- Body: `{currency: string, amount: number|string, user_id: uuid, starts_on: date}`
- Answer: 200 `Budget`

`GET /departments/{department_id}/rate` Reads the hourly rate of a department.
- Needs: time:read
- Answer: 200 `{amount: string|null, currency: string}`

`PUT /departments/{department_id}/rate` Changes the hourly rate of a department.
- Needs: time:write
- `amount: null` takes the rate away.
- Body: `{currency: string, amount: number|string|null}`
- Answer: 200 `{amount: string|null, currency: string}`

`GET /workload` Reads how much work people have on each day or in each week, next to their hours.
- Needs: time:read + work:read
- Numbers in `cells` are minutes. It goes on with `page` and `next`, not with `cursor`.
- Parameters: `by?: "day"|"week", page?: int, period?: int, place?: string`
  - `by`: Whether each column is a day or a week.
  - `page`: The number in `next` of the answer before. The first is 0.
  - `period`: Which stretch of time: 0 begins now, 1 is the next one. A stretch has 14 days or 8 weeks.
  - `place`: Only these: `project:<ID>`, `team:<ID>` or `department:<ID>`, with commas between them.
- Answer: 200 `{count: int, from: date, minutes_a_week: int, next: int|null, people: {can_set_hours: boolean, cells: {available: int, date: date, other: int, planned: int}[], hours_per_week: number|null, person: {display_name: string, id: uuid}, undated: int, unestimated: int}[], to: date, today: date}`

`PUT /workload/work-items/{work_item_id}` Moves a work item in the workload: to other dates or another person.
- Needs: time:write + work:write
- `previous` holds the `assignee_ids`, `start_date` and `target_date` that you read, otherwise the answer is `409` with `stale`. `assignee_ids` replaces everybody.
- Body: `{assignee_ids: uuid[], start_date: date|null, target_date: date|null, previous: {assignee_ids: uuid[], start_date: date|null, target_date: date|null}}`
- Answer: 200 `WorkloadWorkItemRow`

`GET /workload/people/{user_id}` Lists the work items behind the workload of a person in a period.
- Needs: time:read + work:read
- Parameters: `from: date, place?: string, to: date`
  - `from`: The first day.
  - `place`: Only these: `project:<ID>`, `team:<ID>` or `department:<ID>`, with commas between them.
  - `to`: The last day, so that both make at most 7 days.
- Answer: 200 `{other: int, tasks: {assignees: uuid[], can_change: boolean, estimate: int, id: uuid, logged: int, minutes: int, name: string, project_id: uuid, project_identifier: string, sequence_id: int, start_date: date|null, target_date: date|null}[]}`

`GET /workload/places` Lists the departments, teams and projects that the workload can be filtered by.
- Needs: time:read + work:read
- Answer: 200 `{departments: {id: uuid, label: string}[], projects: {id: uuid, label: string}[], teams: {id: uuid, label: string}[]}`

`GET /workload/without-dates` Lists open work items that count nowhere in the workload because they have no due date.
- Needs: time:read + work:read
- It goes on with `page` and `next`, not with `cursor`.
- Parameters: `page?: int, place?: string`
  - `page`: The number in `next` of the answer before. The first is 0.
  - `place`: Only these: `project:<ID>`, `team:<ID>` or `department:<ID>`, with commas between them.
- Answer: 200 `{count: int, next: int|null, tasks: WorkloadWorkItemRow[]}`

`GET /workload/without-estimate` Lists open work items that count as nothing in the workload because they have no effort.
- Needs: time:read + work:read
- It goes on with `page` and `next`, not with `cursor`.
- Parameters: `page?: int, place?: string`
  - `page`: The number in `next` of the answer before. The first is 0.
  - `place`: Only these: `project:<ID>`, `team:<ID>` or `department:<ID>`, with commas between them.
- Answer: 200 `{count: int, next: int|null, tasks: WorkloadWorkItemRow[]}`

### Meetings

`GET /meetings/{meeting_id}/notes` Reads the notes of a meeting with its follow-ups.
- Needs: meetings:read
- Answer: 200 `Note`

`PUT /meetings/{meeting_id}/notes` Changes the notes of a meeting.
- Needs: meetings:write
- Send the `revision` that you read, otherwise the answer is `409`. All texts and `actions` are replaced; make the `id` of a new action yourself. Only the host can.
- Body: `{revision: int, description: string, agenda: string, outcomes: string, actions: {id: uuid, text: string}[]}`
- Answer: 200 `Note`

`GET /meetings/calendar` Lists your meetings between two dates, with calendars that others share with you.
- Needs: meetings:read
- Parameters: `end: datetime, start: datetime, limit?, cursor?`
  - `end`: Until this moment, at most 93 days after `start`.
  - `start`: From this moment on, with its offset.
- Answer: 200 `Page<Calendar> & {open_tasks: {[key]: int}, shared_by: {id: uuid, name: string}[], shared_with: {id: uuid, name: string}[]}`

`POST /meetings/calendar` Adds a personal meeting to your calendar.
- Needs: meetings:write
- Make the `id` (a UUID) yourself: sent again with the same one, it makes nothing new and answers `200`.
- Body: `{id: uuid, title: string, starts_at: string, ends_at: string, place?: string, join_url?: string, attendee_ids?: uuid[]}`
- Example: `{"id": "5f0c3a52-6d1e-4c1e-9a53-0d2f6f8f7a11", "title": "Weekly", "starts_at": "2026-05-25T09:00:00+03:00", "ends_at": "2026-05-25T09:30:00+03:00"}`
- Answer: 200 `Calendar` / 201 `Calendar`

`PUT /meetings/calendar/{meeting_id}` Changes a personal meeting in your calendar.
- Needs: meetings:write
- Body: `{id?: uuid, title: string, starts_at: string, ends_at: string, place?: string, join_url?: string, attendee_ids?: uuid[]}`
- Answer: 200 `Calendar`

`DELETE /meetings/calendar/{meeting_id}` Deletes a personal meeting from your calendar.
- Needs: meetings:write
- Answer: 204

`POST /meetings/calendly/read-now` Reads your own Calendly now instead of at the next planned time.
- Needs: meetings:write
- Answer: 200 `{account: string, connected: boolean, following: int, last_ok_at: datetime, problem: {code: string, message: string}|null, state: string}`

`GET /meetings/ended` Lists your meetings that ended in the last 30 days and are still open.
- Needs: meetings:read
- At most 10, newest first. `more` counts the others.
- Answer: 200 `{meetings: {done_state_id: uuid, ends_at: datetime, item_id: uuid, name: string, no_show: string, not_held_state_id: uuid, project_id: uuid, project_identifier: string, sequence_id: int, starts_at: datetime}[], more: int}`

`POST /meetings/ended/{work_item_id}` Says that an ended meeting stays open, or that you want to be asked again later.
- Needs: meetings:write
- `later` asks again after a day, `keep_open` never. To close it, change the state of the work item.
- Body: `{answer: "later"|"keep_open"}`
- Answer: 204

`GET /meetings/meta` Says whether there is a meeting in any project that you can open.
- Needs: meetings:read
- Answer: 200 `{in_use: boolean, type_id: uuid}`

`GET /meetings/people` Finds people for a meeting, or people who share their calendar with you.
- Needs: meetings:read
- At most 250 people.
- Parameters: `calendars?: "1", q?: string, limit?, cursor?`
  - `calendars`: With `1`, you and the people who share their calendar with you.
  - `q`: Words that the name has.
- Answer: 200 `Page<{id: uuid, name: string}>`

`POST /meetings/read` Reads the time, the place and the participants of several meetings.
- Needs: meetings:read
- `ids` are IDs of work items, at most 200. Those that are no meetings are left out.
- Body: `{ids: uuid[]}`
- Answer: 200 `{meetings: {[key]: Meeting}}`

`PUT /meetings/shares/{viewer_id}` Shares your calendar with a person.
- Needs: meetings:write
- Answer: 204

`DELETE /meetings/shares/{viewer_id}` Stops sharing your calendar with a person.
- Needs: meetings:write
- Answer: 204

`PUT /work-items/{work_item_id}/meeting` Makes a work item a meeting, or changes its time, place, link and participants.
- Needs: meetings:write + work:write
- `starts_at` and `ends_at` have to be sent the first time, at most 7 days apart. Later, what is left out stays. `people` is the whole list, at most 50. `start_date` and `target_date` of the work item follow. A meeting from Calendly answers `409` with `set_in_calendly`.
- Body: `{starts_at?: datetime, ends_at?: datetime, place?: string, join_url?: string, people?: {name: string, email?: string}[]}`
- Example: `{"starts_at": "2026-05-25T09:00:00+03:00", "ends_at": "2026-05-25T09:30:00+03:00", "place": "Room 2", "people": [{"name": "Sara", "email": "sara@example.com"}]}`
- Answer: 200 `Meeting`

`GET /work-items/{work_item_id}/meeting/notes` Reads the notes of the meeting that a work item is.
- Needs: meetings:read + work:read
- Answer: 200 `Note`

`POST /meetings/{meeting_id}/notes/actions/{action_id}/task` Turns a follow-up from the notes of a meeting into a task.
- Needs: meetings:write + work:write
- Works once for each follow-up. Called again, it answers `200` and makes nothing.
- Body: `{project_id: uuid, title: string, description?: string}`
- Answer: 200 `Note` / 201 `Note`

`GET /meetings/assigned` Lists your meetings and the requests that you have to resolve, for a calendar.
- Needs: meetings:read + requests:read + work:read
- It goes on with `page` while `has_more` is `true`, not with `cursor`.
- Parameters: `end: datetime, page?: int, shared?: "0"|"1", start: datetime`
  - `end`: Until this moment, at most 93 days after `start`.
  - `page`: Starts at 1. When `has_more` is true, ask for the next one.
  - `shared`: With `1`, also the calendars that others share with you.
  - `start`: From this moment on, with its offset.
- Answer: 200 `{has_more: boolean, meetings: Calendar[], requests: {id: uuid, number: string, opened_at: datetime|null, start_date: date|null, target_date: date|null, title: string}[]}`

`GET /settings/meetings` Reads how meetings and Calendly are set up in the organization.
- Needs: meetings:read + organization:read
- Answer: 200 `{calendly: {account: string, connected_at: datetime, following: int, state: string, status: {counts: {cancelled: int, changed: int, created: int, ended: int, left: int, moved: int|null, same: int, waiting: int}, last_ok_at: datetime, last_try_at: datetime, state: string}, token_set: boolean}, interval_minutes: int, window_days: int}`

`GET /settings/meetings/calendly/event-types` Lists the kinds of events in the Calendly account of the organization.
- Needs: meetings:read + organization:read
- When `problem` is not null, Calendly could not be read, and only the saved links are listed.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<EventType> & {problem: {code: string, message: string}|null, projects: {id: uuid, label: string}[]}`

`PUT /settings/meetings/calendly/links` Says into which project the meetings of a kind of event go.
- Needs: meetings:write + organization:write
- `event_type` is the `uri` from the list, and `project: null` removes the link.
- Body: `{event_type: string, project: uuid|null}`
- Answer: 200 `EventType`

`POST /settings/meetings/calendly/read-now` Reads the Calendly account of the organization now.
- Needs: meetings:write + organization:write
- A job reads soon after, and `GET /settings/meetings` shows it in `calendly.status`. Within a minute of the last reading the answer is `429` with `too_soon`.
- Answer: 202

### Templates

`GET /templates` Lists the templates that you can see, with your own drafts.
- Needs: templates:read
- One that was never published cannot be used: see `can.use`.
- Parameters: `kind?: string, order?: "recent"|"name"|"uses", origin?: "mine"|"shared"|"examples"|"repeating", project?: uuid, q?: string, limit?, cursor?`
  - `kind`: Only this kind.
  - `order`: What comes first: the ones used last, by name, or the ones used most.
  - `origin`: Which ones: your own, shared with you, the examples, or those made for repeating work.
  - `project`: Templates for this project come first.
  - `q`: Words that the name has.
- Answer: 200 `Page<{can: {change: boolean, delete: boolean, hide: boolean, share: boolean, use: boolean}, counts: {cycles?: int, items?: int, links?: int, modules?: int, variables?: int}, created_at: datetime, description: {ar: string, en: string, label: string}, example: boolean, has_draft: boolean, hidden: boolean, id: uuid, kind: string, last_used_at: datetime|null, logo_props: object, mine: boolean, name: {ar: string, en: string, label: string}, owner: {display_name: string, id: uuid}|null, schedules: int, sharing: {audience: {id: uuid, kind: string, label: string}[], places: {id: uuid, kind: string, label: string}[], reach: {everyone: boolean, people: int, places: int}|null, state: string}, uses: int, version: {number: int, published_at: datetime}|null}>`

`POST /templates` Makes a template, as a draft.
- Needs: templates:write
- The template is empty. Fill it with `PATCH /templates/{template_id}` and publish it before use.
- Body: `{kind: "work_item"|"cycle"|"project", name: {en?: string, ar?: string}, description?: {en?: string, ar?: string}, logo_props?: object}`
- Answer: 201 `Template`

`GET /templates/orphans` Lists the shared templates whose owner does not work here any more.
- Needs: templates:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{audience: int, id: uuid, kind: string, last_used_at: datetime|null, name: {ar: string, en: string, label: string}, owner: {display_name: string, id: uuid}, places: int, uses: int}>`

`POST /templates/rules/check` Checks one rule for a condition or a date and says what is wrong with it.
- Needs: templates:read
- Body: `{rule: string, variables?: {key: string, type: "text"|"long_text"|"number"|"money"|"date"|"person"|"choice"|"yes_no", currency?: string, name?: {en?: string, ar?: string}}[], items?: int[], cycles?: any[], sample?: {today?: date, start?: date, values?: object, dates?: {[key]: date}}, wants?: "date"|"any"}`
- Answer: 200 `{canonical: string|null, depends_on: {id: string, kind: string}[], errors: {code: string, from: int, message: string|null, to: int}[], ok: boolean, result: string|null, sentence: string|null}`

`GET /templates/{template_id}` Reads a template with everything it makes.
- Needs: templates:read
- `payload` is the published version. `draft` and `draft_rev` come only to those who may change it.
- Parameters: `version?: int`
  - `version`: An earlier version by its number. Without it, the latest.
- Answer: 200 `Template`

`PATCH /templates/{template_id}` Changes the name, the description, the icon or the draft of a template.
- Needs: templates:write
- With `draft`, send the `draft_rev` that you read, otherwise the answer is `409` with `stale_draft`. `draft` is replaced as a whole and counts only after publishing.
- Body: `{name?: {en?: string, ar?: string}, description?: {en?: string, ar?: string}, logo_props?: object, draft?: object, draft_rev?: int}`
- Answer: 200 `Template`

`DELETE /templates/{template_id}` Deletes a template and keeps what was made from it.
- Needs: templates:write
- When repeating work uses it, the answer is `409` with `used_by_schedule`.
- Parameters: `pause_schedules?: "1"`
  - `pause_schedules`: With `1`, also a template that repeating work uses, which is then paused.
- Answer: 204

`POST /templates/{template_id}/duplicate` Makes a copy of a template that belongs to you.
- Needs: templates:write
- Answer: 201 `Template`

`PUT /templates/{template_id}/hidden` Hides an example of a template from everybody, or shows it again.
- Needs: templates:write
- Body: `{hidden: boolean}`
- Answer: 200 `{hidden: boolean, id: uuid}`

`PUT /templates/{template_id}/owner` Gives a template whose owner has left to another person.
- Needs: templates:write
- Body: `{owner: uuid}`
- Answer: 200 `{id: uuid, owner: {display_name: string, id: uuid}}`

`POST /templates/{template_id}/publish` Publishes the draft of a template as its next version.
- Needs: templates:write
- Answer: 201 `{version: {number: int, published_at: datetime}}`

`PUT /templates/{template_id}/sharing` Changes with which people and places a template is shared.
- Needs: templates:write
- `audience` and `places` are whole lists. Empty ones end the sharing.
- Body: `{audience: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], places: {kind: "organization"|"department"|"folder"|"project", id?: uuid}[]}`
- Answer: 200 `Template`

`GET /templates/{template_id}/versions` Lists the versions of a template, newest first.
- Needs: templates:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{counts: {cycles: int, items: int, links: int, modules: int, variables: int}, current: boolean, number: int, published_at: datetime, published_by: {display_name: string, id: uuid}}>`

`POST /templates/{template_id}/versions/{number}/restore` Makes an earlier version of a template its draft.
- Needs: templates:write
- Replaces the present draft, which counts only after publishing.
- Body: `{draft_rev?: int}`
- Answer: 200 `Template`

`POST /templates/from` Makes a template from a work item, a cycle or a project.
- Needs: templates:write + work:write
- The template is private and published at once.
- Parameters: `preview?: "1"`
  - `preview`: With `1`, shows what the template would hold, and makes nothing.
- Body: `{source: {kind: "work_item"|"cycle"|"project", id: uuid}, name?: {en?: string, ar?: string}, people_as_variables?: boolean, for_schedule?: boolean}`
- Example: `{"source": {"kind": "project", "id": "<ID>"}, "name": {"en": "Client project", "ar": "مشروع عميل"}, "people_as_variables": true}`
- Answer: 200 `{counts: {cycles: int, items: int, links: int, modules: int, variables: int}, left_out: {count: int, label: string, what: string}[], never_saved: string}` / 201 `{can: {change: boolean, delete: boolean, hide: boolean, share: boolean, use: boolean}, counts: {cycles: int, items: int, links: int, modules: int, variables: int}, created_at: datetime, description: {ar: string, en: string, label: string}, draft: object|null, draft_rev: int, example: boolean, has_draft: boolean, hidden: boolean, id: uuid, kind: string, last_used_at: datetime|null, left_out: any[], logo_props: object, mine: boolean, name: {ar: string, en: string, label: string}, named_people: {id: uuid, display_name: string}[], never_saved: string, owner: {display_name: string, id: uuid}, payload: object, schedules: int, sharing: {audience: {kind: string, id: uuid, label: string}[], places: any[], reach: {everyone: boolean, people: int, places: int}, state: string}, source_project: {id: uuid, name: string}, uses: int, version: {number: int, published_at: datetime}}`

`POST /templates/{template_id}/preview` Shows what a template would make, and makes nothing.
- Needs: templates:read + work:read
- `target.project` has to be sent unless the template makes a project. `detail` is the number of the row, from 0, to show whole.
- Body: `{version?: int|string, target: {project?: uuid, department?: uuid, folder?: uuid, kind?: "project"|"list"}, rows: {start?: date|null, values?: object, project?: TemplateProject}[], cells?: "values"|"text", detail?: int|null, create_labels?: boolean}`
- Answer: 200 `{plan: Plan|null, rows: {counts: {cycles: int, items: int, links: int, modules: int}, left_out: any[], ok: boolean, problems: any[], top: {due: date|null, kind: string, start: date|null, title: string}}[]}`

`POST /templates/{template_id}/runs` Makes the work that a template describes.
- Needs: templates:write + work:write
- `201` means done. `202` means that a job makes it: read `GET /template-runs/{run_id}` until `state` is no longer `queued` or `running`. `target.project` has to be sent unless the template makes a project. At most 100 rows for work items, 50 for cycles, 20 for projects, and 5,000 work items in all.
- Headers: `Idempotency-Key`. Any text that is new for each thing to do. A second call with the same text changes nothing and gives the answer of the first.
- Body: `{version?: int|string, target: {project?: uuid, department?: uuid, folder?: uuid, kind?: "project"|"list"}, rows: {start?: date|null, values?: object, project?: TemplateProject}[], cells?: "values"|"text", create_labels?: boolean}`
- Example: `{"target": {"project": "<ID>"}, "rows": [{"values": {"client": {"value": "North Trading"}}}]}`
- Answer: 201 `Run` / 202 `Run`

`GET /template-runs` Lists the runs of templates that you started in the last 30 days, newest first.
- Needs: templates:read + work:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{can_undo: boolean, created_at: datetime, done: int, failed: int, finished_at: datetime|null, id: uuid, kind: string, state: string, template: {id: uuid, label: string}, total: int, undo_until: datetime|null, version: int}>`

`GET /template-runs/{run_id}` Reads how far a run of a template is and what it made.
- Needs: templates:read + work:read
- Answer: 200 `Run`

`POST /template-runs/{run_id}/retry` Makes the failed rows of a run of a template again.
- Needs: templates:write + work:write
- `rows` names failed rows by `position`, each with all its `values` again. `202` means the same as for a new run.
- Body: `{rows: {position: int, start?: date|null, values?: object, project?: TemplateProject}[], cells?: "values"|"text"}`
- Answer: 200 `Run`

`POST /template-runs/{run_id}/undo` Deletes what a run of a template made, except what somebody changed since.
- Needs: templates:write + work:write
- Possible until `undo_until`, 24 hours after the end, then the answer is `409` with `undo_closed`.
- Answer: 200 `Run`

`GET /template-schedules` Lists repeating work: yours, or that of a project.
- Needs: templates:read + work:read
- Parameters: `project?: uuid, work_item?: uuid, limit?, cursor?`
  - `project`: The repeating work of this project instead of yours.
  - `work_item`: The repeating work that this work item belongs to.
- Answer: 200 `Page<TemplateSchedule>`

`POST /template-schedules` Sets up work that repeats from a template or a work item.
- Needs: templates:write + work:write
- Send either `template` or `work_item`, and either `repeat` or `after_done_days`. In `repeat.days`, 0 is Monday. `start_on` cannot be in the past.
- Body: `TemplateScheduleBody`
- Example: `{"template": "<ID>", "project": "<ID>", "repeat": {"unit": "week"}, "values": {"client": {"value": "North Trading"}}}`
- Answer: 201 `TemplateSchedule`

`POST /template-schedules/preview` Shows what the first round of repeating work would make, and makes nothing.
- Needs: templates:read + work:read
- Body: `TemplateScheduleBody`
- Answer: 200 `{plan: Plan, rows: {counts: {cycles: int, items: int, links: int, modules: int}, left_out: any[], ok: boolean, problems: any[], top: {due: date|null, kind: string, start: date|null, title: string}}[]}`

`GET /template-schedules/{schedule_id}` Reads one plan of repeating work.
- Needs: templates:read + work:read
- Answer: 200 `TemplateSchedule`

`PATCH /template-schedules/{schedule_id}` Changes, pauses or goes on with repeating work.
- Needs: templates:write + work:write
- `state` is `on` or `paused`. A new `repeat` ends `after_done_days`, and the other way round.
- Body: `{template?: uuid, work_item?: uuid|null, project?: uuid, repeat?: {unit: "day"|"week"|"month"|"year", every?: int, days?: int[]}|null, after_done_days?: int|null, ahead_days?: int, values?: {[key]: object}, start_on?: date|null, ends_on?: date|null, state?: "on"|"paused", resume_as_me?: boolean}`
- Answer: 200 `TemplateSchedule`

`DELETE /template-schedules/{schedule_id}` Deletes a plan of repeating work and keeps the work that it made.
- Needs: templates:write + work:write
- Answer: 204

`POST /template-schedules/{schedule_id}/run-now` Makes the next round of repeating work now.
- Needs: templates:write + work:write
- The round is not made again at its planned time.
- Answer: 200 `TemplateSchedule`

`POST /made-from/read` Says from which templates work items, cycles and projects were made.
- Needs: templates:read + work:read
- At most 200 IDs in all three lists together.
- Body: `{work_items?: uuid[], cycles?: uuid[], projects?: uuid[]}`
- Answer: 200 `{made: {[key]: {at: datetime, by: {display_name: string, id: uuid}, template: {id: uuid, label: string}|null, version: int|null}}}`

`GET /projects/{project_id}/imports` Lists your own imports into a project that are running or ended within a day.
- Needs: templates:read + work:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Import>`

`POST /projects/{project_id}/imports` Sends a CSV or Excel file and shows which work items it would become.
- Needs: templates:write + work:write
- The file has at most 10 MB, 5,000 rows and 100 columns. No work items are made yet, and the file is kept for 24 hours.
- Body: multipart/form-data `{file: string}`
- Answer: 201 `ProjectImport`

`GET /projects/{project_id}/imports/{import_id}` Reads how far an import is.
- Needs: templates:read + work:read
- Answer: 200 `Import`

`GET /projects/{project_id}/imports/{import_id}/problems` Downloads the problems of an import as CSV.
- Needs: templates:read + work:read
- Answer: 200 text/csv

`POST /projects/{project_id}/imports/{import_id}/review` Shows what an import would make with other choices for its columns.
- Needs: templates:write + work:write
- `columns` is `{"0": "<key from fields>"}` by the place of the column. Send all choices each time. `409` with `import_started` once it began.
- Body: `{sheet?: string|null, encoding?: "utf-8"|"utf-16"|"windows-1256"|"windows-1252"|null, separator?: ","|";"|"\t"|"|"|null, columns?: {[key]: string}|null, dates?: {[key]: "dmy"|"mdy"}, values?: {[key]: {[key]: string}}}`
- Answer: 200 `ProjectImport`

`POST /projects/{project_id}/imports/{import_id}/start` Starts an import.
- Needs: templates:write + work:write
- Send `columns`, `dates` and `values` again as in the last review. If rows have problems, `leave_out: true` is needed. The work goes on in the background: read the import until `state` is `done`. One import at a time for each person.
- Body: `{sheet?: string|null, encoding?: "utf-8"|"utf-16"|"windows-1256"|"windows-1252"|null, separator?: ","|";"|"\t"|"|"|null, columns?: {[key]: string}|null, dates?: {[key]: "dmy"|"mdy"}, values?: {[key]: {[key]: string}}, leave_out?: boolean, automations?: boolean}`
- Answer: 200 `Import`

`POST /projects/{project_id}/imports/{import_id}/undo` Deletes the work items of an import that nobody has changed since.
- Needs: templates:write + work:write
- Works only until `undo_until`, 24 hours after the end. It goes on in the background: read the import until `state` is `undone`. `kept` lists what stayed.
- Answer: 200 `Import`

### Automations

`GET /automation/examples` Lists the examples that an automation can start from.
- Needs: automations:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{graph: {edges: {from: string, port: string, to: string}[], nodes: Node[]}, group: string, key: string, needs: string[], places: string[], steps: string[], text: string, title: string}>`

`GET /automation/rules` Lists the automations of a place, or all that you manage.
- Needs: automations:read
- Rows with `flow: true` belong to `/automation/flows/{flow_id}`, the others are short ones and are changed at `/automation/rules/{rule_id}`.
- Parameters: `department?: uuid, project?: uuid, limit?, cursor?`
  - `department`: The department whose automations are meant. Either this or `project`.
  - `project`: The project whose automations are meant.
- Answer: 200 `Page<Rule>`

`GET /automation/flows/{flow_id}` Reads an automation with its steps.
- Needs: automations:read
- Answer: 200 `Flow`

`GET /automation/flows/{flow_id}/versions` Lists the versions of an automation.
- Needs: automations:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{at: datetime, by: {display_name: string, id: uuid}, live: boolean, number: int}>`

`GET /automation/catalogue` Lists the triggers and steps that an automation can have, with their fields.
- Needs: automations:read + work:read + requests:read + forms:read
- Without a place it is the whole organization.
- Parameters: `department?: uuid, project?: uuid`
  - `department`: The department whose automations are meant. Either this or `project`.
  - `project`: The project whose automations are meant.
- Answer: 200 `{groups: {key: string, label: string}[], steps: {about: string|null, available: boolean, effect: string, fields: {assignable: boolean, default: boolean|int|{amount?: int, day?: int, every?: string, everywhere?: boolean, step?: int, time?: string, unit?: string, weekdays?: int[], workdays_only?: boolean}|string|null, emails: boolean, help: string|null, item_fields: {assignable: boolean, default: string|null, emails: boolean, help: string|null, item_fields: {assignable: boolean, default: string|null, emails: boolean, help: string|null, item_fields: any[], key: string, label: string, max: int|null, min: null, options: {label: string, value: string}[], required: boolean, shown_if: null, source: null, templated: boolean, type: string}[], key: string, label: string, max: int|null, min: int|null, options: {label: string, value: string}[], required: boolean, shown_if: {about?: string[]|string, any_status?: boolean, body?: string, method?: string[], mode?: string[]|string}|null, source: any, templated: boolean, type: string}[], key: string, label: string, max: int|null, min: int|null, options: {label: string, value: string}[], required: boolean, shown_if: {about?: string[]|string, any_status?: boolean, body?: string, method?: string[], mode?: string[]|string}|null, source: string|null, templated: boolean, type: string}[], group: string, icon: string, kind: string, label: string, ports: {key: string, label: string}[], ports_from: string|null, sample: object, text: string, trigger: boolean, why: {code: string, message: string|null}|null}[]}`

`GET /automation/options` Lists what the fields of a step offer, such as states, people and request types.
- Needs: automations:read + work:read + requests:read + forms:read
- Without a place it only lists the projects and departments whose automations you manage. With one it has their `triggers`, `actions`, `states`, `people` and `fields`.
- Parameters: `department?: uuid, project?: uuid`
  - `department`: The department whose automations are meant. Either this or `project`.
  - `project`: The project whose automations are meant.
- Answer: 200 `{actions?: {kind: string, label: string, params: object}[], departments?: {id: uuid, name: string}[], fields?: {editable: boolean, id: uuid, key: string, name: string, options: {id: uuid, name: string}[], type: string}[], people?: {assignable: boolean, display_name: string, id: uuid}[], projects: {id: uuid, name: string}[], states?: {group: string, id: uuid, name: string}[], triggers?: {kind: string, label: string, params: object}[], types?: {id: uuid, name: string}[]}`

`GET /automation/flows/{flow_id}/examples` Lists recent work items or requests to try an automation with.
- Needs: automations:read + work:read + requests:read + forms:read
- At most 10, and none for a trigger that is about no work item or request.
- Parameters: `trigger: string, limit?, cursor?`
  - `trigger`: The `id` of a trigger in the `nodes` of the draft.
- Answer: 200 `Page<{code: string, id: uuid, title: string}>`

`GET /automation/flows/{flow_id}/runs` Lists the runs of an automation, newest first.
- Needs: automations:read + work:read + requests:read + forms:read
- Tests are in the list too, with `source: "test"`. Runs are kept for 90 days.
- Parameters: `status?: "running"|"waiting"|"done"|"failed"|"stopped"|"cancelled", limit?, cursor?`
  - `status`: Only runs with this status.
- Answer: 200 `Page<AutomationRun>`

`GET /automation/rules/{rule_id}/runs` Lists the runs of a classic automation, newest first.
- Needs: automations:read + work:read + requests:read + forms:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{depth: int, error: {code: string, message: string}|null, id: uuid, item: {id: uuid, ref: string}|null, outcome: string, rule_id: uuid, started_at: datetime}>`

`GET /automation/runs/{run_id}` Reads one run of an automation, step by step.
- Needs: automations:read + work:read + requests:read + forms:read
- `private: true` means that the run had the rights of somebody else, so `input` and `output` are empty.
- Answer: 200 `AutomationRun2`

`POST /automation/rules` Makes a classic automation: one trigger, conditions and actions.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- `place` is `{"project": "<ID>"}` or `{"department": "<ID>"}`, with 1 to 10 `actions`. It is off unless `state` is `on`, and it runs with your rights.
- Body: `{place: {project?: uuid, department?: uuid}, name: string, trigger: object, conditions?: object, actions: object[], state?: "on"|"paused"|"off"}`
- Example: `{"place": {"project": "<ID>"}, "name": "Urgent work", "trigger": {"kind": "created"}, "conditions": {"priority": "urgent"}, "actions": [{"kind": "notify", "to": ["assignees"], "text": "Urgent"}], "state": "on"}`
- Answer: 201 `Rule`

`PATCH /automation/rules/{rule_id}` Changes a classic automation, or switches it on or off.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- From then on it runs with your rights, and `conditions` and `actions` replace what was there. Without `state`, one that was stopped after failures is switched on again.
- Body: `{updated_at?: datetime, name?: string, trigger?: object, conditions?: object, actions?: object[], state?: "on"|"paused"|"off"}`
- Answer: 200 `Rule`

`DELETE /automation/rules/{rule_id}` Deletes a classic automation.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Answer: 204

`POST /automation/flows` Makes an automation of several steps, as a draft.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Without `place` it belongs to the whole organization. `example` takes a `key` from `GET /automation/examples`. It runs only after publishing.
- Body: `{place?: {project?: uuid, department?: uuid}, name?: string, description?: string, graph?: {nodes: AutomationNode[], edges: {from: string, port: string, to: string}[]}, example?: string}`
- Example: `{"place": {"project": "<ID>"}, "name": "Write when done", "graph": {"nodes": [{"id": "n1", "kind": "task_status_changed", "x": 0, "y": 0, "params": {"from": [], "to": ["group:completed"]}}, {"id": "n2", "kind": "send_email", "x": 260, "y": 0, "params": {"to": ["creator", {"person": "<ID>"}, "client@example.com"], "subject": "Done: {{ trigger.task.title }}", "text": "It was finished on {{ today }}."}}], "edges": [{"from": "n1", "port": "next", "to": "n2"}]}}`
- Answer: 201 `Flow`

`PATCH /automation/flows/{flow_id}` Changes the draft of an automation.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Send `updated_at` as you last read it, otherwise the answer is `409` with `changed_meanwhile`. `graph` replaces the whole draft. What runs stays the same until publishing.
- Body: `{updated_at: datetime, name?: string, description?: string, graph?: {nodes: AutomationNode[], edges: {from: string, port: string, to: string}[]}}`
- Answer: 200 `Flow`

`DELETE /automation/flows/{flow_id}` Deletes an automation.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Answer: 204

`POST /automation/flows/{flow_id}/publish` Publishes the draft of an automation, so that it runs from now on.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Needs `updated_at` as you last read it. The automation is on afterwards unless `state` is `off`, and it runs with your rights. When something is missing, `has_problems` comes with `problems`.
- Body: `{updated_at: datetime, state?: "on"|"off"}`
- Example: `{"updated_at": "2026-05-25T09:00:00.123456Z"}`
- Answer: 200 `Flow`

`POST /automation/flows/{flow_id}/run` Starts an automation by hand.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Works only while the automation is on and has a trigger `manual`, otherwise the answer is `409` with `not_by_hand`. `input` has the values for the `inputs` of that trigger. Follow it with `GET /automation/runs/{run_id}`.
- Body: `{trigger?: string, input?: object}`
- Example: `{"input": {"name": "Omar", "first_day": "2026-06-01"}}`
- Answer: 201 `AutomationRun`

`POST /automation/flows/{flow_id}/state` Switches an automation on or off.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- `state` is `on`, `paused` or `off`. Only a published automation can be switched on.
- Body: `{state: "on"|"paused"|"off", updated_at?: datetime}`
- Example: `{"state": "paused"}`
- Answer: 200 `Flow`

`POST /automation/flows/{flow_id}/test` Runs the draft of an automation as a test, and changes nothing unless you ask for it.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Needs `updated_at` as you last read it, and `item` from `GET /automation/flows/{flow_id}/examples` when the trigger is about a work item or a request. With `preview: false` it really changes things. The result is in `GET /automation/runs/{run_id}`.
- Body: `{updated_at: datetime, preview?: boolean, trigger?: string, until?: string, item?: uuid, input?: object}`
- Answer: 201 `AutomationRun`

`POST /automation/flows/{flow_id}/versions/{number}/restore` Makes an earlier version of an automation its draft.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Needs `updated_at` as you last read it. The restored version runs only after publishing.
- Body: `{updated_at: datetime}`
- Answer: 200 `Flow`

`POST /automation/runs/{run_id}/again` Runs an automation again with what set it off.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Makes a new run with its own `id`, with the version that is published now. Only for runs that had your rights.
- Answer: 201 `AutomationRun`

`POST /automation/runs/{run_id}/cancel` Stops a run of an automation that has not ended yet.
- Needs: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- Answer: 200 `AutomationRun2`

### Clients

`GET /clients` Lists the clients that you can open.
- Needs: clients:read
- Parameters: `archived?: "1", limit?, cursor?`
  - `archived`: With `1`, also the clients in the archive.
- Answer: 200 `Page<{archived_at: datetime|null, contacts: int, id: uuid, logo_url: string|null, name: string, projects: int}> & {can: string[]}`

`POST /clients` Adds a client.
- Needs: clients:write
- Body: `{name: string, notes?: string, contacts?: {name: string, role?: string, email?: email, phone?: string, note?: string}[]}`
- Example: `{"name": "North Trading", "contacts": [{"name": "Omar", "email": "omar@example.com"}]}`
- Answer: 201 `Client`

`GET /clients/choices` Lists the clients that a project can have.
- Needs: clients:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{archived_at: datetime|null, id: uuid, logo_url: string|null, name: string}>`

`GET /clients/{client_id}` Reads a client with its contacts and projects.
- Needs: clients:read
- Answer: 200 `Client`

`PATCH /clients/{client_id}` Changes a client.
- Needs: clients:write
- `contacts` replaces the whole list.
- Body: `{name?: string, notes?: string, contacts?: {name: string, role?: string, email?: email, phone?: string, note?: string}[]}`
- Answer: 200 `Client`

`DELETE /clients/{client_id}` Deletes a client that has no projects.
- Needs: clients:write
- Otherwise the answer is `409` with `client_has_projects`.
- Answer: 204

`POST /clients/{client_id}/archive` Archives a client.
- Needs: clients:write
- Answer: 200 `Client`

`POST /clients/{client_id}/restore` Brings a client back from the archive.
- Needs: clients:write
- Answer: 200 `Client`

`GET /projects/{project_id}/clients` Lists the clients of a project.
- Needs: clients:read
- Answer: 200 `{can: string[], clients: {archived_at: datetime|null, id: uuid, logo_url: string|null, name: string}[]}`

`PUT /projects/{project_id}/clients` Changes which clients a project has.
- Needs: clients:write
- `clients` replaces the whole list. An archived client cannot be added.
- Body: `{clients: uuid[]}`
- Answer: 200 `{can: string[], clients: {archived_at: datetime|null, id: uuid, logo_url: string|null, name: string}[]}`

`GET /clients/{client_id}/logo` Downloads the logo of a client.
- Needs: clients:read + files:read
- Answer: 200 image/png

`PUT /clients/{client_id}/logo` Gives a client a logo.
- Needs: clients:write + files:write
- A photo or an SVG of at most 1 MB.
- Body: multipart/form-data `{logo: string}`
- Answer: 200 `Client`

`DELETE /clients/{client_id}/logo` Deletes the logo of a client.
- Needs: clients:write + files:write
- Answer: 200 `Client`

`GET /projects/{project_id}/reports` Lists the client reports of a project.
- Needs: clients:read + work:read + time:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Report> & {can: string[], clients?: {archived_at: datetime|null, id: uuid, logo_url: string|null, name: string}[], last?: {plan: ProjectPlan, progress: ProjectPlan}, phases?: {cycle: boolean, estimates: boolean, module: boolean}, project?: {ends: date, health: {chosen: {at: datetime, by: string|null, reason: string}|null, reasons: any[], status: string, suggested: string}, name: string, starts: date}, today?: date}`

`POST /projects/{project_id}/reports` Makes a PDF report about a project for a client.
- Needs: clients:write + work:write + time:write
- Made in the background: read `GET /reports/{report_id}` until `state` is `ready` or `failed`. `sections` of the kind `plan`: `summary`, `milestones`, `timeline`, `tasks`; of the kind `progress`: `status`, `done`, `next`, `risks`, `milestones`, `cards`, `budget`. `client` has to be a client of the project.
- Body: `ReportBody`
- Example: `{"kind": "progress", "title": "May", "locale": "en", "sections": ["status", "done", "next"]}`
- Answer: 202 `Report`

`POST /projects/{project_id}/reports/preview` Shows what a client report would hold, and keeps nothing.
- Needs: clients:read + work:read + time:read
- The answer is the PDF itself, with at most 40 work items.
- Body: `ReportBody`
- Answer: 200 application/pdf

`GET /projects/{project_id}/reports/widgets` Lists the widgets of your dashboards that a client report can include.
- Needs: clients:read + work:read + time:read
- Their `id` goes into `cards` of a report with the section `cards`. The list is empty when the token does not have the area `dashboards`.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{name: string, widgets: {id: uuid, kind: string, title: string}[]}>`

`GET /reports/{report_id}` Reads whether a client report is ready.
- Needs: clients:read + work:read + time:read
- Answer: 200 `Report`

`DELETE /reports/{report_id}` Deletes a client report.
- Needs: clients:write + work:write + time:write
- Answer: 204

`POST /reports/{report_id}/again` Makes a client report again with the numbers of today.
- Needs: clients:write + work:write + time:write
- Makes a new report with its own `id`, and the old one stays.
- Answer: 202 `Report`

`GET /reports/{report_id}/file` Downloads a client report as a PDF.
- Needs: clients:read + work:read + time:read
- Answers `404` until `state` is `ready`.
- Parameters: `open?: "1"`
  - `open`: With `1`, a browser shows it instead of saving it.
- Answer: 200 application/pdf

### People and departments

`GET /members` Lists the people who work here.
- Needs: people:read
- `id` is the ID of the membership and `member.id` that of the person, which the other addresses take.
- Parameters: `include_inactive?: string, search?: string, limit?, cursor?`
  - `include_inactive`: With any value, also people who do not work here any more, if you manage people.
  - `search`: The words to look for.
- Answer: 200 `Page<Member2>`

`GET /invitations` Lists the open invitations.
- Needs: people:read
- Expired ones are in the list too, with `pz.expired`.
- Parameters: `search?: string, limit?, cursor?`
  - `search`: The words to look for.
- Answer: 200 `Page<{accepted: boolean, created_at: datetime, created_by: uuid|null, email: string, id: uuid, message: string|null, pz: {expired: boolean, expires_at: datetime|null}, responded_at: datetime|null, role: int, updated_at: datetime}>`

`DELETE /invitations/{invitation_id}` Takes back an invitation.
- Needs: people:write
- Answer: 204

`GET /me/project-roles` Reads which role you have in each project.
- Needs: people:read
- The answer is `{"<ID of the project>": number}`: 20 is manager, 15 editor, 5 reader.
- Answer: 200 `{[key]: int}`

`GET /people/{user_id}` Reads a person with their manager, language, departments and teams.
- Needs: people:read
- `departments` and `teams` are only there if you manage people.
- Answer: 200 `People`

`POST /people/{user_id}/deactivate` Ends the access of a person, or first says what depends on them.
- Needs: people:write
- Without `confirm: true` it changes nothing and answers `200` with `open_requests` and `pending_approvals`. With it the answer is `204`.
- Body: `{confirm?: boolean}`
- Answer: 200 `{open_requests: int, pending_approvals: int}` / 204

`GET /people/{user_id}/hours` Reads how many hours a week a person works.
- Needs: people:read
- `rows` has the newest first, each valid from `starts_on`. `hours_per_week: null`, or no row, means the hours of the organization.
- Answer: 200 `{rows: {hours_per_week: number|null, starts_on: date}[]}`

`PUT /people/{user_id}/hours` Changes how many hours a week a person works.
- Needs: people:write
- Valid from `starts_on` on; what was planned for later days is deleted. `null` stands for the hours of the organization.
- Body: `{hours_per_week: number|string|null, starts_on: date}`
- Example: `{"hours_per_week": 30, "starts_on": "2026-06-01"}`
- Answer: 200 `{rows: {hours_per_week: number|null, starts_on: date}[]}`

`GET /people/{user_id}/leave` Reads the leave of a person and who decides meanwhile.
- Needs: people:read
- Answer: 200 `{leave: {decides: {display_name: string, id: uuid}, ends_on: date|null, now: boolean, stand_in: {display_name: string, id: uuid}, starts_on: date}}`

`PUT /people/{user_id}/leave` Enters or changes the leave of a person.
- Needs: people:write
- There is only one leave that is not over: a new one takes the place of the current or next one. Without `stand_in` nobody decides meanwhile.
- Body: `{starts_on: date, ends_on: date, stand_in?: uuid|null, reason?: string}`
- Answer: 200 `{leave: {decides: {display_name: string, id: uuid}|null, ends_on: date|null, now: boolean, stand_in: {display_name: string, id: uuid}|null, starts_on: date}}`

`DELETE /people/{user_id}/leave` Ends the leave of a person.
- Needs: people:write
- Also takes back a leave that has not begun.
- Answer: 200 `{leave: {decides: {display_name: string, id: uuid}|null, ends_on: date, now: boolean, stand_in: {display_name: string, id: uuid}|null, starts_on: date}|null}`

`GET /people/away` Lists who is away today and until when.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{id: uuid, until: date|null}>`

`GET /departments` Lists the departments that you are in or manage.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{code: string, id: uuid, member_count: int, name: {ar: string, en: string, label: string}}>`

`POST /departments` Makes a department.
- Needs: people:write
- `code` cannot be changed later. Members of the department get the role to read its projects.
- Body: `{name: {en?: string, ar?: string}, code: string}`
- Example: `{"name": {"en": "Marketing", "ar": "التسويق"}, "code": "MKT"}`
- Answer: 201 `{code: string, id: uuid, member_count: int, name: {ar: string, en: string, label: string}}`

`GET /departments/{department_id}` Reads a department with its folders.
- Needs: people:read
- Answer: 200 `{can: string[], code: string, folders: {id: uuid, name: {en: string, ar: string, label: string}}[], id: uuid, member_count: int, name: {ar: string, en: string, label: string}}`

`PATCH /departments/{department_id}` Changes the names of a department.
- Needs: people:write
- `name` replaces both names: send `en` and `ar`.
- Body: `{name: {en?: string, ar?: string}}`
- Answer: 200 `{code: string, id: uuid, member_count: int, name: {ar: string, en: string, label: string}}`

`GET /departments/{department_id}/members` Lists the members of a department.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{display_name: string, id: uuid}>`

`GET /teams` Lists the teams that you are in, lead or manage.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{can_ask: boolean, department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}|null, id: uuid, leads: {display_name: string, id: uuid}[], member_count: int, name: {ar: string, en: string, label: string}, waiting?: int}>`

`POST /teams` Makes a team.
- Needs: people:write
- Without `department` it is a team of the organization. `can_ask` says whether people can ask to join: usually yes for a team of a department and no for one of the organization.
- Body: `{name: {en?: string, ar?: string}, department?: uuid|null, can_ask?: boolean}`
- Example: `{"name": {"en": "Design", "ar": "التصميم"}, "department": "<ID>"}`
- Answer: 201 `Team`

`GET /teams/joinable` Lists the teams that you can ask to join.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{asked: boolean, can_ask: boolean, department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}, id: uuid, member_count: int, name: {ar: string, en: string, label: string}}>`

`GET /teams/{team_id}` Reads a team: its names, its department and how many members it has.
- Needs: people:read
- `can_ask` says whether people can ask to join. `waiting`, for those who decide, is how many ask.
- Answer: 200 `Team`

`PATCH /teams/{team_id}` Changes a team: its names, its department or whether people can ask to join.
- Needs: people:write
- `name` replaces both names: send `en` and `ar`.
- Body: `{name?: {en?: string, ar?: string}, department?: uuid|null, can_ask?: boolean}`
- Answer: 200 `Team`

`DELETE /teams/{team_id}` Deletes a team that nothing uses any more.
- Needs: people:write
- Answer: 204

`GET /teams/{team_id}/members` Lists the members of a team and who leads it.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{display_name: string, id: uuid, is_lead: boolean}>`

`GET /teams/{team_id}/join-requests` Lists who asks to join a team.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<JoinRequest>`

`POST /teams/{team_id}/join-requests` Asks to join a team.
- Needs: people:write
- Answer: 201 `JoinRequest`

`POST /teams/{team_id}/join-requests/{join_id}/decline` Declines that a person joins a team.
- Needs: people:write
- Answer: 200 `JoinRequest`

`GET /me/teams` Lists the teams that you are in.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{can_ask: boolean, department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}, id: uuid, is_lead: boolean, member_count: int, name: {ar: string, en: string, label: string}, waiting?: int}>`

`GET /me/join-requests` Lists the teams that you asked to join and that have not answered yet.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{asked_at: datetime, display_name: string, email: string, has_account: boolean, id: uuid, person: {display_name: string, email: string, id: uuid}, since: datetime, state: string, team: {id: uuid, name: {ar: string, en: string, label: string}}, via: string}>`

`GET /me/leave` Reads your own leave and who decides meanwhile.
- Needs: people:read
- Answer: 200 `{leave: {decides: {display_name: string, id: uuid}, ends_on: date|null, now: boolean, stand_in: {display_name: string, id: uuid}, starts_on: date}|null}`

`PUT /me/leave` Enters or changes your own leave.
- Needs: people:write
- There is only one leave that is not over: a new one takes the place of the current or next one. Without `stand_in` nobody decides meanwhile.
- Body: `{starts_on: date, ends_on: date, stand_in?: uuid|null, reason?: string}`
- Example: `{"starts_on": "2026-07-05", "ends_on": "2026-07-16", "stand_in": "<ID>"}`
- Answer: 200 `{leave: {decides: {display_name: string, id: uuid}|null, ends_on: date|null, now: boolean, stand_in: {display_name: string, id: uuid}|null, starts_on: date}}`

`DELETE /me/leave` Ends your own leave.
- Needs: people:write
- Also takes back a leave that has not begun.
- Answer: 200 `{leave: {decides: {display_name: string, id: uuid}|null, ends_on: date, now: boolean, stand_in: {display_name: string, id: uuid}|null, starts_on: date}|null}`

`GET /audience-options` Lists all teams and departments with the IDs of their members, to share something with them.
- Needs: people:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{id: uuid, kind: string, label: string, members: uuid[]}>`

`GET /teams/{team_id}/usage` Lists where a team is used, for example in roles, docs and forms.
- Needs: people:read + work:read + docs:read + requests:read + forms:read + dashboards:read + templates:read
- Parameters: `roles?: "1"`
  - `roles`: With `1`, only the roles that the team has.
- Answer: 200 `{hidden: {project?: int}, uses: {kind: string, label: string, place: {department?: uuid, organization?: boolean, project?: uuid}, role: string}[]}`

`GET /departments/{department_id}/home` Reads the home page of a department: its text, projects, docs and request types.
- Needs: people:read + docs:read + requests:read
- Answer: 200 `Home`

`PUT /departments/{department_id}/home` Changes the home page of a department.
- Needs: people:write + docs:write + requests:write
- `about`, `links` and `pins` all replace what was there. `pins` are IDs of docs in projects of the department.
- Body: `{about: {en?: string, ar?: string}, links: {title_en?: string, title_ar?: string, url: string}[], pins: uuid[]}`
- Answer: 200 `Home`

### Roles and access

`GET /roles` Lists the roles with what they allow.
- Needs: access:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Role> & {meta: {permissions: {acts_on: string[], direct: boolean, key: string, tier: int|null}[]}}`

`POST /roles` Makes a role.
- Needs: access:write
- `permissions` takes keys from `meta.permissions` of `GET /roles`.
- Body: `{name: {en?: string, ar?: string}, permissions?: string[]}`
- Example: `{"name": {"en": "Reviewer", "ar": "مراجع"}, "permissions": ["<key>"]}`
- Answer: 201 `Role`

`PATCH /roles/{role_id}` Changes a role and what it allows.
- Needs: access:write
- `permissions` replaces the whole list. Built-in roles (`is_builtin`) answer `409` with `builtin_role`.
- Body: `{name?: {en?: string, ar?: string}, permissions?: string[], reason?: string}`
- Answer: 200 `Role`

`GET /grants` Lists who has which role in a place, and where it comes from.
- Needs: access:read
- `roles` has those that you can give there.
- Parameters: `for?: "service_account", place: string, limit?, cursor?`
  - `for`: With `service_account`, `roles` has only the roles that a service account can get.
  - `place`: The place, as JSON: `{"organization": true}`, `{"department": "<ID>"}`, `{"folder": "<ID>"}`, `{"project": "<ID>"}` or `{"type": "<ID>"}`.
- Answer: 200 `Page<Grant> & {can: string[], place: {above: {id: any, kind: string, label: string}[], id: uuid, kind: string, label: string|null}, roles: {id: uuid, key: string, meaning: string, name: {ar: string, en: string, label: string}}[]}`

`POST /grants` Gives a person, a team, a department or everybody a role in a place.
- Needs: access:write
- `place` is written as in `GET /grants`. `audience` is a list of `{"kind", "id"}` with the kind `person`, `team` or `department`, or `{"kind": "everyone"}`.
- Body: `{place: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}, reason?: string, role: uuid, audience: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[]}`
- Example: `{"role": "<ID>", "place": {"project": "<ID>"}, "audience": [{"kind": "team", "id": "<ID>"}]}`
- Answer: 201 `Grant`

`PATCH /grants/{grant_id}` Changes which role was given.
- Needs: access:write
- Body: `{reason?: string, role: uuid}`
- Answer: 200 `Grant`

`DELETE /grants/{grant_id}` Takes a role away again.
- Needs: access:write
- Everybody in its `audience` loses the role.
- Body: `{reason?: string}`
- Answer: 204

`GET /access/explain` Says why a person can open a place.
- Needs: access:read
- Send either `place` or `item`. Empty `reasons` mean no access.
- Parameters: `item?: uuid, person: uuid, place?: string`
  - `item`: The ID of a work item. Either this or `place`.
  - `person`: The person to ask about.
  - `place`: The place, as JSON: `{"organization": true}`, `{"department": "<ID>"}`, `{"folder": "<ID>"}`, `{"project": "<ID>"}` or `{"type": "<ID>"}`.
- Answer: 200 `{reasons: {by: {display_name: string, id: uuid}|null, grant: uuid, kind: string, label: string|null, place: {department?: uuid, organization?: boolean, project?: uuid}, role: {id: uuid, key: string|null, name: {ar: string, en: string, label: string}}, since: datetime, until: string|null, via: {id?: uuid, kind: string, label: string}}[]}`

`GET /places` Lists the names of all departments and projects.
- Needs: access:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{id: uuid, kind: string, label: string}>`

`POST /projects/{project_id}/members` Adds people or teams to a project with a role.
- Needs: access:write
- Send either `members`, each with `member_id` and `role`, or for a team or a department `audience` (`kind`, `id`) with `role` beside it. `role` cannot be left out. It is the ID of a role, or 5, 15 or 20 for reader, editor and manager.
- Body: `{members?: {member_id: uuid, role: int|string}[], audience?: {kind: "person"|"team"|"department", id: uuid}, role?: int|string, reason?: string}`
- Example: `{"members": [{"member_id": "<ID>", "role": 15}]}`
- Answer: 201 `Page<{created_at: datetime, id: uuid, member: uuid, original_role: int, project: uuid, pz: {name?: string, roles: {id: uuid, key: string, name: {ar: string, en: string, label: string}}[], via: {id: uuid, kind: string, label: string, role: uuid}[]}, role: int}>`

`PATCH /projects/{project_id}/members/{membership_id}` Changes the role of a member of a project.
- Needs: access:write
- `role` replaces all roles that the person has here by name; those through a team or a department stay. It is the ID of a role, or 5, 15 or 20.
- Body: `{reason?: string, role: int|string}`
- Answer: 200 `{comment: string|null, created_at: datetime, created_by: uuid|null, id: uuid, is_active: boolean, member: ActorDetail, project: ProjectDetail, pz: {name?: string, roles: {id: uuid, key: string, name: {ar: string, en: string, label: string}}[], via: {id: uuid, kind: string, label: string, role: uuid}[]}, role: int, sort_order: number, updated_at: datetime, updated_by: uuid|null}`

`DELETE /projects/{project_id}/members/{membership_id}` Takes a member out of a project.
- Needs: access:write
- Access through a team or a department stays. If there is nothing else, the answer is `409` with `access_through_team`.
- Answer: 204

`PATCH /people/{user_id}` Changes the manager, the departments or the teams of a person.
- Needs: access:write + people:write
- `departments` and `teams` replace the whole lists.
- Body: `{manager?: uuid|null, locale?: "en"|"ar", departments?: uuid[], teams?: uuid[], reason?: string}`
- Answer: 200 `People`

`POST /people/{user_id}/reactivate` Lets a person who left come back with the access from before.
- Needs: access:write + people:write
- Answer: 204

`POST /departments/{department_id}/members` Adds a person to a department.
- Needs: access:write + people:write
- Body: `{person: uuid, reason?: string}`
- Example: `{"person": "<ID>"}`
- Answer: 204

`DELETE /departments/{department_id}/members` Takes a person out of a department.
- Needs: access:write + people:write
- The `person` stands in the body here too.
- Body: `{person: uuid, reason?: string}`
- Answer: 204

`POST /teams/{team_id}/members` Adds a person to a team.
- Needs: access:write + people:write
- Body: `{person: uuid, reason?: string}`
- Example: `{"person": "<ID>"}`
- Answer: 204

`PATCH /teams/{team_id}/members` Makes a member a lead of the team, or no lead any more.
- Needs: access:write + people:write
- Body: `{person: uuid, is_lead: boolean}`
- Answer: 204

`DELETE /teams/{team_id}/members` Takes a person out of a team.
- Needs: access:write + people:write
- The `person` stands in the body here too.
- Body: `{person: uuid, reason?: string}`
- Answer: 204

`POST /teams/{team_id}/join-requests/{join_id}/approve` Lets a person who asked join a team.
- Needs: access:write + people:write
- A person without an account gets an invitation instead.
- Answer: 200 `JoinRequest`

`PATCH /members/{membership_id}` Changes the manager of a person.
- Needs: access:write + people:write
- Send `{"pz": {"manager": "<ID of the person>"}}`, or null for nobody. `POST /people/{user_id}/deactivate` ends the access of a person.
- Body: `{reason?: string, pz?: {manager?: uuid|null}}`
- Answer: 200 `Member2`

`PUT /places` Moves a project, a list, a folder or a type of request to another place in the tree.
- Needs: access:write + work:write
- `department` has to be sent, and `null` takes it out of every department. If access, statuses or labels change, the `token` of `GET /places/preview` is needed, otherwise the answer is `409` with `preview_changed` and the preview in `details`.
- Body: `{department: uuid|null, folder?: uuid|null, kind: "folder"|"project"|"list"|"type", id: uuid, status_map?: {[key]: {[key]: uuid}}, token?: string, reason?: string, before?: uuid|null}`
- Example: `{"kind": "project", "id": "<ID>", "department": "<ID>", "folder": null}`
- Answer: 204

`GET /places/preview` Shows who could open what after a move, and moves nothing.
- Needs: access:read + work:read
- Without `department` it shows the move out of every department. Send its `token` with `PUT /places`.
- Parameters: `before?: uuid, department?: uuid, folder?: uuid, id: uuid, kind: "folder"|"project"|"list"|"type"`
  - `before`: Before which one it would stand.
  - `department`: The department where it would be. Without it: out of every department.
  - `folder`: The folder where it would be.
  - `id`: Its ID.
  - `kind`: What would move.
- Answer: 200 `{gain: {role: {key: string, name: string}, source: {kind: string, place: string}, who: {id: uuid, kind: string, label: string, people: int}}[], gain_people: int, keep: {role: {key: string, name: string}, source: {kind: string, place: string}, who: {id: uuid, kind: string, label: string, people: int}}[], keep_people: int, labels: {arrive: {id: uuid, label: string, project: {id: uuid, label: string}}[], go: {id: uuid, label: string, project: {id: uuid, label: string}}[], stay: any[]}|null, lose: {role: {key: string, name: string}, source: {kind: string, place: string}, who: {id: uuid, kind: string, label: string, people: int}}[], lose_people: int, statuses: {map: {from: {group: string, id: uuid, label: string}, items: int, project: {id: uuid, label: string}, to: {group: string, id: uuid, label: string}|null}[], options: {group: string, id: uuid, label: string}[], set: {id: uuid, label: string}, tokens: {[key]: string}}|null, token: string, told: {id: uuid, kind: string, label: string}[]}`

### Personal

`GET /me/personal-tasks` Lists your personal tasks.
- Needs: personal:read
- Of the finished ones only the last 100.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<PersonalTask>`

`POST /me/personal-tasks` Makes a personal task that only you can see.
- Needs: personal:write
- In `repeat.days`, 0 is Monday and 6 is Sunday.
- Body: `{title: string, notes?: string, due_on?: date|null, priority?: "urgent"|"high"|"medium"|"low"|"none", checklist?: {text: string, done?: boolean}[], remind_at?: datetime|null, repeat?: {unit: "day"|"week"|"month"|"year", every?: int, days?: int[]}|null, done?: boolean}`
- Example: `{"title": "Call the print shop", "due_on": "2026-05-31"}`
- Answer: 201 `PersonalTask`

`PATCH /me/personal-tasks/{task_id}` Changes a personal task or marks it as done.
- Needs: personal:write
- `done: true` marks it as done, and a task with `repeat` then makes the next one. `checklist` replaces the whole list.
- Body: `{title?: string, notes?: string, due_on?: date|null, priority?: "urgent"|"high"|"medium"|"low"|"none", checklist?: {text: string, done?: boolean}[], remind_at?: datetime|null, repeat?: {unit: "day"|"week"|"month"|"year", every?: int, days?: int[]}|null, done?: boolean}`
- Answer: 200 `PersonalTask`

`DELETE /me/personal-tasks/{task_id}` Deletes a personal task.
- Needs: personal:write
- Answer: 204

`GET /me/notification-preferences` Reads about what you get a notice in the app and by email.
- Needs: personal:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<NotificationPreference>`

`PUT /me/notification-preferences` Changes about what you get a notice in the app and by email.
- Needs: personal:write
- `results` needs only the kinds that change; the others stay. Where `in_app` is null it cannot be changed, and `email` only where `email_state` is `optional`.
- Body: `{results: {kind: string, in_app?: boolean|null, email?: boolean}[]}`
- Answer: 200 `Page<NotificationPreference>`

`POST /me/personal-tasks/{task_id}/move` Turns a personal task into a work item of a project.
- Needs: personal:write + work:write
- The personal task is gone afterwards and cannot come back. One that is done is refused.
- Body: `{project_id: uuid}`
- Answer: 201 `{id: uuid, project_id: uuid, sequence_id: int}`

`GET /me/stickies` Lists your stickies.
- Needs: personal:read
- Parameters: `pinned?: "true"|"false", query?: string, search?: string, limit?, cursor?`
  - `pinned`: Only the pinned ones, or only the others.
  - `query`: Words that the sticky has.
  - `search`: The words to look for.
- Answer: 200 `Page<Sticky>`

`POST /me/stickies` Makes a sticky.
- Needs: personal:write
- Body: `StickyBody`
- Example: `{"description_html": "<p>Banner sizes</p>"}`
- Answer: 201 `Sticky`

`PATCH /me/stickies/{sticky_id}` Changes a sticky.
- Needs: personal:write
- Body: `StickyBody`
- Answer: 200 `Sticky`

`DELETE /me/stickies/{sticky_id}` Deletes a sticky.
- Needs: personal:write
- Answer: 204

`GET /me/quick-links` Lists your quick links.
- Needs: personal:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<QuickLink>`

`POST /me/quick-links` Adds a quick link.
- Needs: personal:write
- Body: `{title?: string|null, url: string}`
- Answer: 201 `QuickLink`

`PATCH /me/quick-links/{link_id}` Changes a quick link.
- Needs: personal:write
- Body: `{title?: string|null, url?: string}`
- Answer: 200 `QuickLink`

`DELETE /me/quick-links/{link_id}` Deletes a quick link.
- Needs: personal:write
- Answer: 204

`GET /me/notifications` Lists the notices in your inbox, without those about mentions of you.
- Needs: personal:read + work:read + requests:read
- Parameters: `archived?: "true"|"false", mentioned?: "true", order_by?: string, read?: "true"|"false", snoozed?: "true"|"false", type?: string, limit?, cursor?`
  - `archived`: With `true`, the ones in the archive.
  - `mentioned`: With `true`, only where somebody mentions you.
  - `order_by`: The field to sort by, with `-` before it for the other direction.
  - `read`: Only read ones or only unread ones.
  - `snoozed`: With `true`, the snoozed ones.
  - `type`: Only notices of these kinds, with commas between them: about work items that are `assigned` to you, `created` by you or `subscribed` by you, or about `requests`.
- Answer: 200 `Page<{archived_at: datetime|null, created_at: datetime, created_by: uuid|null, data: {issue?: {id: uuid, identifier: string, name: string, sequence_id: int}, issue_activity?: {field: string|null, id: uuid, new_value: string|null, verb: string}, pz?: {kind: string, open: {id?: uuid, page?: string, type: string}|null, text: string, title: string, until_done?: boolean}}|null, entity_identifier: uuid|null, entity_name: string, id: uuid, is_inbox_issue?: boolean, is_intake_issue?: boolean, is_mentioned_notification?: boolean, message: string|null, message_html: string, message_stripped: string|null, project: uuid|null, read_at: datetime|null, receiver: uuid, sender: string, snoozed_till: datetime|null, title: string, triggered_by: uuid|null, triggered_by_details: ActorDetail|null, updated_at: datetime, updated_by: uuid|null}>`

`GET /me/notifications/unread` Counts your unread notices.
- Needs: personal:read + work:read + requests:read
- `total_unread_notifications_count` leaves out mentions, which are in `mention_unread_notifications_count`.
- Answer: 200 `{mention_unread_notifications_count: int, total_unread_notifications_count: int}`

`POST /me/notifications/mark-all-read` Marks the notices in your inbox as read, but not the archived ones.
- Needs: personal:write + work:write + requests:write
- `type` (`assigned`, `created`, `watching` or `requests`) marks only these. The archived ones need `archived: true`.
- Body: `{type?: "all"|"assigned"|"created"|"watching"|"requests", archived?: boolean, snoozed?: boolean}`
- Answer: 200 `{message: string|null}`

`PATCH /me/notifications/{notification_id}` Snoozes a notice until later.
- Needs: personal:write + work:write + requests:write
- `snoozed_till: null` ends the snooze.
- Body: `{snoozed_till: datetime|null}`
- Answer: 200 `Notification`

`POST /me/notifications/{notification_id}/read` Marks a notice as read.
- Needs: personal:write + work:write + requests:write
- Answer: 200 `Notification`

`DELETE /me/notifications/{notification_id}/read` Marks a notice as unread.
- Needs: personal:write + work:write + requests:write
- Answer: 200 `Notification`

`POST /me/notifications/{notification_id}/archive` Archives a notice.
- Needs: personal:write + work:write + requests:write
- Answer: 200 `Notification`

`DELETE /me/notifications/{notification_id}/archive` Brings a notice back from the archive.
- Needs: personal:write + work:write + requests:write
- Answer: 200 `Notification`

`GET /me/recent` Lists the projects, work items and docs that you opened last.
- Needs: personal:read + work:read + docs:read
- At most 20, sorted by when they were first opened: sort by `visited_at` for the last ones.
- Parameters: `entity_name?: "issue"|"page"|"project", limit?, cursor?`
  - `entity_name`: Only this kind: `issue` is a work item and `page` a doc.
- Answer: 200 `Page<{entity_data: {assignees?: uuid[], id: uuid, identifier?: string, logo_props?: object, name: string, owned_by?: uuid, priority?: string, project_id?: uuid, project_identifier?: string, project_members?: uuid[], sequence_id?: int, state?: uuid, type?: any}|null, entity_identifier: uuid|null, entity_name: string, id: uuid, visited_at: datetime}>`

`GET /me/favorites` Lists your favorites and their folders, but not what is in the folders.
- Needs: personal:read + work:read + docs:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Favorite>`

`POST /me/favorites` Adds something to your favorites, or makes a folder for them.
- Needs: personal:write + work:write + docs:write
- `entity_type` is `project`, `cycle`, `module`, `view`, `page` (a doc) or `issue` (a work item), with `entity_identifier` and `project_id`. A folder has `entity_type: "folder"`, `is_folder: true` and a `name`.
- Body: `{entity_type: string, entity_identifier?: uuid|null, name?: string|null, is_folder?: boolean, sequence?: number, parent?: uuid|null, project_id?: uuid}`
- Example: `{"entity_type": "project", "entity_identifier": "<ID>", "project_id": "<ID>"}`
- Answer: 200 `Favorite`

`PATCH /me/favorites/{favorite_id}` Changes a favorite: its name, its folder or its place.
- Needs: personal:write + work:write + docs:write
- Body: `{entity_type?: string, entity_identifier?: uuid|null, name?: string|null, is_folder?: boolean, sequence?: number, parent?: uuid|null}`
- Answer: 200 `Favorite`

`DELETE /me/favorites/{favorite_id}` Takes something out of your favorites.
- Needs: personal:write + work:write + docs:write
- With a folder goes everything that is in it.
- Answer: 204

`GET /me/favorites/{favorite_id}/group` Lists what is in a folder of your favorites.
- Needs: personal:read + work:read + docs:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Favorite>`

`GET /me/account` Reads your account: name, email, picture and time zone.
- Needs: personal:read
- Answer: 200 `{avatar: string, avatar_url: string|null, cover_image: string|null, cover_image_url: string|null, date_joined: datetime, display_name: string, email: string, first_name: string, id: uuid, is_active: boolean, is_bot: boolean, is_email_verified: boolean, is_password_autoset: boolean, last_login_medium: string, last_login_time: datetime|null, last_name: string, user_timezone: string, username: string}`

`PATCH /me/account` Changes your name, picture or time zone.
- Needs: personal:write
- Body: `{display_name?: string, first_name?: string, last_name?: string, avatar_asset?: uuid|null, cover_image_asset?: uuid|null, user_timezone?: string}`
- Answer: 200 `{avatar: string, avatar_asset: uuid|null, cover_image: string|null, cover_image_asset: uuid|null, created_at: datetime, date_joined: datetime, display_name: string, email: string, first_name: string, id: uuid, is_active: boolean, is_bot: boolean, is_email_verified: boolean, is_password_autoset: boolean, last_active: datetime, last_login: datetime, last_login_medium: string, last_login_time: datetime|null, last_name: string, mobile_number: string|null, updated_at: datetime, user_timezone: string, username: string}`

`GET /me/profile` Reads your settings, such as language and theme.
- Needs: personal:read
- In `start_of_the_week`, 0 is Sunday and 6 is Saturday.
- Answer: 200 `Profile`

`PATCH /me/profile` Changes your settings, such as language and theme.
- Needs: personal:write
- In `start_of_the_week`, 0 is Sunday and 6 is Saturday.
- Body: `{theme?: object, is_app_rail_docked?: boolean, notification_view_mode?: "full"|"compact", is_smooth_cursor_enabled?: boolean, language?: string, start_of_the_week?: 0|1|2|3|4|5|6, background_color?: string}`
- Answer: 200 `Profile`

### Files

`GET /projects/{project_id}/work-items/{work_item_id}/attachments` Lists the attachments of a work item.
- Needs: files:read + work:read; also for limited tokens
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<Attachment>`

`POST /projects/{project_id}/work-items/{work_item_id}/attachments` Says where to send a file that is to be attached to a work item.
- Needs: files:write + work:write; also for limited tokens
- Body: `{name: string, type: string, size: int}`
- Example: `{"name": "plan.pdf", "type": "application/pdf", "size": 48213}`
- Answer: 200 `{asset_id: uuid, asset_url: string, attachment: Attachment, upload_data: {fields: object, url: string}}`

`GET /projects/{project_id}/work-items/{work_item_id}/attachments/{attachment_id}` Leads to the download of an attachment.
- Needs: files:read + work:read; also for limited tokens
- Answer: 302 text/html

`PATCH /projects/{project_id}/work-items/{work_item_id}/attachments/{attachment_id}` Says that the file of an attachment has arrived in the storage.
- Needs: files:write + work:write; also for limited tokens
- Answer: 204

`DELETE /projects/{project_id}/work-items/{work_item_id}/attachments/{attachment_id}` Deletes an attachment.
- Needs: files:write + work:write; also for limited tokens
- Answer: 204

`POST /projects/{project_id}/files` Says where to send a picture for a description, a comment or a doc of a project.
- Needs: files:write + work:write + docs:write
- `entity_identifier` is the ID of the work item, comment or doc. JPEG, PNG, WebP and GIF are taken.
- Body: `{name: string, type: "image/jpeg"|"image/png"|"image/webp"|"image/jpg"|"image/gif", size: int, entity_type: "ISSUE_DESCRIPTION"|"COMMENT_DESCRIPTION"|"PAGE_DESCRIPTION", entity_identifier?: uuid}`
- Answer: 200 `{asset_id: uuid, asset_url: string, upload_data: {fields: object, url: string}}`

`GET /projects/{project_id}/files/{file_id}` Leads to a file of a project.
- Needs: files:read + work:read + docs:read; also for limited tokens
- Answer: 302 text/html

`PATCH /projects/{project_id}/files/{file_id}` Says that a file of a project has arrived in the storage.
- Needs: files:write + work:write + docs:write
- Answer: 204

`DELETE /projects/{project_id}/files/{file_id}` Deletes a file of a project.
- Needs: files:write + work:write + docs:write
- Answer: 204

`GET /projects/{project_id}/files/download/{file_id}` Leads to the download of a file of a project.
- Needs: files:read + work:read + docs:read; also for limited tokens
- Answer: 302 text/html

`POST /files` Says where to send a picture such as the logo of the organization or the cover of a project.
- Needs: files:write + work:write + docs:write
- `entity_type` is `WORKSPACE_LOGO` for the logo, or `PROJECT_COVER` with the ID of the project in `entity_identifier`. The picture is used after `PATCH /files/{file_id}`.
- Body: `{name: string, type: "image/jpeg"|"image/png"|"image/webp"|"image/jpg"|"image/gif", size: int, entity_type: "WORKSPACE_LOGO"|"PROJECT_COVER"|"DRAFT_ISSUE_DESCRIPTION", entity_identifier?: uuid}`
- Answer: 200 `{asset_id: uuid, asset_url: string, upload_data: {fields: object, url: string}}`

`GET /files/{file_id}` Leads to a file that belongs to no single project.
- Needs: files:read + work:read + docs:read
- Answer: 302 text/html

`PATCH /files/{file_id}` Says that a file has arrived in the storage, and uses a logo or a cover from then on.
- Needs: files:write + work:write + docs:write
- Answer: 204

`DELETE /files/{file_id}` Deletes a file that belongs to no single project.
- Needs: files:write + work:write + docs:write
- Answer: 204

`GET /files/check/{file_id}` Says whether a file exists that you can open.
- Needs: files:read + work:read + docs:read
- `exists` is also `true` before the file has arrived.
- Answer: 200 `{exists: boolean}`

`GET /files/download/{file_id}` Leads to the download of a file.
- Needs: files:read + work:read + docs:read
- Answer: 302 text/html

`POST /me/files` Says where to send your picture or cover image.
- Needs: files:write + personal:write
- Body: `{name: string, type: "image/jpeg"|"image/png"|"image/webp"|"image/jpg"|"image/gif", size: int, entity_type: "USER_AVATAR"|"USER_COVER"}`
- Answer: 200 `{asset_id: uuid, asset_url: string, upload_data: {fields: object, url: string}}`

`PATCH /me/files/{file_id}` Says that your picture has arrived in the storage, and uses it.
- Needs: files:write + personal:write
- Answer: 204

`DELETE /me/files/{file_id}` Deletes your picture or cover image.
- Needs: files:write + personal:write
- Answer: 204

### Organization settings

`GET /organization` Reads the name and the logo of the organization.
- Needs: organization:read
- Answer: 200 `Organization`

`PATCH /organization` Changes the name and other details of the organization, but not its logo.
- Needs: organization:write
- The logo is changed with `POST /files` and the `entity_type` `WORKSPACE_LOGO`.
- Body: `{name?: string, organization_size?: string|null, timezone?: string, background_color?: string}`
- Answer: 200 `Organization`

`GET /settings/organization` Reads the settings of the organization, such as its language.
- Needs: organization:read
- Answer: 200 `SettingOrganization`

`PUT /settings/organization` Changes the settings of the organization.
- Needs: organization:write
- What is left out stays as it is.
- Body: `{default_locale?: "en"|"ar", timezone?: string, currency?: string, source_url?: url, automation_scripts?: boolean, automation_web?: boolean, automation_email_outside?: boolean}`
- Answer: 200 `SettingOrganization`

`GET /settings/working-days` Reads the working days, the holidays and the first day of the week.
- Needs: organization:read
- In `working_days` and `week_starts`, 0 is Monday and 6 is Sunday.
- Answer: 200 `{confirmed: boolean, holidays: {name: {ar: string, en: string}, on: date}[], week_starts: int, working_days: int[]}`

`PUT /settings/working-days` Changes the working days, the holidays and the first day of the week.
- Needs: organization:write
- `holidays` replaces the whole list, and without it all holidays are deleted. In `working_days` and `week_starts`, 0 is Monday and 6 is Sunday.
- Body: `{week_starts: int, working_days: int[], holidays?: {on: date, name: {en?: string, ar?: string}}[]}`
- Example: `{"working_days": [6, 0, 1, 2, 3], "week_starts": 6, "holidays": [{"on": "2026-09-23", "name": {"en": "National Day", "ar": "اليوم الوطني"}}]}`
- Answer: 200 `{confirmed: boolean, holidays: {name: {ar: string, en: string}, on: date}[], week_starts: int, working_days: int[]}`

`GET /settings/forms` Says whether forms may be open to people without an account.
- Needs: organization:read
- Answer: 200 `{public_forms: boolean}`

`PUT /settings/forms` Changes whether forms may be open to people without an account.
- Needs: organization:write
- Body: `{public_forms: boolean}`
- Answer: 200 `{public_forms: boolean}`

`GET /settings/branding` Reads the name, the colors and the logos that the app shows.
- Needs: organization:read
- Answer: 200 `{favicon_url: string|null, help_links: {title_ar: string, title_en: string, url: string}[], home_shortcuts: {title_en: string, title_ar: string, url: string}[], logo_dark_url: string|null, logo_light_url: string|null, primary_color: string, product_name: string, suggested_color: string|null, support_label: string, support_target: string, tokens: {dark: Dark, light: Dark}, version: int, warning: string|null}`

`GET /settings/email/failures` Lists the emails that could not be sent.
- Needs: organization:read
- Only the newest 100, and `total` counts all.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{attempts: int, created_at: datetime, id: uuid, kind: string, next_attempt_at: datetime|null, reason: string, recipient: string}> & {total: int}`

`POST /settings/email/failures/retry-all` Sends all failed emails again.
- Needs: organization:write
- Answer: 200 `{queued: int}`

`POST /settings/email/failures/{email_id}/retry` Sends one failed email again.
- Needs: organization:write
- Answer: 200 `{queued: int}`

`GET /settings/email/kinds` Lists the kinds of notices with whether they go by email.
- Needs: organization:read
- Answer: 200 `{groups: {key: string, kinds: {kind: string, label: string, state: string|null}[], label: string}[]}`

`PUT /settings/email/kinds` Changes which kinds of notices go by email for everybody.
- Needs: organization:write
- `state` is `off`, `optional` (people choose) or `required`. Kinds that are left out stay, and those with `state: null` cannot be changed.
- Body: `{results: {kind: string, state: "off"|"optional"|"required"}[]}`
- Answer: 200 `{groups: {key: string, kinds: {kind: string, label: string, state: string|null}[], label: string}[]}`

`POST /fields` Makes a custom field in a place.
- Needs: organization:write
- The place stands in `scope`, for example `{"project": "<ID>"}` or `{"organization": true}`. `name`, `help` and the `label` of an option need `en` and `ar`, one of which may be empty.
- Body: `{scope: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}, type: string, name: {en: string, ar: string}, help?: {en: string, ar: string}, required?: boolean, default?: any, config?: {currency?: string, source?: string}, options?: {id?: uuid|null, label: {en: string, ar: string}, color?: string}[], view_roles?: uuid[], edit_roles?: uuid[]}`
- Example: `{"scope": {"project": "<ID>"}, "type": "dropdown", "name": {"en": "Supplier", "ar": "المورّد"}, "options": [{"label": {"en": "North", "ar": "الشمال"}}, {"label": {"en": "South", "ar": "الجنوب"}}]}`
- Answer: 201 `Field`

`PATCH /fields/{field_id}` Changes a custom field.
- Needs: organization:write
- `options` replaces the whole list: send the `id` of each one that stays. One that is left out goes to the archive and cannot come back.
- Body: `{type?: string, name?: {en: string, ar: string}, help?: {en: string, ar: string}, required?: boolean, default?: any, config?: {currency?: string, source?: string}, options?: {id?: uuid|null, label: {en: string, ar: string}, color?: string}[], view_roles?: uuid[], edit_roles?: uuid[]}`
- Answer: 200 `Field`

`DELETE /fields/{field_id}` Deletes a custom field, after saying how many values it has.
- Needs: organization:write
- A field with values answers `409` with `field_has_values`. Call again with `confirm=1`. It can be restored until `purge_at`, 30 days later.
- Parameters: `confirm?: "1"`
  - `confirm`: With `1`, the field is deleted. Without it, a field with values answers `409` and says how many there are.
- Answer: 200 `Field`

`POST /fields/{field_id}/restore` Brings a deleted custom field back with its values.
- Needs: organization:write
- Answer: 200 `Field`

`POST /labels` Makes a label that several projects share.
- Needs: organization:write
- `place` is `{"organization": true}` or `{"department": "<ID>"}`. Every project there gets the label.
- Body: `{name: {en?: string, ar?: string}, color: string, place?: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}}`
- Example: `{"place": {"organization": true}, "name": {"en": "Print", "ar": "طباعة"}, "color": "#3366FF"}`
- Answer: 201 `Label2`

`PATCH /labels/{label_id}` Changes a label that several projects share.
- Needs: organization:write
- `name` replaces both names: send `en` and `ar`. The change reaches every project that has the label.
- Body: `{name?: {en?: string, ar?: string}, color?: string}`
- Answer: 200 `Label2`

`DELETE /labels/{label_id}` Deletes a label that several projects share.
- Needs: organization:write
- A label that is in use answers `409` with `label_in_use`. With `force=1` it is taken off the work items too.
- Parameters: `force?: "1"`
  - `force`: With `1`, also a label that work items have.
- Answer: 204

`POST /status-sets` Makes a set of statuses that projects can use.
- Needs: organization:write
- `place` is `{"organization": true}` or `{"department": "<ID>"}`. The set begins with one status for each group, or with those of `copy_of`.
- Body: `{name: {en?: string, ar?: string}, is_standard?: boolean, place: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}, copy_of?: uuid}`
- Example: `{"place": {"department": "<ID>"}, "name": {"en": "Design work", "ar": "أعمال التصميم"}}`
- Answer: 201 `StatusSet`

`PATCH /status-sets/{set_id}` Changes the names of a set of statuses, or makes it the standard of its place.
- Needs: organization:write
- `name` replaces both names: send `en` and `ar`. The change reaches every project that uses the set.
- Body: `{name?: {en?: string, ar?: string}, is_standard?: boolean}`
- Answer: 200 `StatusSet`

`DELETE /status-sets/{set_id}` Deletes a set of statuses that no project uses.
- Needs: organization:write
- A set that is the standard of its place cannot be deleted.
- Answer: 204

`PUT /status-sets/{set_id}/order` Changes the order of the statuses in a set.
- Needs: organization:write
- `statuses` needs the IDs of all statuses of the set.
- Body: `{statuses: uuid[]}`
- Answer: 200 `StatusSet`

`POST /status-sets/{set_id}/statuses` Adds a status to a set.
- Needs: organization:write
- Body: `{name: {en?: string, ar?: string}, color: string, group: "backlog"|"unstarted"|"started"|"blocked"|"completed"|"cancelled", default?: boolean}`
- Answer: 201 `StatusSet`

`PATCH /status-sets/{set_id}/statuses/{status_id}` Changes a status of a set.
- Needs: organization:write
- `name` replaces both names: send `en` and `ar`. The change reaches every project that uses the set.
- Body: `{name?: {en?: string, ar?: string}, color?: string, group?: "backlog"|"unstarted"|"started"|"blocked"|"completed"|"cancelled", default?: boolean}`
- Answer: 200 `StatusSet`

`DELETE /status-sets/{set_id}/statuses/{status_id}` Deletes a status of a set and gives its work items another one.
- Needs: organization:write
- If work items have the status, the answer is `409` with `status_in_use` and their number in `items`. Call again with `move_to`. The last status of the groups `unstarted` and `completed` cannot be deleted.
- Parameters: `move_to?: uuid`
  - `move_to`: The status that the work items of the deleted one get.
- Answer: 204

`GET /jobs/failed` Lists the background jobs that failed.
- Needs: organization:read
- Only the newest 100, and `total` counts all.
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{attempts: int, can_retry: boolean, explanation: string, failed_at: datetime, id: uuid, kind: string, kind_label: string, source: string}> & {total: int}`

`POST /jobs/failed/{job_id}/retry` Runs a failed background job again.
- Needs: organization:write
- Only for rows with `can_retry: true` whose `source` is `job`. Others answer `404`.
- Answer: 200 `{queued: int}`

`GET /jobs/summary` Says how many background jobs failed, and whether the jobs stand still.
- Needs: organization:read
- Answer: 200 `{failed: int, failing_repeatedly: boolean, oldest_failed_at: datetime|null, waiting_since: datetime|null}`

`GET /backups` Reads when the last backups were made and whether they worked.
- Needs: organization:read
- Answer: 200 `{last_backup: {age_hours: int, finished_at: datetime|null, ok: boolean}|null, last_restore_test: object|null, target_set: boolean, warning: string|null}`

`GET /overview` Reads the numbers of the whole organization.
- Needs: organization:read + requests:read + work:read
- Answer: 200 `{projects: {id: uuid, managers: {display_name: string, id: uuid}[], member_count: int, name: string, task_count: int}[], requests: {department: string, in_progress: int, older: int, open: int, resolved: int, type: {id: uuid, label: string}, waiting: int}[]}`

### Audit log

`GET /audit` Lists who changed what, newest first.
- Needs: audit:read
- Entries about things that you cannot open are left out when `actor`, `ip` or a `target` by its ID is asked for.
- Parameters: `action?: string, actor?: uuid, from?: datetime, ip?: string, place?: string, target?: string, to?: datetime, limit?, cursor?`
  - `action`: Only this kind of entry: a `name` from `GET /audit/actions`.
  - `actor`: Only what this person did.
  - `from`: From this moment on.
  - `ip`: Only from this network address.
  - `place`: Only what was done at this place and below it, as JSON such as `{"project": "<ID>"}`.
  - `target`: Only what was done to this: a number such as `WEB-17`, or a kind and an ID such as `role:<ID>`.
  - `to`: Until before this moment.
- Answer: 200 `Page<{action: string, action_label: string, actor?: {display_name: string, id: uuid}|null, after?: {key: string, label: string, value: string[]|string|null}[]|null, ai_assisted?: boolean, at: datetime, before?: {key: string, label: string, value: string}[]|null, can_open?: boolean, id: int, ip?: string|null, place: {id: uuid, kind: string, label: string|null}|null, reason?: string, redacted: boolean, sentence?: string|null, target_ref: string, via?: any}>`

`GET /audit/actions` Lists the kinds of entries that the audit log has.
- Needs: audit:read
- Parameters: `limit?, cursor?`
- Answer: 200 `Page<{label: string, name: string}>`
