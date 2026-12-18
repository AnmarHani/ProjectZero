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
  - _As built (TK-088)._ The file of a File field that is limited to some roles is left out for everyone who may not see the field, in every place where Plane shows the attachments of an item: the attachment list and `?expand=issue_attachments` (patch P12), every address that names one file under `/api/assets/v2/` (the download, the redirect to it, the project and workspace file addresses, their change and delete, the check and the duplicate), which answer as for a file that does not exist, the history of the item and of a person with its file of the day, the inbox, our export's attachment count and the emergency page. A file that another field holds, one the person may see, stays visible, and the limit is read at each request, so a field limited later hides its file from then on. When a value of a limited field lets go of its file and no other value holds it, the file is deleted and its name is taken out of the history and the inbox; the same happens when the field itself is deleted after its 30 days. A file of an open field stays an ordinary attachment.
  - _Left as it is (TK-088)._ Plane's lists still count all attachments of an item (`attachment_count`), without names. Plane's own background export has only that count. A copy of an item carries no attachments, and a template leaves file values out. Emails about a new attachment went out when it was uploaded, while it was still an ordinary attachment.
- **FR-08.4** The system shall check every value against its field type on the server.
- **FR-08.5** Fields shall be usable in lists, boards, filters, sorting, grouping, exports and dashboards.
- **FR-08.6** WHEN a dropdown option is renamed, existing values shall follow.

## Edge cases

- Deleting a field that holds values asks for confirmation, hides it for 30 days, then removes it.
- Changing a field's type is refused when existing values would be lost.
- A field the viewer may not see is also left out of filters, exports and totals.
