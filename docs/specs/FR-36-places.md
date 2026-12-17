---
name: fr-36-places
description: "One tree of places: folders, lists and moving"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-03]
---

# FR-36: One tree of places

**Story:** As an employee, I want everything of my organization in one tree, so that I find things where they belong and nothing has two homes.

Confirmed by the owner on 2026-12-17: [structure.md](../plans/structure.md), screens 1 and 6 of [structure.html](../mockups/structure.html).

## Acceptance criteria

- **FR-36.1** The system shall keep one tree: the organization holds departments and shared projects; a department holds folders, projects, lists, request types and issue types; a folder holds the same except folders.
- **FR-36.2** The sidebar shall show the tree under the organization's name, and shall show a person only the departments they are a member of or may open something in, and only the places in them that they have a role on. An org admin shall get no further departments there: they find all of them in the settings.
- **FR-36.3** Request types and issue types shall be in the tree only for the people who resolve or manage them. Everybody else reaches them through "New request".
- **FR-36.4** A "+" on the organization shall add a department or a shared project. A "+" on a department shall add a folder, a project, a list, a request type or an issue type, and on a folder the same without a folder. Each shall offer only what the person's roles allow.
- **FR-36.5** Every place shall have a menu with "People and roles", "Move" and "Settings", each only for those who may use it.
- **FR-36.6** A list shall hold work items for routine, repeating and shared tasks. It shall have the work items, views, docs and roles of a project, and no cycles and no modules.
- **FR-36.7** The system shall let a Maintainer or Manager turn a list into a project. A project shall be turned into a list only while it has no cycle and no module.
- **FR-36.8** The system shall let a project, a list and a folder be moved to another department, into and out of a folder, and a project or list also among the shared projects and back. A request type or issue type shall be moved only between the folders of its own department.
- **FR-36.9** Before a move takes effect, the system shall show who gains access, who loses it and who keeps it, and what happens to statuses and labels. Nothing shall change until the person confirms, and the move shall happen only as it was shown.
- **FR-36.10** A move shall need the Maintainer or Manager role at the place a thing leaves and at the place it goes to; leaving the shared projects needs that role on the project, and joining them needs an Admin. WHEN a move changes anybody's access, the system shall tell the managers of both places and record the lists that were shown.
- **FR-36.11** A moved thing shall take the roles of its new place and keep the roles given on itself.
- **FR-36.12** A folder shall be deleted only when it is empty.
- **FR-36.13** Creating, renaming, ordering, moving and deleting a place shall be recorded with who, when and what (FR-06).
- **FR-36.14** The words "Workspace" and "Home" shall not appear on any screen, and "Pages" shall be called "Docs" («المستندات»). Docs stay inside projects and lists.

## Edge cases

- A folder that holds request types stays in its department, because their requests are numbered there.
- A shared project is opened only by people who were given a role on it or on the organization.
- A department's queue of requests is no project in the tree and cannot be moved, renamed or deleted from it.
- A person with a role on one project inside a folder sees the folder and the department as the way to it, and nothing else in them.
- Names of folders are unique in their department in each language.
- What was open in the tree stays open after a reload.
