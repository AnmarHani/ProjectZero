---
name: fr-02-people
description: "People, managers and invitations"
project: ClickUp
type: spec
status: validated
priority: must
requires: []
---

# FR-02: People, managers and invitations

**Story:** As an org admin, I want to invite people and record who manages them, so that access and approvals follow our structure.

## Acceptance criteria

- **FR-02.1** The system shall let org admins invite people by email, one at a time or from a CSV file, with groups, departments, manager and roles set in advance.
- **FR-02.2** WHEN an invited person first signs in, the system shall apply everything set in the invitation.
- **FR-02.3** IF a person registers with a password, THEN the system shall require the secret link from their invitation.
- **FR-02.4** Invitations shall expire after 7 days and be cancellable.
- **FR-02.5** The system shall record at most one manager per person and shall refuse reporting loops.
- **FR-02.6** WHEN a person is deactivated, the system shall end their sessions at once, keep their history, and show how many open requests and approvals depend on them, by department and request type. The managers of each department shall see which ones.

## Edge cases

- Two spellings of the same address that differ only in capital letters are one person.
- The last org admin cannot be deactivated or lose the role.
