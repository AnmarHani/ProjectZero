# Design review 1

Reviewed on 2026-12-17: `docs/design.md` 1.0 and ADR-001 to ADR-015, against SRS 1.0, the 30 feature specs and the Plane `v1.5.2` source in this repository. FR-31 (SRS 1.1) arrived during the review. Its absence from the design is not a finding; a short risk note is at the end.

Paths are relative to `apps/api/` unless they start with `apps/`, `packages/` or `docs/`. "Line 248" alone means `docs/design.md:248`.

## Verdict

**Ready after fixes.** The architecture is sound and should be kept: the memberless queue project, grants as the only source of access, nobody at workspace role 20, the default-deny gate and the per-request row lock all survived attempts to break them. Three Blockers must be fixed in the document before tickets are cut. The Majors need a decision in the document before the milestone they touch.

| Severity | Count |
|---|---|
| Blocker | 3 |
| Major | 16 |
| Minor | 22 |

How severity was decided. **Blocker**: the design states a mechanism, and building exactly that breaks a Must requirement or leaks private data. **Major**: the design is silent, incomplete or wrong in a way that a careful developer could miss, or the harm is limited in time or audience. **Minor**: small, local, or cheap to correct in a ticket.

---

## Blockers

### B1. A person removed from a project keeps reading it

**Evidence.** Line 248: `project_members` rows are "Removed (soft-deleted) when the last grant goes".

- A soft delete sets only `deleted_at` (`plane/db/mixins.py`, `SoftDeletionQuerySet.delete` and `SoftDeleteModel.delete`). `is_active` stays true.
- Plane removes a member the other way, with `is_active=False` (`plane/app/views/workspace/member.py:174-176`). Its read paths rely on that.
- I counted 81 membership joins of the form `project__project_projectmember__is_active=True`. **66 of them never check `deleted_at`**, because a join does not go through the model manager. They include the lines the design itself cites for "all items", `plane/app/views/view/base.py:182-197`, and also `view/base.py:319`, `project/base.py:113, 125, 207, 219`, `workspace/state.py:24`, `workspace/label.py:25`, `page/base.py:95, 420` and `search/base.py:74, 131, 155`.

**Sequence.** Sara has a grant on project SEC. The grant is revoked, so the projector soft-deletes her row. She calls `GET /api/workspaces/<slug>/issues/`. The join finds her row with `is_active=true` and returns every item in SEC. The minute reconcile does not help, because the row already looks deleted to it.

**Second effect.** The unique constraint applies only where `deleted_at` is null (`plane/db/models/project.py:296-301`). Removing and adding Sara again leaves two active rows, so joins return her items twice and analytics counts double.

**Breaks.** FR-03.6, FR-04.13, NFR-03.

**Fix.** Write "deactivated (`is_active=False`), and the same row is reactivated if a grant returns". Never soft-delete a membership row. Add an "ex-member" persona to the canary sweep (M15).

### B2. An org admin can give himself access to requests with no reason and no notice

**Evidence.** Line 263 detects self-granted access by comparing the acting person's *permissions* after changes to grants, roles, groups or department membership. Three of the reasons in the visibility table (lines 157-167) are not permissions, so the comparison sees nothing.

1. **Audience through a group.** The group "IT helpers" is a resolver or viewer audience of a request type. An org admin adds himself to that group (FR-03.1 allows it). His permission set is unchanged. He now reads every open request of that type.
2. **Stand-in.** FR-16.1 lets an org admin set leave for anyone. He sets leave for approver Omar with himself as stand-in. `stand_in = me` is true, so he reads Omar's waiting requests and can decide them.
3. **Manager.** Org admins edit people. He makes himself Sara's manager. Every later request from Sara whose chain names "requester's manager" comes to him.

**Breaks.** FR-04.12 ("directly or through a group, department or role"), FR-04.7, FR-06.4.

**Fix.** Compare a wider set before and after each change: permissions, request-type audiences the person matches, and the manager and stand-in pointers that name him. Any growth caused by the person himself needs a reason, writes the self-grant entry and notifies the department's managers. Simplest form of the last two: an org admin may not name himself as stand-in or manager without going through that same step.

### B3. A request waits forever if an approver is deactivated after the step starts

**Evidence.** Line 334 checks for inactive approvers only "when a step becomes active". Nothing re-checks a step that is already active. Section 11.8 (line 748) ends sessions and removes memberships but does not touch approvals.

