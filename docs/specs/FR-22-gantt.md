---
name: fr-22-gantt
description: "Gantt planning"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-10]
---

# FR-22: Gantt planning

**Story:** As a project manager, I want a real plan on a timeline, so that I can see what depends on what.

## Acceptance criteria

- **FR-22.1** The system shall show tasks on a timeline by day, week, month and quarter, with sub-tasks and milestones.
- **FR-22.2** The system shall support the four dependency types (finish to start, start to start, finish to finish, start to finish) with an optional delay.
- **FR-22.3** WHEN a task moves, the system shall show which dependent tasks would move and ask before moving them.
- **FR-22.4** The system shall let project managers save a baseline and compare it with the current plan.
- **FR-22.5** The timeline shall show progress, today's line and late tasks.
- **FR-22.6** (Could) The system shall highlight the critical path.

## Edge cases

- A dependency that would form a loop is refused.
- A task without dates is listed beside the timeline.
- Dependencies on tasks in projects the viewer cannot open appear as "Private task".
