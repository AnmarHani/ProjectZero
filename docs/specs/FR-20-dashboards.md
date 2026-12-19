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

- **FR-20.1** The system shall let people create dashboards and arrange widgets by dragging and resizing. Widgets shall snap to a grid of twelve columns, and an outline shall show where a widget will land.
- **FR-20.2** Widget kinds shall be number, bar chart, line chart, pie chart, table, task list, calendar, timeline, workload, goal and text. A goal is a number with a target and a bar that shows how far it is. Timeline and workload arrive with FR-22 and FR-26.
- **FR-20.3** Widgets shall calculate count, sum, average, median, minimum and maximum over number, money, rating, progress, duration and formula fields.
- **FR-20.4** A widget shall be able to combine two calculations, such as spent divided by budget.
- **FR-20.5** Widgets shall group by any built-in or custom field, and by day, week, month, quarter or year.
- **FR-20.6** A dashboard shall have its own filters, and each widget may add more.
- **FR-20.7** Sources shall include projects, requests, time targets, approval times, ratings, logged time and budgets.
- **FR-20.8** WHEN a person clicks a number or bar, the system shall list the items behind it.
- **FR-20.9** Dashboards shall be private or shared with an audience to view or edit.
- **FR-20.10** Totals shall include only items the viewer may open. WHERE a widget covers a place in which the viewer cannot open everything, it shall say "Shows only items you can open", whether or not anything was left out.
- **FR-20.11** The system shall show when the data was last updated.
- **FR-20.12** The system shall export a dashboard as PDF and a widget's data as CSV.
- **FR-20.13** One page "Dashboards" in the sidebar shall replace "Analytics", with the tabs "Mine", "Shared with me" and "Ready-made".
- **FR-20.14** "Ready-made" shall offer dashboards that come with the product, among them what Analytics showed before (Overview, Work items). A person shall be able to open one as it is, or copy it and change the copy.
- **FR-20.15** A project or list shall be able to show dashboards as a tab of its own, to everybody who may read it.
- **FR-20.16** Everything that can be done by dragging shall also be possible from the keyboard and from a menu.
- **FR-20.17** WHILE the window is narrower than 768 px, the widgets shall stand in one column in reading order, and arranging shall not be offered.
- **FR-20.18** The PDF of a dashboard (FR-20.12) shall show its widgets in their order and with their widths, with the person's own numbers (FR-20.10), the dashboard's filters, the time the data was read, and "Shows only items you can open" where the screen says it. Charts shall be drawn as shapes, not pictures, so they stay sharp when printed. _(Added in SRS 2.2.)_
- **FR-20.19** The person shall choose A4 or Letter, portrait or landscape; A4 landscape is first. The PDF shall be in the person's language and direction, with the organization's name, colour and logo from Branding, and a page number on each page. _(Added in SRS 2.2.)_
- **FR-20.20** **AI Dashboard & Widget Builder:** WHILE the `dashboards` AI type is assigned (`FR-31.16`), a person shall be able to describe a dashboard or single widget in English or Arabic and review a live, editable preview of server-validated widget specs before saving. The AI shall receive **only** the person's prompt and schema metadata for places and custom fields the caller is allowed to see (`FR-04.13`) — never private work-item titles, request text, or hidden field names — and every previewed and saved widget shall obey `FR-20.10`. _(Added in SRS 2.5.)_

## Edge cases

- "Widget" is the word on screen since SRS 2.0; earlier text and the code say "card" for the same thing.
- A widget whose field was deleted explains the problem instead of showing zero.
- Items with no value are left out of averages and counted separately.
- A widget that takes too long stops and suggests narrowing its filters.
- A dashboard that a project shows lets nobody see more than their own roles open: each person's totals are their own (FR-20.10).
- In the PDF, a widget that failed or took too long carries its message instead of an empty frame, and a table widget shows its first 50 rows and says how many were left out.
- A widget is never cut between two pages; a widget taller than a page starts on a new page and is shortened with a note.
