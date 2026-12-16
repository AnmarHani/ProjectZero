# Design review 2

Reviewed on 2026-12-17: `docs/design.md` 1.1, ADR-001 to ADR-016, SRS 1.3 and the specs changed since review 1, including FR-31 and FR-32. Checked against the Plane `v1.5.2` source in this repository. `docs/design-ui.md` was left alone.

Paths are relative to `apps/api/` unless they start with `apps/`, `packages/` or `docs/`. "Line 284" alone means `docs/design.md:284`. Severity means the same as in review 1.

## Verdict

**Ready to build M1, after the document edits listed here.** There are no Blockers. All three old Blockers are fixed in mechanism, not only in words. Seven Majors remain or are new. Each has a fix of one to three sentences and none changes the architecture.

| Severity | Count | Needed before |
|---|---|---|
| Blocker | 0 | |
| Major | 7 | N1, N4, N5 and N7 before their M1 tickets (20, 24, 7, 8). N3 before M2, N2 before M3, N6 before M4 |
| Minor | 16 | Their own tickets |

None of the seven is a Blocker, because each leak is limited to org admins or to one detail of an item, or affects a "Should" feature.

Tickets 1, 2, 9 and 10 can be cut today. Nothing below touches them.

---

## 1. The old findings, tried again

### Blockers

| Finding | The failing sequence, repeated | Status |
|---|---|---|
| **B1** removed member keeps reading | Revoking the grant sets `is_active = false`. `GET /workspaces/<slug>/issues/` filters on that column, so Sara gets nothing. Adding her again reuses the row, so nothing counts double. I searched by script for membership checks that do not test `is_active`: one leaks a little (n1) | **Fixed** |
| **B2** org admin reaches requests unnoticed | Joining the group, naming himself stand-in and making himself manager each grow one of the four sets. Each is refused without a reason and is notified | **Fixed**, but the new stand-in fallback opens another way in (N2) |
| **B3** request waits forever | B is deactivated. A job takes the lock, B's assignment becomes `removed`, A's decision is enough and the step completes. If the job is lost, or a submission races it, the minute check does the same | **Fixed**. Two wording gaps (n2) |

**`repair_step` against a decision.** Both take the request's lock first, so one runs after the other. If the decision comes first, the repair finds a finished step. If the repair comes first, the decision finds its assignment removed and is refused. No order lost a decision or opened a request early.

### Majors

| Finding | Status |
|---|---|
| M1 no event from Plane's endpoints | **Partly.** The trigger is the right mechanism and the gate records deletions. The job key breaks it (N5), and rules lose their depth through it (N6) |
| M2 Viewer can write | Fixed. I checked Plane's write routes that name no project: turning a draft into a work item checks the project itself (`plane/app/views/workspace/draft.py`, `can_write_project`) |
| M3 audit filter | Fixed |
| M4 membership grants more than held | Fixed |
| M5 refusals differ | Fixed |
| M6 access kept after removal | Fixed for removal. A change from Member to Viewer is missed on an open page (n3) |
| M7 drafts | Fixed |
| M8 restricted fields | Fixed |
| M9 stand-ins | Fixed for all four cases. The fallback goes one step too far (N2) |
| M10 approver order | Fixed. One contradiction (n2) |
| M11 purge | Fixed |
| M12 list engine | Fixed |
| M13 Plane screens, project members | Fixed. Two screens are still missing (n12) |
| M14 untranslated text | Fixed, within the stated limit to M1 screens |
| M15 canary sweep | Fixed |
| M16 second relation path | **In words only** (N1) |

---

## 2. Majors

### N1. Patch P8 filters one of the three paths that return related items

**Evidence.** Lines 284 and 1227 say P8 filters "inside those two serializers, so both paths are covered". Three pieces of code return related items, and only one uses those serializers:

| Path | How it builds the answer | Covered |
|---|---|---|
| Item detail with `?expand=issue_relation` | `IssueRelationSerializer` | Yes |
| The relations list, which Plane's item page calls | `queryset.values(...)` (`plane/app/views/issue/relation.py:140-244`) | **No** |
| Lists with `?expand=issue_relation` | Builds each entry by hand (`plane/app/serializers/issue.py:886-936`) | **No** |

**Sequence.** Item WEB-5 is linked to SEC-12. Omar is a member of WEB only. He opens WEB-5, and the relations list returns SEC-12's name, state, priority and assignees.

**Breaks.** FR-04.13 and the FR-22 edge "Private task". My own fix text in review 1 was too short here: it named the two serializers as an addition to P8, and did not say so.

