# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


from types import SimpleNamespace

import pytest

from projectzero.items import status_sets as sets
from projectzero.items.status_models import GROUPS

pytestmark = [pytest.mark.unit, pytest.mark.feature("statuses")]


@pytest.mark.parametrize("group", GROUPS)
def test_only_done_and_cancelled_are_finished(group):
    assert sets.is_finished(SimpleNamespace(group=group)) is (group in ("completed", "cancelled"))


@pytest.mark.feature("statuses")
def test_name_then_default_then_first_then_a_required_choice():
    def status(name, group="started", default=False):
        return SimpleNamespace(name_en=name, name_ar="", group=group, is_default=default)

    first, preferred = status("Testing"), status("Checking", default=True)
    targets = [first, preferred]
    assert sets._match(status("testing"), targets) is first
    assert sets._match(status("Design"), targets) is preferred
    assert sets._match(status("Design"), [first]) is first
    assert sets._match(status("Stopped", "blocked"), targets) is None
