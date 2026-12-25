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
<!-- questions -->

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
<!-- sources -->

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
<!-- triggers -->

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
