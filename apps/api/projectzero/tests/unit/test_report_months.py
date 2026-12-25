# SPDX-License-Identifier: AGPL-3.0-only

from datetime import date

import pytest

from projectzero.proj.report_content import _months


@pytest.mark.unit
@pytest.mark.parametrize(
    "first, last, pieces",
    [
        (date(2026, 11, 9), date(2027, 1, 13), [(date(2026, 11, 1), date(2027, 1, 31))]),
        (date(2026, 2, 3), date(2026, 2, 4), [(date(2026, 2, 1), date(2026, 2, 28))]),
        (date(2026, 1, 31), date(2026, 6, 1), [(date(2026, 1, 1), date(2026, 6, 30))]),
        (
            date(2026, 10, 5),
            date(2027, 4, 1),
            [(date(2026, 10, 1), date(2027, 3, 31)), (date(2027, 4, 1), date(2027, 9, 30))],
        ),
    ],
)
def test_a_timeline_ends_with_the_period_and_its_pieces_are_equally_long(first, last, pieces):
    assert list(_months(first, last, 6)) == pieces
