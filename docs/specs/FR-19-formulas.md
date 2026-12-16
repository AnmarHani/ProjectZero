---
name: fr-19-formulas
description: "Formulas"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-08]
---

# FR-19: Formulas

**Story:** As a manager, I want fields that calculate themselves, so that I stop keeping numbers in spreadsheets.

## Acceptance criteria

- **FR-19.1** The system shall offer formula fields using number, money, date, checkbox, dropdown, rating, progress and text fields, and other formulas.
- **FR-19.2** Functions shall cover arithmetic, rounding, IF, AND, OR, NOT, comparisons, dates including TODAY and working days between dates, and joining text.
- **FR-19.3** The system shall let a formula total a field across sub-items.
- **FR-19.4** Formula results shall be usable in filters, sorting, grouping, exports and dashboards, including formulas that use TODAY.
- **FR-19.5** WHEN an input changes, the result shall update within 5 seconds. Formulas using TODAY shall also update at the start of each day in the organization's time zone.
- **FR-19.6** The editor shall check the formula while typing, explain errors in plain words and show the result for a sample item.
- **FR-19.7** Formulas shall be read by the system's own parser with a fixed list of functions.

## Edge cases

- A formula that refers to itself, directly or through others, is refused.
- Dividing by zero or using an empty value gives an empty result, not zero.
- Money in different currencies cannot be added.
- A formula using a restricted field is restricted in the same way.
