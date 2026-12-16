---
name: fr-24-templates-recurring
description: "Templates and recurring tasks"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-09]
---

# FR-24: Templates and recurring tasks

**Story:** As a project manager, I want to reuse plans and repeat routine work, so that I do not rebuild the same thing.

## Acceptance criteria

- **FR-24.1** The system shall let people save a project as a template with its tasks, fields, dependencies, views and dashboards, without its comments, files or people.
- **FR-24.2** WHEN a project is created from a template, the system shall move all dates relative to the new start date.
- **FR-24.3** The system shall create tasks on a daily, weekly, monthly or yearly schedule, or a set time after the last one is finished.

## Edge cases

- The 31st in a shorter month becomes its last day.
- If the server was down at the scheduled time, the task is created once afterwards.
