---
name: fr-08-custom-fields
description: "Custom fields"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-04]
---

# FR-08: Custom fields

**Story:** As a manager, I want to add our own fields, so that the tool holds the information we actually use.

## Acceptance criteria

- **FR-08.1** The system shall support text, long text, number, money, date, date and time, dropdown, labels, person, checkbox, rating, progress, link, file and relation fields. Formulas are in FR-19.
- **FR-08.2** Fields shall be definable for the organization, a department, a project or one work item type.
- **FR-08.3** A field may be required, have a default, have help text, and be limited to chosen roles for viewing or editing.
- **FR-08.4** The system shall check every value against its field type on the server.
- **FR-08.5** Fields shall be usable in lists, boards, filters, sorting, grouping, exports and dashboards.
- **FR-08.6** WHEN a dropdown option is renamed, existing values shall follow.

## Edge cases

- Deleting a field that holds values asks for confirmation, hides it for 30 days, then removes it.
- Changing a field's type is refused when existing values would be lost.
- A field the viewer may not see is also left out of filters, exports and totals.
