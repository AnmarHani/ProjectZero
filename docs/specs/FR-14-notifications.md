---
name: fr-14-notifications
description: "Notifications and approvals inbox"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-12, FR-13]
---

# FR-14: Notifications and approvals inbox

**Story:** As an approver, I want one list of what needs my decision, so that nothing waits on me unnoticed.

## Acceptance criteria

- **FR-14.1** The system shall give each person a "My approvals" tab in the "Your work" page (FR-29.4) with everything awaiting their decision, oldest first.
- **FR-14.2** The system shall notify people in the product and by email when they must act, when their request changes, and when they are mentioned.
- **FR-14.3** People shall be able to turn off notifications that need no action.
- **FR-14.4** The system shall let approvers open a request from an email, and shall require sign-in before any decision.
- **FR-14.5** Emails shall use the organization's branding and the recipient's language.
- **FR-14.6** IF email cannot be sent, THEN the system shall retry and show org admins a warning.

## Edge cases

- Several updates within a few minutes are combined into one email.
- Private notes never appear in a requester's notifications.
