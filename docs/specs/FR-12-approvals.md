---
name: fr-12-approvals
description: "Approval chains"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-03, FR-09]
---

# FR-12: Approval chains

**Story:** As a department manager, I want requests approved by the right people in order, so that work starts only when it is authorized.

## Acceptance criteria

- **FR-12.1** An approval chain shall have zero or more steps, completed in order.
- **FR-12.2** A step's approvers shall be any mix of named people, groups and the roles "requester's manager" and "department manager".
- **FR-12.3** A step shall follow one rule: all must approve, or any one decides.
- **FR-12.4** WHEN a request is submitted, the system shall work out the approvers of every step and show them to the requester.
- **FR-12.5** WHEN a step begins, the system shall check that its approvers are still active.
- **FR-12.6** WHEN a step is complete, the system shall start the next step, or open the request if none remain.
- **FR-12.7** IF any approver rejects, THEN the system shall close the request as Rejected and require a reason.
- **FR-12.8** WHEN an approver sends a request back, the system shall require a comment, let the requester edit the form, and restart from step 1 on resubmission.
- **FR-12.9** The system shall let a chain or step apply only when a form answer matches a condition, such as a price above a limit.
- **FR-12.10** Nobody shall approve their own request.
- **FR-12.11** IF a step would be left without an active approver, THEN the system shall use the department managers, and then org admins, and shall flag it. The person asked gains access to that request only.
- **FR-12.12** Every decision shall be stored with the person, time, step, decision and comment, and shall not be editable.
- **FR-12.13** Approval statuses shall change only through decisions, never by editing the status.

## Edge cases

- The requester is a named approver or the role points to them: their own manager decides instead.
- The requester is in an approving group: the other members decide; if there are none, their own manager does.
- One person reached twice in the same step is asked once; in different steps, once per step.
- Two approvers decide at the same moment: the first decision is kept and the second person is told.
- A group changes after submission: approvers already worked out stay, except people who became inactive.
- The requester cancels while approval is pending: open approvals disappear from inboxes.
- A step whose condition does not apply is shown as skipped, with the reason.
