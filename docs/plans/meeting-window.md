# A new Meeting from Plane's New work item window: ticket TK-444

**Numbers.** The highest ticket number in this repository was TK-443, so this is TK-444. If the ticket vault already uses it, renumber it.

| Ticket | What | FR | Needs | Branch |
|---|---|---|---|---|
| TK-444 | "Work item \| Meeting" in the New work item window | FR-33.1, FR-33.3, FR-33.5 | TK-440, TK-441 | `feat/tk-444-meeting-window` |

## TK-444: the switch and the block

- The switch "Work item | Meeting" sits beside Plane's project chip (design-ui 8.24). It shows for a new item of a project, not when an item is changed or copied, and not for a request type or a personal task.
- With "Meeting" the window's title is "New meeting" and the block of TK-441 (start, end, place, join link, participants) appears under the custom fields. The block's inputs move out of `panel-edit.tsx` into one part that both use, so the two never differ.
- Plane's start date and due date chips follow the block's start and end as the person types, in the person's time zone. The server sets them again from the organization's time zone when it saves the Meeting (FR-33.5).
- Save checks the block like the custom fields: what is wrong shows under its input and Plane's Save does nothing. After Plane has made the item, `PUT items/{id}/meeting/` makes it a Meeting. If that fails, the toast "The work item was created. Its meeting time was not saved." with "Open", as the custom fields do.
- A draft has no Meeting: Plane's drafts are another table. "Create more" keeps "Meeting" chosen and empties the block.
- Patch WM3: `components/issues/issue-modal/provider.tsx` (the block's state and its check and save beside the custom fields') and `form.tsx` (title, switch, block).
- Built as `orgdesk/meetings/window-meeting.tsx`, with the inputs in `orgdesk/meetings/inputs.tsx` for both forms. Propel has no segmented control, so the switch is its contained tabs, as the language switch of the request type builder. One line is not in the design's table and was added: "What to create", the switch's name for screen readers.

## TK-445: a Meeting on the rows of a list, a board and the calendar

| Ticket | What | FR | Needs | Branch |
|---|---|---|---|---|
| TK-445 | The time and "Join" chips on list rows and board cards; the start time in a calendar block | FR-33.2 | TK-440 | `feat/tk-445-meeting-rows` |

- List rows and board cards get a chip "10:00 to 10:30" after Plane's own, in the reader's time zone, and "Join" when the Meeting has a link. The time chip is the last chip to collapse when a row is narrow; "Join" comes after it.
- A calendar block shows the start time before the title.
- The rows of one screen ask together, at most 200 at a time, and only when a project the reader can read has a Meeting (`meetings/meta/`). A Meeting saved in its section or made in the New work item window shows on its row at once.
- The table layout is left for a later ticket: a chip there needs a column of its own.
- Patch WM4: `components/issues/issue-layouts/properties/all-properties.tsx` and `components/issues/issue-layouts/calendar/issue-block.tsx`.
- Built as `orgdesk/meetings/row-chips.tsx` with the store `orgdesk/meetings/rows.store.ts` (tested in `rows.store.test.ts`). The time chip's tooltip gives both moments in full. A hidden time chip shows its range in the "+N" menu, and a hidden "Join" opens the link from there.

## TK-450: a Meeting column in the table layout

| Ticket | What | FR | Needs | Branch |
|---|---|---|---|---|
| TK-450 | A column "Meeting" in Plane's table layout, with the time and "Join" | FR-33.2 | TK-445 | `feat/tk-450-meeting-column` |

- Numbered TK-450, since TK-446 to TK-449 went to the screens of templates at the same moment. In the table each of Plane's chips is a column, so the chip of TK-445 becomes a column "Meeting" right after "Due date", with "10:00 to 10:30" in the reader's time zone and "Join" when the Meeting has a link. The cell of an item that is not a Meeting stays empty.
- The column shows only when a project the reader can read has a Meeting (`meetings/meta/`), and only while "Due date" is shown: it goes and comes with the dates, so the column picker gets no row of its own.
- The cell is only to be read, like "Created on". The time's tooltip gives both moments in full, and "Join" opens the link in a new tab without opening the row.
- Patch WM5: `components/issues/issue-layouts/spreadsheet/spreadsheet-view.tsx` (the column in the list), `spreadsheet-header.tsx` (its head), `issue-column.tsx` (its cell) and `components/issues/spreadsheet-columns-toggle.tsx` (kept out of the picker).
- Built as `orgdesk/meetings/table-column.tsx`, with the rule for where the column goes in `orgdesk/meetings/columns.ts` (tested in `columns.test.ts`). The rows store now also says whether the reader has any Meeting, which the column waits for before it shows.
