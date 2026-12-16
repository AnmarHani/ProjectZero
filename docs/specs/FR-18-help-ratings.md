---
name: fr-18-help-ratings
description: "Help links and ratings"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-11]
---

# FR-18: Help links and ratings

**Story:** As an employee, I want quick answers and a way to say how it went, so that simple problems need no request and service improves.

## Acceptance criteria

- **FR-18.1** The system shall let department managers attach links to help articles to a request type, with a title in each language.
- **FR-18.2** WHEN a person opens a request form, the system shall show those links above it.
- **FR-18.3** WHEN a request is resolved, the system shall ask the requester for a rating from 1 to 5 and an optional comment.
- **FR-18.4** Ratings shall be available to dashboards and visible to the department's managers.

## Edge cases

- Only web links starting with https are accepted.
- A request is rated once, and the rating can be changed for 7 days.