**Fix.** Filter in all three places. In `relation.py`, filter the base `queryset` at line 140 once, before it is split by type. Give the sweep one relation per path.

### N2. An org admin can become stand-in without naming himself

**Evidence.** Line 535 picks the stand-in from the chosen person, the approver's manager, "then the fallback of step 6". Step 6 ends with the holders of `org.access.manage`, who are the org admins. `org.people.manage` lets an org admin set leave for others.

**Sequence.** Omar is the approver and has no manager on record. An org admin sets Omar on leave without a stand-in, and sets the department's managers on leave. The refresh runs and the org admin becomes stand-in on every request waiting for Omar. He reads them and can decide them. No set in the reach comparison grew, so there is no reason and no notice. It can also happen by accident in a holiday week.

**Breaks.** FR-04.7 and FR-04.12. FR-16 allows only the chosen person and the approver's manager. FR-12.11 brings in org admins only when a step has no *active* approver, and an approver on leave is active and can still decide.

**Fix.** End the stand-in list at the department's managers. Remove org admins from it.

### N3. Org admins can see that personal tasks exist

**Evidence.**

- Line 1206: the gate writes an audit entry for six AI-assisted routes, and "create a personal task" is one of them. Redaction hides the actor but still shows the time and the action.
- Line 670: the failed email list shows recipient, kind and time. A personal task reminder that fails shows that Sara has a personal task.
- Failed jobs for reminders (line 860) and the owner's own export (FR-29.3 with FR-06.1) have the same effect.

**Breaks.** FR-29.2: "Nobody else shall see it or its existence, including managers and org admins".

**Fix.** Never write an audit entry for a personal task: not for creation, reminders or the owner's export. Show its failed emails and jobs with the neutral kind "reminder to self", without a recipient. The requirement conflict behind this is in section 4.

### N4. The deactivation preview tells an org admin who filed what

**Evidence.** `POST /api/od/people/{id}/deactivate` without `confirm` (line 802) returns open requests by department and request type for any named person. Nothing is deactivated and nothing is recorded.

**Sequence.** An org admin calls it for Sara and reads: HR, "Complaint about a colleague", one open request.

**Breaks.** FR-04.13, which forbids revealing an item through counts. Its list of exceptions does not include FR-02.6. The design follows FR-02.6 as amended, and that wording came from my first review. It was too generous: a name together with a request type is enough.

**Fix.** Return one total for requests and one for approvals, with no department or type. Managers of each department still receive their own list when the deactivation is confirmed. Record the preview in the audit log. Wording is in section 4.

### N5. The job table's unique key drops or blocks every second change

**Evidence.** Line 668: "Unique `dedupe_key` where not null", on a table that keeps rows in state `done`. The key merges emails about one item (line 1022) and trigger rows for one item (line 1433).

**Sequence.** Sara gets an update about IT-142 at 09:00, and the job is done at 09:05. At 11:00 there is another update with the same key, and the insert hits the unique index. If the conflict is ignored, she never gets a second email about that request. If it is not ignored, the error is raised inside the database trigger and **Plane's own save fails**, so a work item could be edited only once.

**Breaks.** FR-14.2, and FR-19 and ordinary editing from M4. Ticket 7 builds this table.

**Fix.** Make the key unique only `where state = 'queued'`. Let the trigger use `ON CONFLICT DO UPDATE` and merge the list of changed columns. Delete finished rows after a set number of days.

### N6. Automation rules can run in an endless loop

**Evidence.** Line 1020 stops a chain at depth 10. The depth travels with events from our services. But the trigger fires for every write to `issues`, whoever makes it, and it knows no depth. So a rule's own change also arrives as a fresh event at depth 0. A change made by `req.service` likewise produces two events.

**Sequence.** Rule 1: when the status becomes Open, set it to Review. Rule 2: when the status becomes Review, set it to Open. Each change comes back through the trigger at depth 0, and the limit is never reached.

**Breaks.** The FR-17 edge "stop after 10 steps". Every rule on a request also runs twice. Needed before M4.

**Fix.** Make the trigger the only source of events for these tables. The acting transaction sets a local database setting with its chain, depth and rule, and the trigger copies it into the job row. Rows with a different chain must not be merged with each other.

### N7. Long AI answers will be cut when an API process restarts

