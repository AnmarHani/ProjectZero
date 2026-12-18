# After a Meeting, ask whether it is done: tickets TK-438 and TK-439

Added on 2026-12-18 at the owner's request: when a Meeting's time has passed and it is still open, ask its assignees whether it is done when they enter, and settle it from Calendly where Calendly can tell. Spec: FR-33.30 to FR-33.34 in [FR-33](../specs/FR-33-meetings.md). Design: "After a Meeting" in section 11.12 of [design.md](../design.md).

**Numbers.** The highest ticket number in this repository was TK-437, so these are TK-438 and TK-439. If the ticket vault already uses them, renumber these and keep the order.

**What Calendly can tell.** It knows that a meeting was cancelled, which TK-237 already follows, and that the host marked an invitee as a no-show by hand. It does not know whether a meeting took place or went well. So nothing is closed by itself: a no-show mark is shown in the question as a hint, and the person answers.

| Ticket | Title | Spec | Needs | Branch |
|---|---|---|---|---|
| TK-438 | Ask whether an ended Meeting is done: the server | FR-33.30, FR-33.31, FR-33.33, FR-33.34 | TK-230 meetings, TK-236 reading | `feat/tk-438-meeting-ended` |
| TK-439 | Ask whether an ended Meeting is done: the window | FR-33.30, FR-33.32, FR-33.34 | TK-438 | `feat/tk-439-meeting-ended-window` |

## TK-438: the server

- `items/meeting_models.py`: `MeetingQuestion` (`od_items_meeting_question`: meeting, user, `ask_after`, `stopped`, one row per pair) and on `Meeting` the fields `no_show` (`""`, `some`, `all`) and `no_show_read_at`. Migration `items/0012`.
- `items/meeting_ended.py`: `asked(user, now)` gives the Meetings to ask about and `answer(user, item_id, answer, now)` keeps "Later" or "Keep open".
- `GET meetings/ended/` and `POST meetings/ended/{item_id}/`, as in the endpoints table of 11.12.
- `items/calendly/client.py`: each invitee says whether it is marked as a no-show. `items/calendly/reading.py`: the step that reads the no-show marks of Meetings that ended, at most 50 per reading, twice per Meeting.
- Tests: who is asked and who is not (not an assignee, no right to edit, closed, cancelled, deleted, archived, older than 30 days, not ended), "Later" and "Keep open" for one person only, the 10 and `more`, the two states and null; the no-show reading for all, some and none, twice and not a third time, and nothing of a person kept.

## TK-439: the window

- `orgdesk/meetings/ended-window.tsx`, mounted by patch WM2 in `components/common/modal/global.tsx`. It asks `meetings/ended/` once a session, after sign-in, and opens only when the list has a Meeting.
- One row for each Meeting: title, project and time in the reader's time zone, the no-show hint, and the buttons "Done", "Didn't happen" and "Keep open". "Done" and "Didn't happen" send Plane's update of the work item's status through the issue store, so the history names the person. "Ask me later" closes the window and sends "Later" for every row that was not answered.
- Texts in `i18n/{en,ar}/meetings.json`.
