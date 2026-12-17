---
name: fr-03-groups-departments
description: "Departments and teams"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-02]
---

# FR-03: Departments and teams

**Story:** As an org admin, I want departments and teams, so that I can give access and route work without naming individuals.

Rewritten in SRS 2.0: groups are teams now, and a team belongs to the organization or to one department and has a lead. The picture is screen 9 of [structure.html](../mockups/structure.html).

## Acceptance criteria

- **FR-03.1** The system shall let org admins create departments and teams and manage their members.
- **FR-03.2** A person may belong to any number of teams and departments.
- **FR-03.3** A department shall have at least one manager.
- **FR-03.4** A department's managers shall manage their own department's members.
- **FR-03.5** The same audience picker, accepting people, teams, departments or everyone, shall be used wherever the product asks who.
- **FR-03.6** WHEN membership changes, access shall change within 1 minute without signing in again.
- **FR-03.7** A team shall belong either to the organization or to exactly one department. There shall be no departments inside departments and no teams inside teams.
- **FR-03.8** A department's managers shall be able to create, rename and delete the teams of their department.
- **FR-03.9** A team shall be able to have one or more leads, each of them a member. A lead shall be able to add and remove members and to make another member a lead, and shall not be able to change the team's name, its department or its roles.
- **FR-03.10** WHILE a team has no lead, the managers of its department, or org admins for a team of the organization, shall act in the lead's place.
- **FR-03.11** A team of a department shall be able to have members from other departments.
- **FR-03.12** The page of a team shall show its members, its leads and the places where the team has a role, to each person only the places they may know.
- **FR-03.13** A lead shall be able to make one invite link for their team. The link shall work only for email addresses of the organization's own domains, shall end after 7 days, and shall be able to be switched off or replaced at any time.
- **FR-03.14** WHEN a person uses an invite link, the system shall let nobody in before a lead of the team has approved them. A person who has no account yet gets one only with that approval, and org admins are told.
- **FR-03.15** The sign-in page shall never list teams.
- **FR-03.16** A signed-in person shall be able to ask to join a team that allows it, and a lead shall approve or decline. Each team shall have a switch for this, on for a new team of a department and off for a new team of the organization.
- **FR-03.17** There shall be no role for managing all teams: org admins and the managers of a department are the only ones besides the lead.

## Edge cases

- Deleting a team that is in use is refused, with a list of where it is used.
- A department's last manager can be replaced but not removed.
- A team's last lead can be removed: FR-03.10 then applies.
- A lead cannot give a person more than the team holds: adding a member is giving them the team's roles (FR-04.14).
- An invite link that has ended, was switched off or was replaced says so and offers nothing else.
- A person who was declined is told, and may ask again.
- What existed as a group before SRS 2.0 is a team of the organization without a lead.
