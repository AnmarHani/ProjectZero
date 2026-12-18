---
name: fr-28-csv
description: "CSV and Excel import and export"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-08]
---

# FR-28: CSV and Excel import and export

**Story:** As a manager, I want to bring data in and take it out, so that moving from spreadsheets is easy and our data stays ours.

## Acceptance criteria

- **FR-28.1** The system shall import tasks from CSV, matching columns to fields, with a preview and a list of problems before anything is saved.
- **FR-28.2** The system shall export any view as CSV with the fields the person may see.
- **FR-28.3** The system shall let a person undo an import within 24 hours if its items have not changed since.
- **FR-28.4** IF a cell could run as a formula in a spreadsheet program, THEN the export shall make it safe.
- **FR-28.5** The system shall export what a project's or list's work items, a cycle, a module or a saved view shows as an Excel workbook (.xlsx) or as CSV: the rows that match its filters, in its order, with its visible columns, custom fields included where the person may see them. *(Added in SRS 2.2.)*
- **FR-28.6** In an Excel file, dates shall be dates, numbers shall be numbers, several values in one cell shall be separated by commas, the first row shall hold the column names and stay in view, and every column shall have a filter. In Arabic the sheet shall read from right to left and the column names shall be Arabic. *(Added in SRS 2.2.)*
- **FR-28.7** WHERE more than 20,000 rows match, the system shall say how many and ask the person to narrow the filters, instead of exporting part of them. *(Added in SRS 2.2.)*
- **FR-28.8** The file shall download at once. No copy shall be kept on the server, and each export shall be recorded in the audit log (FR-06). *(Added in SRS 2.2.)*

## Edge cases

- Arabic text imports and exports correctly in Excel.
- People are matched by email; unknown people are reported and never created.
- The board, calendar and timeline export the columns that are switched on under Display, as the table would show them.
- Grouping is not repeated as sections in the file; the grouped field is a column like any other.
- Sub-work items are in the file when "Show sub-work items" is on, as on screen.
- Personal tasks are never in these files (FR-29.3).
- A column the person may not see, such as a custom field limited to a role, is left out of the file, not shown empty.

## Decisions made for you

| # | Decision | Why |
|---|---|---|
| D-1 | The export downloads at once, from its own address, and is not a job in Plane's Exports page | Plane's background export writes a file to storage and shares it by a link that works for seven days for whoever holds it, also after the person has lost access. It exports whole projects and knows no filters. An export of what is on screen is small enough to make while the person waits |
| D-2 | At most 20,000 rows | About the size a person can still use in Excel, and small enough to make in a few seconds. Plane's Exports page keeps exporting whole projects for bigger needs |
| D-3 | Excel and CSV come from the same address with the same rows | One place decides what is exported, so FR-28.2 and FR-28.5 cannot drift apart |