**Sequence.** A step has the rule "all", with approvers A and B. The step starts and A approves. B is deactivated. B's assignment stays `waiting`, B cannot sign in, and nobody else has an assignment. The request never completes, the fallback in step 5 never runs and the step is not flagged. An "any" step with one approver fails the same way.

**A related race.** Submission reads B as active while another transaction deactivates B. Neither sees the other's uncommitted change, so the first step starts with an inactive approver.

**Breaks.** FR-12.11 ("IF a step would be left without an active approver"), and the FR-12 edge "except people who became inactive".

**Fix.** Deactivation calls a service command that takes each affected request's lock, marks the assignment `removed`, works out fallbacks, and then checks whether the step is now complete. Let the minute reconcile run the same command for any active step with an inactive approver, which closes the race.

---

## Majors

### M1. Changes made through Plane's own endpoints raise no event

**Evidence.** Line 396 promises formula results in the same transaction when a built-in value changes. Line 704 says "a change to an item emits an event". Line 712 says services write the audit log. But project tasks are still edited through Plane's views, and the patch register has no entry for them. There is no hook to use instead: no signals exist on `Issue`, requests are not wrapped in a transaction (`ATOMIC_REQUESTS` is not set), and several paths use `bulk_update`, which skips `save()` (`issue/base.py:1183`, `issue/sub_issue.py:266`, `issue/archive.py:341`, `plane/bgtasks/issue_automation_task.py:72, 135`).

