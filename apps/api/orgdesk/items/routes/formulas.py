# SPDX-License-Identifier: AGPL-3.0-only

from orgdesk.core.routing import od_path
from orgdesk.items.views.formulas import CheckFormulaView, FormulaFunctionsView

od_urlpatterns = [
    od_path("formulas/check/", CheckFormulaView.as_view(), "formula-check"),
    od_path("formulas/functions/", FormulaFunctionsView.as_view(), "formula-functions"),
]
