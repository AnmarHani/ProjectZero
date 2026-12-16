# ClickUp research

Researched 2026-12-17 to decide what to build. Based on public pages only. No ClickUp software was reverse engineered and no ClickUp account was accessed, because its terms prohibit reverse engineering (§1.5) and scraping (§3.9).

**Confidence.** "Read" means the page itself was read. "Excerpt" means only a search excerpt was available, because ClickUp's Help Center refuses automated reading. Check excerpts in a browser before relying on an exact detail.

## Findings and what we do about them

| Area | What ClickUp does | Confidence | Our decision |
|---|---|---|---|
| Calculation cards | Sum, count, average, median, min, max over fields, with filters | Excerpt [1] | Match (FR-20) |
| Dashboard filters | Dashboard-wide filters plus filters on a single card | Excerpt [1] | Match (FR-20) |
| Formula limits | `TODAY()` formulas cannot be sorted, filtered, grouped or used in calculation cards | Excerpt [2] | Remove the limit (FR-19) |
| Combining calculations | Users ask for calculations on top of calculations | Excerpt, user request [3] | Build it (FR-20) |
| Field scope | Fields apply to a workspace, space, folder, list or task type, and can be required | Excerpt [4] | Match, without folders (FR-08) |
| Card types | Line, bar, table, text, portfolio, sprint and workload cards | Excerpt [5] | Build the common ones (FR-20) |
| Forms | A submitted form creates a task. Conditional logic is limited to the top plans | Read [6] | Conditional questions for everyone (FR-09) |
| Approvals | No multi-step approval chain found on the pages read. Users ask for one. Marketing pages suggest building it from statuses, dependencies and automations | Excerpt [7] | Build it in (FR-12) |
| User groups | Number of teams limited by plan | Read [6] | No limit (FR-03) |
| Custom roles | Top plans only | Read [6] | Included (FR-04) |
| Sign-in | Google on Business and above; SAML and Okta on Enterprise and above | Read [6] | All included (FR-05) |
| Gantt | Four dependency types, automatic rescheduling, critical path, baselines, milestones | Read [8] | Match, critical path later (FR-22) |
| PDF | Gantt PDF export on Business and above | Read [6] | Branded plan and progress PDFs (FR-23) |

## Not established

- The full list of custom field types and formula functions.
- Whether dashboards can be emailed on a schedule.
- Whether ClickUp has shipped an approval hierarchy since the request in [7].

## Sources

1. https://help.clickup.com/hc/en-us/articles/21928345433879-Calculation-cards
2. https://help.clickup.com/hc/en-us/articles/6308656424983
3. https://feedback.clickup.com/feature-requests/p/advanced-calculations-aggregate-calculations-on-aggregates-in-calculation-card
4. https://help.clickup.com/hc/en-us/articles/6303536766231-Custom-Fields-overview
5. https://help.clickup.com/hc/en-us/articles/6312164195095-Custom-cards
6. https://clickup.com/pricing
7. https://feedback.clickup.com/feature-requests/p/approval-hierarchy-dependencies
8. https://clickup.com/features/gantt-chart-view

Terms: https://clickup.com/terms (effective 2025-06-27)