**Breaks.** FR-06.1 (deleting a project or task in Plane's screens is not recorded), FR-19 (stale formulas after a date change), FR-17.2. Not a Blocker because it can be added without moving anything else.

**Fix.** One database trigger on `issues` and `projects` that writes a row to the job table. It also catches bulk updates. State that formula results on built-in changes then follow within about a second, not in the same save.

### M2. "Viewer" can write

**Evidence.** Line 251 says tier 5 "reads everything, changes nothing" and cites `plane/app/permissions/base.py:106-141`. That helper only hides items from guests; it grants nothing read-only. Plane allows role 5 to add comments, reactions, attachments, project files, intake items and saved views (`issue/comment.py`, `issue/reaction.py`, `issue/attachment.py`, `asset/v2.py:692-841`, `intake/base.py`, `view/base.py`).

**Breaks.** FR-04.2 and NFR-03 for the built-in Viewer role.

**Fix.** Give those routes a write permission in the gate (`decisions.py` already supports one per method).

### M3. Filtering the audit log reveals the person the redaction hides

**Evidence.** Line 715 hides the actor of an entry the reader may not open. Ticket 5 and FR-06.6 add filters and export, and the table has an `(actor_id, at)` index for them. Nothing says how a filter treats a redacted row.

**Sequence.** An org admin filters by actor Omar and action "approval decided". The rows come back redacted, but every row returned was Omar's. He now knows which request numbers Omar decided. The same works for IP address and reason.

**Breaks.** FR-04.8 (never "the people involved in a request"), FR-06.3.

**Fix.** A filter on a hidden column excludes redacted rows, in the list and in the export. Add a test for it.

### M4. Adding someone to a group or department can grant more than the granter holds

**Evidence.** Line 267 limits *grants*. FR-03.4 lets a department manager add members, and an audience may be a department (line 236).

**Sequence.** The Org admin role is granted to department IT. IT's department manager, who is not an org admin, adds a friend to IT. The friend is now an org admin. The same works with a custom project role that includes `project.money.read`.

**Breaks.** FR-04.14.

**Fix.** Apply the same check when membership changes: the person adding must hold every permission that the group or department confers. Smaller alternative: allow `org.*` roles to be granted only to named people.

### M5. Refusals are not all "not found", and project codes can be probed

**Evidence.** Line 534 and the canary rule (line 774) require a 404 identical to a missing item. Plane answers differently:

| Address | Exists but closed | Does not exist |
|---|---|---|
| Any `allow_permission` route (`permissions/base.py:96-99`) | 403 | 403, where the design requires 404 |
| `projects/<pk>/` (`project/base.py:227-245`) | 403 | 404 |
| `work-items/SEC-12/` (`issue/base.py:1220-1232`) | 403 | 404 |
| `project-identifiers/?name=SEC` (`project/base.py:445-455`) | Returns the project's ID to any signed-in person | Empty |

The gate also looks for `project_id` (line 208), but some routes name the project as `pk` or `project_identifier`, so the queue rule does not cover them.

**Breaks.** FR-04.13 and the FR-04 edge "the same answer as a link that does not exist". The canary sweep as specified would fail on day one.

**Fix.** The gate's `project` decision resolves all three forms, checks active membership before Plane's view runs, and returns one 404 body. Wrap the identifier endpoint so it returns only whether the code is taken.

### M6. Two places keep access after it is removed

**Evidence.**

- **Open pages.** The live server checks access only when the connection opens (`apps/live/src/lib/auth.ts:18, 70`). I found no later check. Deleting the session does not close the socket, so a deactivated person keeps reading and writing an open page.
- **Two-hour caches.** Labels and estimates are cached per person for two hours (`workspace/label.py:21`, `workspace/estimate.py:24`). This contradicts line 253, which says Plane reads membership on every request.

**Breaks.** FR-02.6 ("at once"), FR-03.6 (within 1 minute).

**Fix.** Have the live server re-check each connection every 60 seconds, or let the projector trigger the existing force-close command (`apps/live/src/extensions/force-close-handler.ts`). It closes a whole document, which is acceptable because the others reconnect. Override the two cached views without the cache. Add both to the register.

### M7. Drafts and unapproved requests are visible too early

**Evidence.** In the table at lines 157-167, "Department manager" and "Listed viewer" have no status condition, so both see drafts that were never submitted. The overview counts by status would include drafts too. "Status is Open or later" is also ambiguous for resolvers: Rejected and Cancelled come later in the list, but such a request may never have opened.

**Breaks.** FR-13.3 for resolvers, and FR-11.7, which promises to show the readers "before submission".

**Fix.** A draft is visible only to its requester and submitter, and is left out of every count. For resolvers use `opened_at IS NOT NULL`, which the table already stores.

### M8. A restricted field leaks through sorting, grouping and the formula checker

**Evidence.** Line 380 applies `visible_fields` in four places. Missing:

- **Sorting** by a hidden field (patch P7) shows who has the highest salary or cost without showing the value.
- **Grouping** by it returns the values themselves as group headings.
- **`POST /api/od/formulas/check`** with `sample_item` (lines 388, 576) evaluates a formula on an item and returns the result. No access rule is stated for the item or its fields.
- PDF reports and automation conditions.

**Breaks.** FR-08.3 and its edge. Needed before M2.

**Fix.** Check the field inside the two P7 hooks, not in their callers. Require access to the sample item and to every field the formula reads.

### M9. Stand-ins: four cases go wrong

**Evidence.** Line 336.

1. **The manager is the requester.** Sara requests a laptop. The approver is Omar, who is on leave, with Sara, his manager, as stand-in. The stand-in is the requester, so the rule picks Omar's manager, who is Sara again. `403 own_request` stops her, so nobody can decide until Omar returns. The manager may also be inactive, on leave, or the person who submitted on Sara's behalf.
2. **The stand-in stays after the leave.** The engine sets `stand_in` but is never told to clear it. When the leave ends or is cancelled, the stand-in still reads and decides (FR-16.2 "WHILE").
3. **Too early.** Assignments of later steps are already `waiting`, so a stand-in can open requests nobody has asked them to decide yet (FR-16.5).
4. **One stand-in for two approvers.** A and B are both away with stand-in C in an "all" step. `also_counts_for` covers C only if C is an approver himself, so C must decide twice.

**Fix.** Choose the first eligible person from: chosen stand-in, approver's manager, then the fallback of step 5. Eligible means active, not on leave, and neither requester nor submitter. Set and clear stand-ins from one function. Add an `upcoming` assignment state (see M10). Close every assignment in the step where the decider is approver or stand-in.

### M10. Working out approvers runs in the wrong order

**Evidence.** Lines 325-336 and the states at line 496.

- Step 3 drops inactive people and merges duplicates. Step 4 then *adds* the requester's manager. That manager can be inactive, or already in the step, which violates the unique pair `(step_id, approver_id)` and makes submission fail with a server error.
- The fallback keeps the step's rule. Under "all", every department manager, or every org admin, must approve.
- The fallback excludes the requester but not the person who submitted on their behalf, whom step 4 excludes.
- All steps are created at submission with state `waiting`, and `GET /approvals/mine/` returns waiting assignments, so people are asked about step 3 while step 1 is open (FR-14.1).
- "An approver becomes available" has no trigger, so a blocked request stays blocked.
- "Department manager" does not say which department. A requester can belong to several (FR-03.2).

**Breaks.** FR-12.4, FR-12.10, FR-12.11, FR-14.1.

**Fix.** Substitute first, then drop and merge. A fallback step always uses "any". Use `upcoming` until the step starts. Retry blocked steps in the minute reconcile from B3. State that "department manager" means a manager of the department that owns the request type.

### M11. Guard G5 can stop Plane's nightly cleanup and makes deletion impossible

**Evidence.** G5 refuses every delete on `od_req_decision` and `od_req_type_version`. Plane's purge (`plane/bgtasks/deletion_task.py`, `hard_delete`) runs a fixed list of deletes one after another with no error handling. If a queue project or request was soft-deleted more than 60 days ago, the cascade reaches a guarded row, the trigger raises an error, and everything after it in the list is skipped. This repeats every night. Deleting a person's account needs foreign keys set to null, which is an UPDATE that G5 also refuses.

**Breaks.** A-10 ("until an admin deletes them"), the FR-29 edge "deleted with the account", and Plane's own cleanup.

**Fix.** In append-only tables store plain UUIDs without foreign keys. Add one audited purge command that sets a session variable the trigger accepts. State the `on_delete` behaviour for each link into Plane's tables.

### M12. Plane's list engine does not work on a project with no members

**Evidence.** Line 376 says the queue uses the same filter, group and sort functions as tasks. Several of them look up project members:

- `plane/utils/grouper.py`, `issue_group_values`: grouping by assignee returns only project members, which is nobody in a queue. Without a project it lists groups from the caller's memberships, which never include the queue.
- The assignee list in each row is filtered by `assignees__member_project__is_active`.
- Plane's create serializer drops assignees who are not project members.

**Breaks.** FR-13.4 and FR-10.3 for requests.

**Fix.** Pass the group values and the assignee rule into the P7 hooks from the caller, and use our own serializer for requests. State this in section 8.1, so nobody "fixes" it by adding members to the queue.

### M13. Plane screens that stop working, and no screen to add project members

**Evidence.**

- Plane's pages for workspace members, project members, exports, webhooks and API tokens remain (`apps/web/app/routes/core.ts:266, 274, 278, 302, 383`) while the gate disables their endpoints. Our routes cannot take them over: `mergeRoutes` matches by *file*, not by address (`apps/web/app/routes/helper.ts:15-76`), so both routes would exist and Plane's comes first.
- No ticket or endpoint list covers project creation and project membership for a **project manager**. Ticket 21 covers org admins only.
- Plane's create endpoint defaults to a public project, which G2 refuses, and writes a membership row without a grant (`project/base.py:259-284`), which the reconcile removes one minute later. The creator is locked out of the new project.
- The bell lists only `entity_name="issue"` (`notification/base.py:64-66`), while the unread number counts everything (`notification/base.py:207-217`). Notices about self-grants, emergency access and finished reports would raise the number but never appear. W13 is planned for M3; M1 needs it for FR-04.11 and FR-04.12.

**Fix.** List the overridden endpoints and the page files to patch. Add a ticket "create a project and manage its members" after ticket 10. Override the notification list in M1.

### M14. Arabic and the product name cover only translated strings

**Evidence.** The plan translates Plane's 3,939 catalogue keys and replaces "Plane" with a post-processor on translations (line 654). Plane also has text written directly in components. In `apps/web` I counted about 96 text nodes and 639 literal `title:` or `message:` values, mostly toasts, and 53 lines with the word "Plane". Error texts returned by Plane's API are English as well. Examples: `auth-screens/header.tsx:71`, `issue-creator.tsx:30`.

**Breaks.** FR-07.1 and FR-01.2. FR-07.6 is limited to *new* text, so it is not broken.

**Fix.** Add a ticket that moves the strings on the main screens into the catalogue, counted as patches. Otherwise ask the owner to accept English toasts in M1.

### M15. The canary sweep misses the riskiest endpoints

**Evidence.** Line 774 calls "every allowed `GET` route". Dashboard card data and the formula checker are POST. Counts contain no marker text, so a wrong total passes. The nine personas lack an ex-member, a deactivated person, a Viewer, a person without access to a restricted field, and a member of the department who is not a resolver. B1 and M8 would both pass this test.

**Why it matters.** The design calls this its fourth layer (line 946). It is the only automated check on our own endpoints.

**Fix.** Include every POST that returns data, compare totals between personas, add the personas above, and add a restricted field to the fixture.

### M16. Patch P8 leaves a second way to read items in other projects

**Evidence.** P8 cites `relation.py` and `serializers/issue.py:886-936`. `GET …/issues/<id>/?expand=issue_relation` takes a different path: `plane/app/serializers/base.py:78-80, 113-127, 157-161` adds `IssueRelationSerializer` and reads the relation directly, returning the related item's name, number, state and priority (`issue/base.py:625, 1368`, `issue/archive.py:253`). The history text also stores the other item's number (`plane/bgtasks/issue_activities_task.py`, `create_issue_relation_activity`).

**Breaks.** FR-04.13, and the FR-22 edge "Private task".

**Fix.** Filter inside `IssueRelationSerializer` and `RelatedIssueSerializer`, or drop the two expansion keys. Replace the number in history with "a private item" for readers who cannot open it.

---

## Minors

| # | Finding and evidence | Fix |
|---|---|---|
| m1 | The state machine lacks Waiting for requester to Cancelled (FR-11.3 "until it is resolved") and Waiting for requester to Open when the resolver leaves (FR-13 edge) | Add both arrows |
| m2 | The midnight `TODAY` job rewrites almost every item whose formula counts days, and line 704 would emit one automation event for each | Emit no event from recalculation unless a rule watches that field. Skip closed items |
| m3 | `od_core_email.message` stores the whole email, including invitation links, so "only the hash is stored" (line 462) is not true in practice. No retention is set | Delete the body after delivery; build the link again on retry |
| m4 | Files on private notes are checked only with `visible_to` (line 184), so a requester with the link could open one (FR-13.6). Report and field files stored as Plane assets can be fetched through Plane's asset route by any project member (FR-23.3, FR-27.4) | Check the comment's `access`. Refuse our entity types in Plane's asset route |
| m5 | "The only outbound calls are the relay, the sign-in provider and the backup target" (lines 68, 912) is wrong. Plane fetches link titles and icons (`plane/bgtasks/work_item_link_task.py:113, 215, 263`), and calls Unsplash and OpenAI (`external/base.py:131, 238-243`) | Add rows to section 11.9 and gate decisions |
| m6 | Removing a job from `beat_schedule` does not remove it: the scheduler keeps jobs in the database. The start command also queues the metrics push. The task does stop when the telemetry flag is off | Delete the stored row in a migration; keep the flag forced off |
| m7 | Existing webhooks, API tokens and public boards survive the upgrade, and webhook tasks still run from Plane's views | Deactivate the rows in the same migration as the guards |
| m8 | `GET /api/od/access/explain?item=` would tell an org admin who requested and who approves (FR-04.8). FR-04.5 asks only about places | Require the caller to be able to open the item |
| m9 | Only `Request` and `PersonalTask` refuse unscoped reads (line 153). Answers are in `od_items_value`, and text is in Plane's `Issue` and `IssueComment`, which do not | Put the same manager on our child tables; add a test that forbids `Issue.objects` in `orgdesk` outside `org.access` |
| m10 | `od_req_assignment` has no `request_id` and `od_req_request` has no `type_id`, so every visibility check needs extra joins | Add both, indexed |
| m11 | Value indexes do not include the item, and there is none for `value_bool` or `value_item`. Two multi-value fields in one card multiply rows and inflate sums | `INCLUDE (issue_id)`, the two missing indexes, and `EXISTS` or pre-aggregation for multi-value fields |
| m12 | Two admins each remove one of a department's two managers at the same moment. Both checks pass (FR-03.3) | Lock the department row first |
| m13 | An expired invitation still counts as open under "unique email while open", since an index cannot use the current time. The person cannot be invited again | Renew the existing row with a new token |
| m14 | Changing the relay's address while keeping the stored password (line 587) sends that password to the new server on the next test (FR-30.4) | Ask for the password again when server, port or security changes |
| m15 | Emergency access takes an internal ID (line 549), but an org admin knows only a number such as IT-142 from the log | Accept the number |
| m16 | The fallback at line 947, "a workspace admin row for the system bot", contradicts guard G1 | Remove it, or exempt the bot's ID in G1 now |
| m17 | Guards are applied by a test fixture, and Plane's tests reuse one database (`pytest.ini`). 86 of Plane's test files use role 20, many of them for workspace members, so its suite would fail after ours | Use a separate test database |
| m18 | A project manager can still change `network` (server error from G2) or turn off `guest_view_all_features` (Viewers then see only their own items) in Plane's settings | Drop both keys in the gate |
| m19 | A resolver who leaves a group loses the requests but keeps stored notices about them. Line 196 clears notices only for places | Clear by item when an audience shrinks |
| m20 | `dir="auto"` on an element that has margins also flips that element's own margins | Put it on an inner element |
| m21 | Saving a draft uses up a request number, because `Issue.save()` assigns it. Cancelled drafts leave gaps people will ask about | Accept it and write it down |
| m22 | The permission catalogue, "about 30 keys", is never listed. Ten appear in the text. Tickets 2, 9 and 24 depend on it | Add the table of keys, place type and built-in roles |

---

## 1. Privacy and access: what was tried

**How routes were enumerated.** A script parsed every `path()` and `re_path()` in Plane's URL files with Python's `ast` module. Result: 234 app, 75 token API, 25 public, 14 instance and 37 sign-in routes, **385 in total, which matches the design**, plus 2 web routes and 3 API-docs routes that are off by default. Of the 234 app routes, 111 carry no `project_id`. I listed all 111 and opened the view code for about 80 route patterns, choosing those that return content without naming a project.

**Tried, and held.** For a request in a memberless queue:

- global, entity and item search; all items; profile items, statistics and activity; analytics and charts; exports
- recent visits, favourites, drafts, and files through both asset APIs
- live page access at connection time; webhooks (need role 20)
- notifications started from `Issue.save()`: there are none
- setting a parent to an item in another project: the serializer and the sub-item endpoint both limit it to the same project (`plane/app/serializers/issue.py:189-196`, `issue/sub_issue.py:224-245`), so `SUMCHILDREN` cannot total hidden items
- raw SQL: the only uses are the sequence lock and pages, as the design says

Personal tasks in their own table are unreachable from Plane's code. That decision is right.

**Broke, for ordinary projects or our own endpoints:** B1, B2, M2 to M8 and M16.

## 2. Nobody holds workspace role 20

The claim holds. I searched for every use of the admin role at workspace level and found nothing that crashes. What stops working:

- **Intended:** listing and joining any project, webhooks, invitations, workspace settings, project statistics for admins.
- **Needs an answer in the design:**
  - Nobody can edit the workspace record. `Workspace.timezone` stays UTC and is copied to new projects, so dates can be a day off. Copy it from the organization settings.
  - A shared workspace view of a departed person can no longer be deleted by anyone (`view/base.py`, `destroy`).
  - "Delete my account" in Plane's profile deactivates the person outside our service. Disable that method.
- New people are sent to `/onboarding` until `is_onboarded` is true (`plane/authentication/utils/redirection_path.py`, `apps/web/lib/wrappers/authentication-wrapper.tsx:61-65, 147`). `on_sign_in` must set it, along with `last_workspace_id`. ADR-010 calls that page unreachable, which is only true once this is done.

## 3. Approval engine: criterion by criterion

| Criterion | Result |
|---|---|
| FR-12.1, 12.3, 12.6 to 12.9, 12.13 | Hold |
| FR-12.2 | Holds once "department manager" is defined (M10) |
| FR-12.4 | Submission can fail on a duplicate substitute (M10) |
| FR-12.5 | Holds at the moment a step starts |
| FR-12.10 | No path to self-approval found, including group, role, manager, stand-in and submitter. `403 own_request` is the final stop |
| FR-12.11 | Fails after the step has started (B3); wrong rule under "all" (M10) |
| FR-12.12 | Holds; see M11 for deletion |
| Simultaneous decisions, two resolvers, double submit | Hold through the row lock and the unique keys |
| Cancel during approval | Holds: the same lock, and waiting assignments become `cancelled` |
| Skipped steps, send back, resubmission, pinned version | Hold. A new cycle creates new steps, so old decisions stay intact |
| Group changes after submission | Holds |
| FR-16.1, 16.3, 16.4 | Hold |
| FR-16.2, 16.5 and the first two edges | Fail (M9) |

## 4. Data model and performance

The typed value table is the right choice. At 100,000 items and ten fields, about one million narrow rows is modest for PostgreSQL. The filters compile to indexed `EXISTS` conditions, and nested groups add conditions, not joins.

- Plane's `issues` table has only foreign key indexes, so sorting a large project by date sorts every row. This is probably fine at this size. **Unconfirmed**, because nothing was run.
- Grouped aggregates read about 100,000 value rows per card. Without the item in the index each row needs a second read (m11). Twelve cards in three seconds looks reachable for one person and is **unconfirmed** under load.
- The API image default is one or two worker processes (`.env.example:57`, `deployments/cli/community/variables.env:80`). Our compose file should set this from the number of cores. The database allows 1,000 connections, which is enough.
- The load test at the end of M2 is the right control. Add grouping and sorting by a custom field and a 12-card dashboard to the baseline in ticket 24.

## 5. Citations

86 distinct citations were extracted. Every file and line range exists. About 73 were opened and judged against the sentence they support, starting with sections 5, 6 and 12.

**Three were wrong or overstated, about 4%. None was invented.**

- `plane/app/permissions/base.py:106-141` does not support "changes nothing" (M2).
- `packages/i18n/src/core/set-language.ts:16` does not show that `lang` is fixed. That line already updates it when the language changes.
- "48 call sites" for the four list helpers: I count 46 in the app, or 54 with the token API.

Also wrong, without a citation: the outbound calls statement (m5). ADR-010 counts 13 uses of the logo components and I found 9; the difference was not resolved.

## 6. Feasibility

| Claim | Assessment |
|---|---|
| Right-to-left by converting compiled CSS | Plausible. All web styles pass through one shared PostCSS configuration. It does not cover inline styles, horizontal moves and arrows (about 80 files by my count), which is what ticket 22 is for. The two-day spike first is correct |
| Mixed text with `dir="auto"` | Easy in our screens. Plane's own titles and comments need it too (FR-07.4), and no patch is listed. One global `unicode-bidi: plaintext` rule on text elements is smaller |
| Brand colour through `applyCustomTheme` | Works, but the function also needs a neutral colour and a mode, and it changes the greys. Plan for it in ticket 17 |
| Arabic PDF | The installed library does what the design says (`textkit.js:1083-1150`). Page layout is unproven, and the design says so. The spike and the fallback are well placed |
| Route extension | Adds pages. It cannot replace them (M13) |
| Separate settings and migrations | Hold. The Plane entry points use `setdefault`, as cited |
| 26 patched places | The arithmetic is right, but W11 to W14 are open-ended, and M6, M13, M14 and M16 add more. Expect 45 to 60 files by M5, not 34 |
| Merges stay cheap | True for the API. On the web side, W12 (item lists) and W14 (Gantt) touch code Plane changes often. Keep each change to one call into our package, as P7 does |

## 7. Coverage of Must requirements

Everything in FR-05, FR-12, FR-16, FR-19, FR-22, FR-23 and FR-30 has a place, apart from the findings above. These criteria have none:

| Criterion | Missing |
|---|---|
| FR-01.3 | Preview before saving |
| FR-03 edge | The list of places where a group is used |
| FR-03.4 | Endpoint or screen for a department manager to manage members |
| FR-06.1 | Deletions made in Plane's screens (M1) |
| FR-07.1 | Screen for the organization's default language. The column exists |
| FR-09.4, FR-09 edge | Form preview; copying a request type |
| FR-10.2 | Relative dates, "me" and "my department" as conditions |
| FR-11.3, FR-11 edge | Uploading files to a request, with limits on type and size |
| FR-11.5 | Which permission allows submitting for someone else |
| FR-13.4 | Assign, reassign and change priority |
| FR-13.8 | Linking a request to a task. The table exists |
| FR-14.2 | Mentions inside requests, limited to people who can open them |
| FR-14.3 | Turning off notifications |
| FR-15.3, FR-15.5 | What completes the response target; whom to warn when nobody has taken the request |
| FR-20.12 | Card data as CSV |

Section 10 also has no contracts for several M1 screens: people and managers, groups, departments, roles, the audit list, sign-in methods, background jobs, project creation and project members.

## 8. Not needed, or not yet

| Item | Smaller alternative |
|---|---|
| Sealed queue projects, G3 and G6 in M1 | Build them in M3 with the first request. In M1 a department needs only a name and a code |
| `od_org_item_access` kind "fallback approver" | The assignment already gives access |
| Storing every sent email as full MIME | Store only undelivered ones (m3) |
| 30-second cache per viewer | Leave it out until the load test shows a need. `computed_at` works without it |
| Chromium, Firefox and WebKit runs in M1 | Chromium in M1; all three before launch |

The seven Django apps, the job table, the gate and the guards are all justified by a requirement.

## 9. Conflicts found in the requirements

All eight listed conflicts are real or fair limits, and the resolutions are sound. The wording should change in the specs, not only in the design:

- **FR-04.13**, last sentence: "The exceptions are the org admin overview (FR-04.8), audit entries (FR-06.3), 'Other work' hours (FR-26.5) and 'Private task' dependencies (FR-22). Each shows only what its own requirement names."
- **FR-04.14**: "A person shall not be able to give anyone, by a grant or by membership, permissions they do not hold in that place. Org admins are the exception, and FR-04.12 then applies."
- **FR-06.3**: "Entries about a request, task or project shall refer to it by number. To a reader who may not open it, the entry shall show only the time, the action, the place and the number, and a filter shall not reveal what is hidden."
- **FR-20.10**: "Totals shall include only items the viewer may open. WHERE a card covers a place in which the viewer cannot open everything, it shall say 'Shows only items you can open', whether or not anything was left out."
- **Glossary, Personal task**: "A private entry that belongs to one Person and that nobody else can see. It becomes a Work item when moved into a Project."

**Missed conflicts:**

| Conflict | Recommended wording or rule |
|---|---|
| **FR-02.6 against FR-04.8.** Deactivation lists the person's open requests and approvals to an org admin, which reveals who is involved | FR-02.6: "…shall show how many open requests and approvals depend on them, by department and request type. The managers of each department shall see which ones." |
| **FR-16.1 against FR-04.7.** An org admin sets the stand-in and could name himself | Add to FR-16.1: "An org admin who names themselves is giving themselves access (FR-04.12)." |
| **FR-17.3 against FR-17.4.** A department's rule creates "a linked task", but tasks belong to projects | Add to FR-17.4: "A linked task may be created in a project where the rule's author may add tasks." |
| **FR-04.6 against FR-11.5.** The person who submits on behalf of someone reads the request but is not in the list of readers | Add "the person who submitted it" to FR-04.6 |
| **FR-04.2 against FR-09.6.** A department-wide Resolver role reads all types, while each type has its own resolver list | FR-09.6 decides. The department role only makes a person eligible |
| **FR-13.6 against FR-04.6.** A resolver may also be the requester or an approver of the same request | Add to FR-13.6: "A person who is the requester or an approver of a request does not see its private notes, whatever else they are." |
| **FR-13.3 against drafts.** "Department managers shall see all of them" | "…all submitted requests" |
| **A-10 against FR-12.12 and FR-06.5.** Records can be deleted, but decisions and audit entries cannot | Deleting a request removes its content and decisions and leaves the audit entry with its number |
| **FR-29.3 against section 8.3.** Dashboards may show the owner's own personal tasks; the design shows them to nobody | Accept the design and drop "except the owner's own" for dashboards |

## 10. M1 build order

The order is mostly right, and the parallel lanes after ticket 1 are sound. Changes needed:

1. **Ticket 3 breaks project creation until ticket 10.** G2 refuses Plane's default of "public". Set the default in the same ticket.
2. **Ticket 2 needs the permission catalogue**, which ticket 9 defines. Write the table first (m22).
3. **Ticket 21 is too large.** It holds more than ten screens and waits for twelve tickets. Split it by screen, each following its own endpoint.
4. **Add tickets** for project creation and members (M13), hiding dead Plane pages (M13), the notification list (M13), closing live connections (M6), text outside the catalogue (M14), the default language, and the trigger for changes (M1).
5. **Split ticket 24.** The canary fixture should exist right after ticket 2 and grow with each ticket. At the end it finds problems when they cost most.
6. **Could wait:** queue projects with G3 and G6 (M3), and the multi-browser runs.

## Note on FR-31, our own AI server

The spec is careful: text only on request, encrypted key, redirects refused, answers cleaned. Risks it does not mention:

- **Saved key and changed address.** If the address changes and the stored key is kept, the next model list or test sends the key to the new server. Ask for the key again when the address changes. This is m14 again.
- **An address is not always "our own".** FR-31.1 accepts any compatible server, including a public one. The admin page should warn when the address is not on a private network, because text would then leave it.
- **The model server keeps its own records.** llama.cpp and similar servers can log prompts and may offer a status page showing other people's text. Only our API should be able to reach that server, and its prompt logging should be off.
- **Requests made by our server.** The address lets an org admin make the API call internal addresses. Show a fixed explanation on failure, never the raw reply, and refuse link-local addresses such as cloud metadata.
- **Plane's two AI endpoints already exist** (`plane/app/views/external/base.py`). They accept any prompt and return unclean HTML. Keep them disabled in the gate and write ours.
- **Load.** A slow model holds an API request open. Set a time limit and a limit per person.

## Not checked

- Nothing was run: no server, build, test, PDF, right-to-left page or load test. All statements about speed and layout are from reading.
- About 13 citations were only confirmed to exist, not judged. The "30 background tasks" count was not repeated.
- Plane's route code was sampled (about 80 of 234 app patterns, chosen by risk), not read in full. The 75 token routes and 25 public routes were not read one by one, because the design disables them.
- Counts of physical classes and hardcoded text come from regular expressions and are approximate.
- Whether Caddy replaces forwarded headers as described, and whether the settings variable overrides `pytest.ini`. The design lists both as unverified.
