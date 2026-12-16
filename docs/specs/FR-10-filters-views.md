---
name: fr-10-filters-views
description: "Filters and saved views"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-08]
---

# FR-10: Filters and saved views

**Story:** As a person working with many items, I want precise filters I can save, so that I see only what matters.

## Acceptance criteria

- **FR-10.1** The system shall filter on built-in and custom fields, with conditions combined by AND and OR in nested groups.
- **FR-10.2** The system shall offer conditions that suit the field type, including relative dates such as "in the next 7 days" and people such as "me" and "my department".
- **FR-10.3** The system shall let people save a view with its filters, grouping, sorting and columns, privately or shared with an audience.
- **FR-10.4** Views shall work as a list, board, calendar, table or timeline.
- **FR-10.5** Sharing a view shall not give access to items in it.

## Edge cases

- A saved view that uses a deleted field opens with a notice and ignores that condition.
