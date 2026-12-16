---
name: fr-26-workload
description: "Workload view"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-25]
---

# FR-26: Workload view

**Story:** As a manager, I want to see who has too much or too little, so that I can balance work fairly.

## Acceptance criteria

- **FR-26.1** The system shall show each person's planned hours per day or week against their available hours, across all projects.
- **FR-26.2** Available hours shall take account of working days, holidays and leave.
- **FR-26.3** The system shall spread an item's estimate across its working days.
- **FR-26.4** The system shall let managers move or reassign tasks from this view when they have permission to.
- **FR-26.5** Work in projects the viewer cannot open shall count as "Other work" without details.

## Edge cases

- Items without an estimate or dates are listed separately, not counted as zero.
