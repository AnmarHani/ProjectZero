---
name: fr-25-time-tracking
description: "Time tracking"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-04]
---

# FR-25: Time tracking

**Story:** As a person doing the work, I want to log time easily, so that estimates and reports reflect reality.

## Acceptance criteria

- **FR-25.1** The system shall let people log time on tasks and requests with a timer or by hand, with a note.
- **FR-25.2** The system shall compare time logged with the estimate on each item, project and client.
- **FR-25.3** The system shall give each person a weekly timesheet.
- **FR-25.4** People shall edit their own entries; managers shall be able to lock a past period.
- **FR-25.5** Time shall be usable in dashboards, formulas and PDFs.

## Edge cases

- One running timer per person; a timer left for 12 hours stops and asks for the correct time.
- Entries follow the work item if it moves to another project.