**Evidence.** Plane starts the API with `--max-requests 1200 --max-requests-jitter 1000` (`apps/api/bin/docker-entrypoint-api.sh:38`, the line the design cites for streaming). Each process restarts after 1,200 to 2,200 requests. When it does, uvicorn 0.29 stops reporting to gunicorn while it waits for open connections, and gunicorn 23 ends a process that is silent for 30 seconds. At the measured speed of one word every seven seconds, almost every answer lasts longer than that. The counter in Valkey then stays taken until it expires, so with the default of one run at a time nobody can use AI meanwhile.

Also check `GZipMiddleware`, which is in Plane's list (`plane/settings/common.py:132`). It compresses streamed responses and may hold back or garble small pieces.

**Breaks.** FR-31.14, and the M1 acceptance line about AI writing help. **Unconfirmed by running**: this comes from how the two servers are known to behave.

**Fix.** In our own entry script, start a second small API process for `/api/od/ai/` without `--max-requests`, and route to it in our Caddyfile. Mark the stream `Content-Encoding: identity`. Renew the Valkey counter every few seconds with a short expiry. Add both points to the half-day check that opens ticket 8.

---

## 3. Minors

| # | Finding | Fix |
|---|---|---|
| n1 | `users/last-visited-workspace/` returns every membership row, active or not, with the project's name and description (`plane/app/views/workspace/user.py:100`). A soft-deleted row was hidden from it; a deactivated row is not | Answer the address with our view, or disable it |
| n2 | `repair_step` marks every ineligible approver as `removed`, including one who already decided. And when a step starts, line 524 runs "the same function", which expands groups again, then says people stay even if their group changed | Touch only `waiting` rows. At the start of a step run steps 4 to 7 on the stored rows. If a removed person is needed again, reuse the row, because the pair is unique |
| n3 | Patch L2 asks only whether a connection may still *read*. A Member who becomes a Viewer can keep writing in an open page | Apply the `read_only` value that the same endpoint already returns (`plane/app/views/page/live.py`) |
| n4 | FR-31.13 asks for the warning *before* saving. Line 1144 returns it as the result of saving | Return it from the model list call, and refuse to save a public address without a confirm flag |
| n5 | The address is checked only when saved, but a name can point elsewhere later. The model list accepts a typed address, and nothing says the stored key is not used with it. The console's own endpoint can change `LLM_BASE_URL` without deleting the key | Check the resolved address on every connection. Use the stored key only with the stored address. Put the same rule in patch P5 |
| n6 | The AI-assisted mark is a header set by the browser. A person can add it to a manual change or leave it out. They can only mislabel their own changes | Have `ai.propose` return a signed, short-lived ID that the gate checks, or state this limit in the design |
| n7 | Bulk changes may cover custom fields, but saving those uses `PUT …/values`, which is not one of the six routes, so it would answer 400 | Add that route, or limit FR-32.6 to built-in fields |
| n8 | From M3, a resolver's AI summary of a request could include private notes and then be posted as a public comment (FR-13.6) | Leave private notes out of summaries |
| n9 | Ten minutes at the measured speed is about 85 words, or roughly four proposed items. Nothing says what happens to rows already shown when time runs out | Keep them. Tell the owner that this server suits one person at a time and short answers |
| n10 | Django picks a view by address, not by method. Our `projects/` view handles `POST`, so Plane's `GET` on the same address would answer 405 | Require each such view to extend Plane's view and keep its other methods |
| n11 | `od_org_person.locale` repeats `profiles.language` (`plane/db/models/user.py:251`), which Plane's language picker writes. Emails could use the wrong language | Drop the column and read Plane's |
| n12 | Two screens are missing. Emergency access has an endpoint and no screen. An org admin cannot open the Members page of a project he is not in, so nobody can appoint a new manager when the last one leaves | Put both on the Organization tab (ticket 30) |
| n13 | `core` may not import `org`, but `core.notify()` and the audit list both need `access.can_open()` | Let `org` register that check with `core` at start-up |
| n14 | The gate writes the audit entry after Plane's view has finished. If that write fails, a deletion stays unrecorded | Run marked routes in one transaction with the audit entry |
| n15 | Plane's addresses for accepting an invitation or leaving (`invitations/<pk>/join/`, `users/me/workspaces/invitations/`, `members/leave/`) write membership rows and are not mentioned | List them as disabled in 5.5 |
| n16 | FR-32.11 names four places. The design also uses a list's header and the request catalogue, which FR-32.5 and FR-32.6 need | Add both places to FR-32.11 |

---

## 4. FR-31 and FR-32: what was tried

