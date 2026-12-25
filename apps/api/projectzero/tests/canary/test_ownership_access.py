# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import pytest
from django.db import transaction

from projectzero.tests.canary.sweep import ask, leaks
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]


def test_only_the_owner_can_transfer_but_ownership_grants_no_private_items(canary, calls, clients):
    transfers = [call for call in calls if call.route == "api/pz/org/owner/transfer/"]
    assert transfers
    for who, client in clients.items():
        for call in transfers:
            assert ask(client, call).status in (401, 403), who

    who = "unrelated_employee"
    with transaction.atomic():
        give(canary.people[who], "owner", ORG)
        assert all(ask(clients[who], call).status == 200 for call in transfers)
        rows = {
            (who, call): ask(clients[who], call)
            for call in calls
            if call.method == "GET" and call.route in ("api/pz/requests/<str:ref>/", "api/pz/items/<str:number>/")
        }
        # Like every org admin, an owner reads the request that was shared with them.
        shared = {canary.ids["q"].request_by_resolver, canary.ids["q"].request_by_resolver_number}
        opened = {call.url.split("/")[4] for (_, call), row in rows.items() if row.status != 404}
        assert rows and opened == shared
        assert leaks(canary, {key: row for key, row in rows.items() if row.status == 404}) == {}
        transaction.set_rollback(True)
