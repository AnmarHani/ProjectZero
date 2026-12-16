---
name: fr-16-stand-ins
description: "Approver stand-ins"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-12]
---

# FR-16: Approver stand-ins

**Story:** As an approver going on leave, I want someone to decide for me, so that requests keep moving.

## Acceptance criteria

- **FR-16.1** The system shall let a person set leave dates and one stand-in, and let org admins set it for them. An org admin who names themselves is giving themselves access (FR-04.12).
- **FR-16.2** WHILE an approver is on leave, the system shall send their new and pending approvals to the stand-in as well.
- **FR-16.3** The first decision by either of them shall count.
- **FR-16.4** The record shall show "Sara for Omar" style wording, naming who decided and for whom.
- **FR-16.5** A stand-in shall see only the requests they are asked to decide.

## Edge cases

- The stand-in is the requester: the approver's manager decides instead.
- The stand-in is also on leave: their own stand-in is not used; the approver's manager decides.
- The stand-in is already an approver in the same step: in an "all" step, one decision counts for both and the record says so.
