# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.items.views.formulas import CheckFormulaView, FormulaFunctionsView

pz_urlpatterns = [
    pz_path("formulas/check/", CheckFormulaView.as_view(), "formula-check"),
    pz_path("formulas/functions/", FormulaFunctionsView.as_view(), "formula-functions"),
]
