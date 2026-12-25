# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import pytest

from projectzero.items.team_work import _can

pytestmark = [pytest.mark.unit, pytest.mark.feature("team_work")]


@pytest.mark.parametrize(
    ("assigned", "member", "actions"),
    [
        ([], True, ["take"]),
        ([2], True, ["join"]),
        ([1, 2], True, ["leave"]),
        ([], False, []),
        ([2], False, []),
        ([1], False, ["leave"]),
    ],
)
def test_can_take_join_or_leave(assigned, member, actions):
    assert _can(1, [{"id": id} for id in assigned], member) == actions
