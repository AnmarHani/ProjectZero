# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from projectzero.auto.views import OptionsView, RulesView, RuleView, RunsView
from projectzero.core.routing import pz_path

pz_urlpatterns = [
    pz_path("automation/options/", OptionsView.as_view(), "automation-options"),
    pz_path("automation/rules/", RulesView.as_view(), "automation-rules"),
    pz_path("automation/rules/<uuid:rule_id>/", RuleView.as_view(), "automation-rule"),
    pz_path("automation/rules/<uuid:rule_id>/runs/", RunsView.as_view(), "automation-rule-runs"),
]
