---
name: fr-15-time-targets
description: "Time targets and escalation"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-13]
---

# FR-15: Time targets and escalation

**Story:** As a department manager, I want response and resolution targets, so that late work is visible before it is a problem.

## Acceptance criteria

- **FR-15.1** The system shall let department managers set response and resolution targets by request type and priority.
- **FR-15.2** Time shall count only within the department's working hours and holidays.
- **FR-15.3** The response target shall start when a request becomes Open. Time waiting for approval shall be measured separately.
- **FR-15.4** WHILE a request is Waiting for requester, the resolution target shall be paused.
- **FR-15.5** WHEN a target reaches 80%, the system shall warn the resolver; WHEN it is missed, the system shall notify the department managers.
- **FR-15.6** The system shall let managers set a time target for an approval step, counted like the others (FR-15.2). What happens when it passes is in FR-12.15 and FR-12.16.
- **FR-15.7** The system shall keep whether each target was met, for dashboards.

## Edge cases

- Changing priority recalculates the target from the original start.
- A change to targets affects new requests only.
- Reopening continues the original resolution clock.
