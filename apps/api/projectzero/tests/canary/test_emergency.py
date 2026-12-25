# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


import pytest
from projectzero.tests.canary.allow import NAMED_THERE
from projectzero.tests.canary.sweep import ask, leaks

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]


def test_emergency_access_only_discloses_item_markers_on_its_page(canary, clients, calls):
    who = "emergency_access"
    answers = {(who, call): ask(clients[who], call) for call in calls}
    expected = {key: fields for key, fields in NAMED_THERE.items() if key[0] == who}
    assert leaks(canary, answers) == expected
