# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# ruff: noqa: F811 (imported pytest fixtures)

"""The way back from flows, for a server that returns to the version before."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from projectzero.auto.flow import flows
from projectzero.auto.models import Rule
from projectzero.tests.flows import flow, node, seen, start
from projectzero.tests.give import ORG, give
from projectzero.tests.office import office  # noqa: F401

# With real transactions, because each migration has one of its own and finds the rows that others saved.
pytestmark = [pytest.mark.unit, pytest.mark.django_db(transaction=True), pytest.mark.feature("automations")]


def migrate(to=None):
    executor = MigrationExecutor(connection)
    executor.migrate(to or executor.loader.graph.leaf_nodes())


def test_only_older_rules_stay_on_the_way_back(office, request):
    sara, steps = office.sara, (node("n1", "manual"), node("n2", "stop"))
    give(sara, "manager", {"project": office.web.id})
    give(sara, ["org.settings.manage"], ORG)
    parts = {"trigger": {"kind": "created"}, "actions": [{"kind": "comment", "text": "Hi"}]}
    old, drawn, published = (
        Rule.objects.create(author=sara, project=office.web, name=name, state="on", **parts)
        for name in ("Old", "Drawn", "Published")
    )
    shown = flows.show(drawn, sara)
    flows.save(sara, drawn.id, seen(drawn, graph=shown["graph"]))
    flows.publish(sara, published.id, seen(published))
    start(flow(sara, office.web, *steps))
    start(flow(sara, None, *steps))

    request.addfinalizer(migrate)  # whatever happens, the next test finds the tables it needs
    migrate([("pz_auto", "0002_change_event")])
    with connection.cursor() as cursor:
        cursor.execute("SELECT name FROM pz_auto_rule ORDER BY name")
        assert cursor.fetchall() == [("Drawn",), ("Old",)]
    migrate()
    assert [(rule.name, rule.is_classic, rule.graph) for rule in Rule.objects.order_by("name")] == [
        ("Drawn", True, None),
        ("Old", True, None),
    ]
