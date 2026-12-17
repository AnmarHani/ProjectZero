---
name: fr-38-team-work
description: "Work given to a team: take it, join it"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-03, FR-04, FR-13, FR-29]
---

# FR-38: Work given to a team

**Story:** As a manager, I want to give a task or a request to a team instead of one person, so that whoever is free takes it and everybody sees who has it.

Confirmed by the owner on 2026-12-17: screen 5 of [structure.html](../mockups/structure.html).

## Acceptance criteria

- **FR-38.1** Every work item and every request shall have one optional field "Team" beside its assignees.
- **FR-38.2** Only a team that can do the work there shall be offered: one that holds the Editor, Maintainer or Manager role for the project or list, or the Resolver or Manager role for the request type.
- **FR-38.3** WHILE a work item or request has a team and is not finished, the members of that team shall find it under "Your work", "My teams", grouped by team.
- **FR-38.4** The system shall let a member of the team take the item, which makes them an assignee. The team shall stay on the item.
- **FR-38.5** The system shall let another member of the team join an item that somebody has, and let an assignee leave it.
- **FR-38.6** "Your work" shall show "Assigned to me" and "My teams" as tabs and as blocks of the Overview.
- **FR-38.7** Giving to a team, taking, joining and leaving shall be recorded on the item with the person and the time.
- **FR-38.8** Lists, saved views and dashboards shall be able to filter and group by team.

## Edge cases

- Two members take the same request at the same moment: the first gets it, and the second is told and can join (FR-13).
- A team member who cannot open the item for another reason sees it through the team's role, never through the field: the field gives no access.
- A team loses its role in the place: it stays named on the item, is not offered any more, and its members no longer find the item under "My teams".
- A request with a team and nobody on it is "Open"; the first to take it makes it "In progress" (FR-13).
- A personal task has no team.
