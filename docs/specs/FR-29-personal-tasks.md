---
name: fr-29-personal-tasks
description: "Personal tasks"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-04]
---

# FR-29: Personal tasks

**Story:** As an employee, I want a private list of my own tasks, so that I can plan my day in the same place as my other work.

## Acceptance criteria

- **FR-29.1** The system shall let each person keep personal tasks with a title, notes, due date, priority, checklist, reminder and repeat schedule.
- **FR-29.2** A personal task shall be visible only to its owner. Nobody else shall see it or its existence, including managers and org admins, and emergency access shall not apply to it.
- **FR-29.3** Personal tasks shall be left out of every count, dashboard and workload, for everyone. Only the owner's own export shall include them.
- **FR-29.4** The system shall bring the person's work together in Plane's existing "Your work" page, as tabs beside the ones already there: personal tasks, assigned work items, their requests, requests to resolve and pending approvals. It shall not add a second page for this.
- **FR-29.5** The system shall let the owner move a personal task into a project they can add to, after warning that its members will see it.

## Edge cases

- Moving a task into a project cannot be undone by making it personal again.
- When a person is deactivated, their personal tasks stay closed and are deleted with the account.
- Personal tasks cannot be assigned to someone else.
