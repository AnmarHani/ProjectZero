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
  - _As built (TK-208, server)._ Plane's lists of work items sort and group by a field named `customproperty_<field ID>`, as filters and exports name it: the lists of a project, a cycle, a module, the workspace, a person and archived items. Every type sorts but File and Relation, whose order of names would tell something of items the reader may not open. An option sorts by its place in the list of the field, a field with several options by the first of them, a person by name, text without regard to case, and a box that was never ticked as unticked. Items without a value come last both ways. Dropdown, Labels, Person, Checkbox, Date and Rating group. An item with two labels is in both groups, as with Plane's labels, and an item without a value is in the group None. A Checkbox has the groups True and False, and every option of a dropdown is a group even when no item holds it. A formula sorts and groups as its result. A field the reader may not see is treated like a key that does not exist: the list is sorted by Plane's default, and grouping by it is refused with the same answer (FR-08.3). _Changed by TK-210:_ such a field, or one that does not group, now gives the list without that grouping, and without its sub groups when it is the group, so that a saved view grouped by it still opens. Any other unknown key is still refused.
  - _Left for later (TK-208)._ The web side of these choices is TK-210. Plane's public boards (`plane/space`) have their own copy of the grouping code and stay as Plane has them.
  - _As built (TK-210, web)._ Display's order by, group by and sub-group by list the custom fields the person may see under Custom fields: every type sorts but File and Relation, and Dropdown, Labels, Person, Checkbox, Date and Rating group. The headings show options in their order with their colours, archived options only while an item holds one, people by name with their pictures, both states of a box, and the dates and ratings that the items hold, with None last. The list, the board and the board's rows all group this way. Loading more of one group asks the server for `field_group=customproperty_<field ID>:<group>` (or `field_sub_group`), which a field the reader may not see, or a group that no value can be, cannot widen. A saved view grouped by a field the reader may not see opens without that grouping: a list without groups, a board as one column.
  - _Left for later (TK-210)._ Items cannot be dragged between the groups of a field, as Plane allows it only for some of its own properties. An item whose field value changes in a table cell, and a new item, stay in their group, or go to None (False for a box), until the list is read again, because an item does not carry its field values. The screen has no Formula type yet, so a formula field is not offered, and a saved view grouped by one through the API shows no items. Plane's public boards are unchanged.
- **FR-08.6** WHEN a dropdown option is renamed, existing values shall follow.

## Edge cases

- Deleting a field that holds values asks for confirmation, hides it for 30 days, then removes it.
- Changing a field's type is refused when existing values would be lost.
- A field the viewer may not see is also left out of filters, exports and totals.
