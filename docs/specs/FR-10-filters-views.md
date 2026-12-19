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
- **FR-10.6 (Nested 2-level grouping in List view)** The system shall support two-level nested grouping (`group_by` + `sub_group_by`, maximum 2 levels) in List views across projects, lists, cycles, modules, and saved views, reusing the same two-level grouping model as Kanban boards, with independent collapsible outer and inner group sections and per-subgroup pagination.
- **FR-10.7 (Due date grouping with granularity)** The system shall allow grouping and sub-grouping work items by **Due date** (`target_date`) at **Day**, **Week** (respecting the organization's `week_starts` setting), **Month**, or **Year** granularity in both List and Board views (and persisted in saved views). Items without a due date shall appear in a single **"No due date"** group placed last.

## Edge cases

- A saved view that uses a deleted field opens with a notice and ignores that condition.
- Selecting the same property for both `group_by` and `sub_group_by` (including two different granularities of `target_date`) is disallowed in the picker; switching `group_by` to match `sub_group_by` clears `sub_group_by`.
- Switching `group_by` to `None` clears `sub_group_by` automatically.
