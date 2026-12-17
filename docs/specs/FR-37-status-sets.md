---
name: fr-37-status-sets
description: "Status groups, status sets, and what adds up from the organization to a project"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-36, FR-08, FR-09]
---

# FR-37: Status groups and sets, and what adds up

**Story:** As a manager, I want the same statuses, labels and fields across my department's projects, so that lists and dashboards mean the same everywhere.

Confirmed by the owner on 2026-12-17: screen 8 of [structure.html](../mockups/structure.html).

## Acceptance criteria

- **FR-37.1** Statuses of work items shall belong to one of six groups, which are fixed and cannot be renamed, added to or removed: Backlog, Todo, In progress, Blocked, Done and Cancelled.
- **FR-37.2** A work item in a status of the group Blocked shall count as not finished everywhere: in counts, charts, filters, cycles and dashboards.
- **FR-37.3** Each group shall start with one status of its own name. The system shall let people add their own statuses to a group, each with a name in English and in Arabic.
- **FR-37.4** A status shall be deleted only when no work item has it, or after the person chose the status that its work items move to. The groups Todo and Done shall always keep at least one status.
- **FR-37.5** Statuses shall be kept in named sets. The organization shall have one standard set. A department shall be able to have sets of its own. A project or list shall use exactly one whole set, of the organization or of its department.
- **FR-37.6** Org admins shall change the organization's sets, and the Maintainers and Managers of a department its sets. A change to a set shall hold at once in every project and list that uses it.
- **FR-37.7** WHEN a project or list changes to another set, the system shall show which status each of its statuses becomes, by group, and how many work items that moves, before anything changes.
- **FR-37.8** Labels, work item types, custom fields and templates shall be defined at the organization, a department or a project, and a project or list shall offer the sum of the three. A lower level shall add to what comes from above and shall not change or hide it.
- **FR-37.9** WHEN a project or list moves to another department, labels and fields that came from the old department and are in use shall stay on its work items as the project's own, and its statuses shall follow FR-37.7.
- **FR-37.10** WHEN an existing system changes to status sets, every project shall keep the statuses it has, as a set of its own that its Maintainers go on changing, so that no work item changes its status and nobody loses a right. A new project or list shall choose a set of the organization or of its department.

## Edge cases

- The statuses of requests (FR-13.1, FR-13.5) are the department's own and are not part of a set.
- A set that a project or list uses cannot be deleted; the answer lists where it is used.
- A status in use by a rule, a template or a saved view is named in the question before it is deleted.
- "Pending" and similar words are names an organization gives its own statuses; the product's own texts do not use them.
- A label or field with the same name at two levels is shown once, with the level it comes from.
