---
name: fr-03-groups-departments
description: "Groups and departments"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-02]
---

# FR-03: Groups and departments

**Story:** As an org admin, I want departments and groups, so that I can give access and route work without naming individuals.

## Acceptance criteria

- **FR-03.1** The system shall let org admins create groups and departments and manage their members.
- **FR-03.2** A person may belong to any number of groups and departments.
- **FR-03.3** A department shall have at least one department manager.
- **FR-03.4** Department managers shall manage their own department's members.
- **FR-03.5** The same audience picker, accepting people, groups, departments or everyone, shall be used wherever the product asks who.
- **FR-03.6** WHEN membership changes, access shall change within 1 minute without signing in again.

## Edge cases

- Deleting a group that is in use is refused, with a list of where it is used.
- A department's last manager can be replaced but not removed.
- Groups cannot contain other groups.
