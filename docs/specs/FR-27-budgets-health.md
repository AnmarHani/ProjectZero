---
name: fr-27-budgets-health
description: "Budgets and project health"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-21, FR-25]
---

# FR-27: Budgets and project health

**Story:** As a head of department, I want one page showing which projects need attention, so that I can act early.

## Acceptance criteria

- **FR-27.1** The system shall hold a budget per project and compare it with spending from logged time rates and recorded expenses.
- **FR-27.2** The system shall show every project the viewer can open with its health, progress, dates, budget and manager on one page.
- **FR-27.3** The system shall suggest On track, At risk or Late from dates and budget, and let the project manager change it with a reason.
- **FR-27.4** Budgets, rates and spending shall be visible only to people with permission to see money.
- **FR-27.5** WHEN spending reaches 80% and 100% of the budget, the system shall notify the project manager.

## Edge cases

- A rate change applies from its start date and does not alter past cost.
- Totals across currencies are shown per currency.
