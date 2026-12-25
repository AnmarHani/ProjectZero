# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import pytest

from projectzero.ai.assistant import refs

pytestmark = [pytest.mark.unit, pytest.mark.feature("assistant")]


@pytest.mark.parametrize(
    "sentence, expected",
    [
        ("set the first two in progress", [1, 2]),
        ("finish the last two", [4, 5]),
        ("complete the last one", [5]),
        ("أكمل آخر اثنتين", [4, 5]),
        ("ضع أول اثنين في التنفيذ", [1, 2]),
        ("complete the second", [2]),
        ("أكمل الثانية", [2]),
        ("complete 2 and 4", [2, 4]),
        ("انقل ٢ و٤", [2, 4]),
        ("move 6 and 7", []),
        ("move WEB-2", None),
    ],
)
def test_positions(sentence, expected):
    assert refs.positions(sentence, list(range(1, 6))) == expected
