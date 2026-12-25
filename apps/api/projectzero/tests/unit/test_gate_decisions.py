# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from projectzero.core import routing
from projectzero.core.permissions import CATALOGUE
from projectzero.core.views import ACCESS_RULES
from projectzero.org.gate.decisions import DECISIONS, decision_for
from projectzero.org.gate.disabled import DISABLED_PREFIXES
from projectzero.org.gate.patterns import all_patterns, class_of, methods_of

pytestmark = [pytest.mark.unit, pytest.mark.feature("security")]

KINDS = {"open", "signed_in", "project", "console", "disabled"}


@pytest.fixture(scope="module")
def patterns():
    return all_patterns()


def test_every_address_and_method_of_plane_has_a_decision(patterns):
    undecided, gone = [], []
    for route, view in patterns.items():
        if route in routing.DECLARED or route.startswith(DISABLED_PREFIXES):
            continue
        decided, answered = set(DECISIONS.get(route, {})), methods_of(view)
        undecided += [f"{method} {route}" for method in answered - decided]
        gone += [f"{method} {route}" for method in decided - answered]
    assert undecided == [], "Plane answers these and nobody decided who may call them"
    assert gone == [], "Plane no longer answers these"
    print(f"{len(patterns)} addresses, all decided")


def test_no_decision_is_left_for_an_address_that_is_gone_or_ours(patterns):
    assert set(DECISIONS) - set(patterns) == set()
    assert set(DECISIONS) & set(routing.DECLARED) == set()


def test_decisions_are_well_formed():
    for route, by_method in DECISIONS.items():
        for method, decision in by_method.items():
            assert decision.kind in KINDS
            assert decision.permission is None or decision.permission in CATALOGUE
            names_project = "<uuid:project_id>" in route or route.endswith("/projects/<uuid:pk>/")
            if names_project or "project_identifier" in route:
                assert decision.kind in {"project", "disabled"}, f"{method} {route} names a project"


def test_our_views_say_who_may_call_them(patterns):
    for route in routing.DECLARED:
        rule = getattr(class_of(patterns[route]), "access_rule", None)
        assert rule in ACCESS_RULES or rule in CATALOGUE, f"{route} has no access rule"
        assert decision_for(route, "GET").kind == "pz"


def test_reading_the_head_of_an_answer_follows_the_rule_for_reading_it():
    assert decision_for("api/users/me/", "HEAD") == decision_for("api/users/me/", "GET")
    assert decision_for("api/users/me/", "OPTIONS") is None
    assert decision_for("no/such/route/", "GET") is None


def test_the_web_can_call_our_addresses():
    """The web adds a `/` to every address it calls, except for those that it reads piece by piece or shows as pictures.
    Docker asks for the health of the server, and programs for how to sign in, as the standards write it."""
    called_as_written = {
        ".well-known/oauth-authorization-server",
        ".well-known/oauth-protected-resource",
        ".well-known/oauth-protected-resource/api/mcp",
        "api/pz/ai/assistant/ask",
        "api/pz/ai/fill",
        "api/pz/ai/test",
        "api/pz/ai/write",
        "api/pz/branding/files/favicon",
        "api/pz/branding/files/logo_dark",
        "api/pz/branding/files/logo_light",
        "api/pz/dashboards/<uuid:dashboard_id>/cards/<uuid:card_id>/data.csv",
        "api/pz/health/live",
        "api/pz/health/ready",
    }
    assert {route for route in routing.DECLARED if not route.endswith("/")} == called_as_written
