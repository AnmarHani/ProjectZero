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
- **FR-29.4** The system shall bring the person's work together in Plane's existing "Your work" page, and the app shall open on it. Its tabs shall be Overview, Assigned to me, My teams, Personal tasks, My requests, To resolve, Approvals, Drafts and More; a tab that can never apply to the person is not shown. There shall be no "Home" page and no second page for a person's or their teams' work.
- **FR-29.5** The system shall let the owner move a personal task into a project they can add to, after warning that its members will see it.
- **FR-29.6** The Overview shall show what waits for the person (decisions to make, requests to resolve, tasks due today), the first rows of "Assigned to me" and of "My teams", the search for a request type, today's personal tasks, quick links and what they opened last.
- **FR-29.7** The sidebar shall hold the person's own pages (Your work, Inbox, Stickies), Dashboards, the organization with the departments the person may open (FR-36.2), and "More" at the end, and nothing else.

## Edge cases

- Moving a task into a project cannot be undone by making it personal again.
- When a person is deactivated, their personal tasks stay closed and are deleted with the account.
- Personal tasks cannot be assigned to someone else.
