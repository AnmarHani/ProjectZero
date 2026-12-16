---
name: fr-13-queue
description: "Department queue and request lifecycle"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-12]
---

# FR-13: Department queue and request lifecycle

**Story:** As a resolver, I want a clear queue of approved work, so that I know what to do next.

## Acceptance criteria

- **FR-13.1** A request shall move through Draft, Waiting for approval, Open, In progress, Waiting for requester, Resolved and Closed, with the exits Changes requested, Rejected and Cancelled.
- **FR-13.2** WHILE a request waits for approval, its status shall name the step, such as "Waiting for approval (step 2 of 3: IT budget)".
- **FR-13.3** Resolvers shall see requests in their queue only once open. Department managers shall see all submitted requests.
- **FR-13.4** The system shall let resolvers take an unassigned request, and let managers assign, reassign and change priority.
- **FR-13.5** Department managers shall be able to rename and add working statuses from Open onward, each linked to one of the standard ones.
- **FR-13.6** Resolvers shall be able to write private notes that the requester and approvers never see. A person who is the requester or an approver of a request does not see its private notes, whatever else they are.
- **FR-13.7** WHEN a request is resolved, the requester may confirm or reopen it; it shall close by itself after 5 working days without an answer.
- **FR-13.8** A request may be linked to tasks in a project.

## Edge cases

- Two resolvers take the same request: the first gets it and the second is told.
- A resolver leaves the group: their open requests return to the queue.
- Reopening after closing creates a linked new request.
