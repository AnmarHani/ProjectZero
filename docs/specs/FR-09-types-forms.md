---
name: fr-09-types-forms
description: "Work item types and forms"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-08]
---

# FR-09: Work item types and forms

**Story:** As a department manager, I want to design a request form, so that we get the right information the first time.

## Acceptance criteria

- **FR-09.1** The system shall let managers create work item types with a name, icon, category (Task, Issue or Request), fields and statuses.
- **FR-09.2** The system shall let department managers build a request form by arranging fields, sections and help text, without code.
- **FR-09.3** A question shall be able to appear only when an earlier answer matches a condition.
- **FR-09.4** The system shall provide a preview and shall publish only when the manager chooses to.
- **FR-09.5** WHEN a published request type changes, requests already submitted shall keep the version they started with.
- **FR-09.6** A request type shall have four lists: who can request, who approves, who resolves and who can also view. The department's Resolver role makes a person eligible to be listed as a resolver; the type's list decides which requests they see.
- **FR-09.7** IF a request type has no resolvers, THEN the system shall refuse to publish it.

## Edge cases

- A required question that is hidden by a condition is not required.
- Retiring a request type hides it from the portal, while running requests finish normally.
- A request type can be copied as a starting point.
