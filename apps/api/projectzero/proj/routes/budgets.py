# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.core.routing import pz_path
from projectzero.proj.budget_views import AddCostView, BudgetView, EditCostView, ExpenseInput, RateInput

ROOT = "projects/<uuid:project_id>/budget/"
pz_urlpatterns = [
    pz_path(ROOT, BudgetView.as_view(), "project-budget"),
    pz_path(ROOT + "expenses/", AddCostView.as_view(form=ExpenseInput), "project-expenses"),
    pz_path(ROOT + "expenses/<uuid:expense_id>/", EditCostView.as_view(), "project-expense"),
    pz_path(ROOT + "rates/", AddCostView.as_view(form=RateInput), "project-rates"),
    pz_path(ROOT + "rates/<uuid:rate_id>/", EditCostView.as_view(), "project-rate"),
]
