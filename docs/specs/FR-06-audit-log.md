---
name: fr-06-audit-log
description: "Audit log"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-04]
---

# FR-06: Audit log

**Story:** As an org admin, I want a history of important changes, so that I can answer who did what and when.

## Acceptance criteria

- **FR-06.1** The system shall record sign-ins, invitations, role and membership changes, request type changes, approval decisions, branding and sign-in settings, exports and deletions.
- **FR-06.2** Each entry shall hold who, what, when, where from, and the values before and after.
- **FR-06.3** Entries about a request, task or project shall refer to it by number. To a reader who may not open it, the entry shall show only the time, the action, the place and the number, and a filter shall not reveal what is hidden.
- **FR-06.4** Emergency access, sharing with org admins and self-granted access shall always be recorded with the reason given.
- **FR-06.5** Nobody shall be able to edit or delete entries in the product.
- **FR-06.6** The system shall let org admins filter and export the log.
- **FR-06.7** The system shall never record passwords, tokens or secrets.

## Edge cases

- An action done by an automation rule names the rule.
- A deactivated person's name still appears.
