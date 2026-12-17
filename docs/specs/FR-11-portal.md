---
name: fr-11-portal
description: "Request portal"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-09]
---

# FR-11: Request portal

**Story:** As an employee, I want one simple place to ask for things, so that I do not need to know who handles what.

## Acceptance criteria

- **FR-11.1** The system shall show each person only the request types and issue types they hold the Requester role for, grouped by department and searchable.
- **FR-11.2** WHEN a person submits a request, the system shall show its number, its approval steps and what happens next.
- **FR-11.3** The system shall let people save a draft, attach files and cancel their own request until it is resolved.
- **FR-11.4** The requester shall see the current status, who it is waiting for, and every public comment.
- **FR-11.5** The system shall let a permitted person submit a request on behalf of someone else, recording both.
- **FR-11.6** The portal shall work fully on a phone.
- **FR-11.7** The system shall show, before submission, who will be able to read the request.

## Edge cases

- A person who loses the Requester role for a request type still sees requests they already submitted.
- A person who may only request sees "New request" and their own requests, and no department, folder, project or list.
- Pressing submit twice creates one request.
- File types and sizes are limited, and files are only served to people who can see the request.
