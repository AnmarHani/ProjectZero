---
name: fr-28-csv
description: "CSV import and export"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-08]
---

# FR-28: CSV import and export

**Story:** As a manager, I want to bring data in and take it out, so that moving from spreadsheets is easy and our data stays ours.

## Acceptance criteria

- **FR-28.1** The system shall import tasks from CSV, matching columns to fields, with a preview and a list of problems before anything is saved.
- **FR-28.2** The system shall export any view as CSV with the fields the person may see.
- **FR-28.3** The system shall let a person undo an import within 24 hours if its items have not changed since.
- **FR-28.4** IF a cell could run as a formula in a spreadsheet program, THEN the export shall make it safe.

## Edge cases

- Arabic text imports and exports correctly in Excel.
- People are matched by email; unknown people are reported and never created.