| Attempt | Result |
|---|---|
| A member uses the server address to reach internal services | Not possible. Members never see or set it, and errors are fixed texts |
| An org admin does | He can point it at an internal address, which is the purpose. Raw replies are never shown, and redirects and link-local addresses are refused. What remains is learning whether an internal address answers. Accept it, with n5 |
| The stored key leaks | Closed by deleting it on a change of address, except for n5 |
| Private text reaches the model | Holds. Only the person's text or the one open item is sent, loaded with their own access. Questions and bulk changes send no items |
| Private text reaches a log | Holds on our side. Plane's request logger writes the address and status, not the body. The AI server's own logs are named in the deployment guide |
| Text in a work item steers the assistant | It can produce odd proposal rows and nothing else. The person sees every row, and no row kind approves, deletes or changes access. The design is right not to use tool calling |
| A proposal saves something the person could not do by hand | Holds. Saving is the person's own call, through the gate |
| Streams exhaust the server | Holds. One run per person and one in total, without a worker thread per stream. Waiting people each hold a connection, which is cheap. The real risk is N7 |
| The AI mark is forged | Possible, and limited to one's own changes (n6) |

**Missed conflict.** FR-32.10 records every confirmed change, and FR-32.1 can create personal tasks, while FR-29.2 hides their existence. Suggested FR-32.10: "The audit log shall record confirmed changes to work items and requests under the person's name, marked as made with AI help. Nothing about a personal task is recorded."

## 5. NFR-15: does anything still duplicate Plane?

Almost nothing. The eight separate things in section 4.2 have real reasons, and I agree with each. Two remain:

- `od_org_person.locale` is a true duplicate (n11).
- `od_core_notify_pref` sits beside Plane's `UserNotificationPreference` without a reason in section 4.2. The reason is sound, because Plane's table has one fixed column per kind and no Plane table may gain one. Add the line.

The read-only item view for emergency access is also separate, and belongs in section 4.2.

## 6. The spec edits

No edit reverses an owner decision. FR-14.1 and FR-29.4 follow the owner's request to bring everything into "Your work". The sentence "No privacy rule was loosened" in the SRS changelog is fair, with three remarks:

- **FR-02.6** is stricter than before but still says too much (N4). Suggested: "…and show in total how many open requests and approvals depend on them. The managers of each department shall see which ones."
- **FR-04.6** adds one reader, the person who submitted the request. They wrote it, so nothing new is revealed, but it is an addition.
- **FR-17.4** lets a department's rule create a task in a project. If the task copied the request's title, project members would read it. Add: "It shall carry the request's number and no text from the request, unless the author wrote that text into the rule."

## 7. M1 ticket order

Most of the order is right. These tickets cannot be finished with only the tickets before them:

| Ticket | Missing | Fix |
|---|---|---|
| **21** Invitations | 16. An invited person gets access only when the projector writes the membership rows | After 16 as well |
| **8** AI writing help | 5 also builds the instance view that carries the flag. 12 holds the Arabic labels that FR-31.7 needs | After 5. Arabic labels follow in 12 |
| **13** Notices | 15, for "may this person open it?", but 15 itself waits for 13 | Ship 13 with a check that refuses item notices until 15 registers the real one (n13) |
| **6** Audit log | 15, for the read permission and the redaction | Keep the table, the writing and the gate hook in 6. Move the list, filter and export to 30, and make 30 depend on 15 |
| **7** Jobs and email | 2, for its failure and retry endpoints | Move the endpoints to 28 and 30 |
| **25** Groups, departments, roles | 16 for the effect, 21 for "why" on a member row | Add both |
| **34** Access matrix | Every ticket with an endpoint, not only 30 | After 18 to 30 |
| **33** Backups | 17 or 30, for the page where org admins see the status | Keep the scripts in 33 and show the status in 30 |
| **9** Promotions check | It fails while Billing is still mounted, until 17 | Allow that entry until 17, or remove Billing in 9 |

**What can run in parallel first.** Ticket 1 alone. Then 2, 7 (without endpoints), 9 and 10 together. After 2: 3, 4, 5 and 6. After 10: 11 and 12. Ticket 8 follows 5.

## 8. Not checked

- Nothing was run. N7 and everything about streaming, compression and right-to-left layout come from reading and from known server behaviour.
- About 20 of the new citations were opened. They support what they are cited for, except the conclusion drawn at line 284 (N1). The patch register adds up to 44 entries, 75 files for M1 and 109 in total, as stated.
- The estimate of 130 patched files after M1 and up to 200 by M5 was not tested. It is the main cost of NFR-15. Timing a real Plane merge during M1, as the design plans, is the right control.
- Whether Plane's member pages and layouts accept the new views and store type. The design lists this as unverified too.
- The quality of the owner's model.
