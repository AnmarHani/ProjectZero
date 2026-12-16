---
name: fr-20-dashboards
description: "Dashboards"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-10, FR-19]
---

# FR-20: Dashboards

**Story:** As a manager, I want dashboards built from our own fields, so that I can see how work is going without exporting data.

## Acceptance criteria

- **FR-20.1** The system shall let people create dashboards and arrange cards by dragging and resizing.
- **FR-20.2** Card types shall be number, bar, line, pie, table, progress and text.
- **FR-20.3** Cards shall calculate count, sum, average, median, minimum and maximum over number, money, rating, progress, duration and formula fields.
- **FR-20.4** A card shall be able to combine two calculations, such as spent divided by budget.
- **FR-20.5** Cards shall group by any built-in or custom field, and by day, week, month, quarter or year.
- **FR-20.6** A dashboard shall have its own filters, and each card may add more.
- **FR-20.7** Sources shall include projects, requests, time targets, approval times, ratings, logged time and budgets.
- **FR-20.8** WHEN a person clicks a number or bar, the system shall list the items behind it.
- **FR-20.9** Dashboards shall be private or shared with an audience to view or edit.
- **FR-20.10** Totals shall include only items the viewer may open. WHERE a card covers a place in which the viewer cannot open everything, it shall say "Shows only items you can open", whether or not anything was left out.
- **FR-20.11** The system shall show when the data was last updated.
- **FR-20.12** The system shall export a dashboard as PDF and a card's data as CSV.

## Edge cases

- A card whose field was deleted explains the problem instead of showing zero.
- Items with no value are left out of averages and counted separately.
- A card that takes too long stops and suggests narrowing its filters.
