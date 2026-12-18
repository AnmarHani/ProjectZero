# The Meeting section of a work item: tickets TK-440 and TK-441

Added on 2026-12-18. The owner asked that a Meeting's work item show its join link and participants in its details. They are kept in the Meeting and never in the description, because the description is copied into search, history, exports and AI prompts (FR-33.24). This is the second row of patch WM1 in section 11.12 of [design.md](../design.md), with the screen of 8.24 in [design-ui.md](../design-ui.md). Spec: FR-33.2, FR-33.3, FR-33.18 and FR-33.26 in [FR-33](../specs/FR-33-meetings.md).

**Numbers.** The highest ticket number in this repository was TK-439, so these are TK-440 and TK-441. If the ticket vault already uses them, renumber these and keep the order. The other two rows of WM1 (the switch in "New work item", and the time chip in list, board, table and calendar rows) and the settings page "Meetings" (W15) are not part of these two tickets.

| Ticket | Title | Spec | Needs | Branch |
|---|---|---|---|---|
| TK-440 | The Meeting section in the Properties panel: reading | FR-33.2, FR-33.18, FR-33.26 | TK-230 meetings, TK-236 reading | `feat/tk-440-meeting-panel` |
| TK-441 | The Meeting section in the Properties panel: changing a Meeting by hand | FR-33.3 | TK-440, TK-232 | `feat/tk-441-meeting-panel-edit` |

## TK-440: reading

- `orgdesk/meetings/panel-section.tsx`, mounted by patch WM1 in `components/issues/issue-detail/sidebar-sections.tsx` after the custom fields, so the item page and the peek view both show it. Not for an archived item.
- It asks `GET meetings/meta/` once and, when `in_use`, `POST meetings/read/` with the item's ID. An item that is not a Meeting, or that the server leaves out, shows nothing.
- Plane's `IssueDetailSidebarGroup` titled "Meeting" with `SidebarPropertyListItem` rows: Starts, Ends, the time zone line, Place (or "Phone call"), Join link with "Join" (or the two lines for a link Calendly has not made yet or could not make), Hosts in Calendly, Participants with email, "In your organization" and "Answers", "and N more", and the lines for removed answers and names. Moved and cancelled are one line each at the top, with an icon and Plane's warning and danger colours. A Meeting that follows Calendly ends with "Booked in Calendly. Time, place and participants are changed there."
- Loading: nothing. Plane's answer for an item does not say its type, so the section cannot know that the item is a Meeting before the read comes back, and a skeleton would flash on every task. Error: "Could not load the meeting." with "Retry"; Plane's part of the item still works.
- Texts in `i18n/{en,ar}/meetings.json` under `panel`.

## TK-441: changing a Meeting by hand

- "Edit" in the section when `can_edit` and not `set_in_calendly`. The form has the start and end (date and time, the end 30 minutes after the start by default), place, join link and the participants with name and optional email, "Add a participant" and "Remove", and "Save" and "Discard".
- "Save" sends `PUT items/{item_id}/meeting/`. A `422 invalid_meeting` shows each field's problem under it; `409 set_in_calendly` shows its sentence and reads the Meeting again. After a save the item is read again, because the server moved its start and due dates (FR-33.5).
- Built as `orgdesk/meetings/panel-edit.tsx`, which takes the place of the rows while it is open. "Edit" stands under the rows and shows only when Plane does not lock the item. The inputs are the custom fields' own (date and time, text, link). A new start keeps the meeting's length. The form checks what the server would refuse before it asks (both times, end after start, 7 days at most, a name for each participant, a whole and unique address, 50 at most), and the server's codes land under the same fields. A participant whose address stays the same keeps their answers.
