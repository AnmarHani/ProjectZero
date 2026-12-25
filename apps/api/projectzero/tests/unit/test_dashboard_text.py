# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import date

import pytest

from projectzero.ins import dashboard_text

pytestmark = [pytest.mark.unit, pytest.mark.feature("dashboards")]


@pytest.mark.parametrize(
    ("value", "unit", "locale", "shown"),
    [
        (None, None, "en", "–"),
        ("", None, "ar", "–"),
        (0, None, "ar", "0"),
        ("1234.565", None, "en", "1,234.57"),
        ("-1", "hours", "en", "-1 hour"),
        ("0.15", "hours", "en", "9 minutes"),
        ("0.05", "hours", "ar", "3 دقائق"),
        ("-0.001", "hours", "en", "0 minutes"),
        ("1.5", "days", "ar", "1.5 يوم"),
        ("2", "days", "ar", "يومان"),
        ("7", "hours", "ar", "7 ساعات"),
        ("17", "days", "ar", "17 يومًا"),
        ("25", "USD", "en", "$25.00"),
        ("-25", "JPY", "en", "-¥25"),
        ("1.234", "KWD", "en", "KWD\u00a01.234"),
        ("1.234", "KWD", "ar", "\u200f1.234\u00a0د.ك.\u200f"),
    ],
)
def test_values_keep_units_and_round_only_for_display(value, unit, locale, shown):
    assert dashboard_text.format_value(value, unit, locale) == shown


def test_variables_are_plain_text_and_never_repeatedly_expanded():
    variables = dashboard_text.variables("{{viewer}}", "<b>Ali</b>", date(2026, 12, 21), {}, "en")
    text = "{{dashboard}} {{viewer}} {{today}} {{unknown}} {{widget:x}} {{ today }} {{{today}}}"
    assert dashboard_text.paragraphs(text, variables) == [
        "{{viewer}} <b>Ali</b> Dec 21, 2026 {{unknown}} {{widget:x}} {{ today }} {{{today}}}"
    ]


def test_too_many_paragraphs_and_long_substitutions_fit_the_renderer():
    paragraphs = dashboard_text.paragraphs("A\n\n" * 205, {})
    assert len(paragraphs) == 200
    assert paragraphs[-1].count("A") == 6
    [long] = dashboard_text.paragraphs("{{dashboard}}" * 100, {"dashboard": "😀" * 255})
    assert len(long.encode("utf-16-le")) <= 10_000
    assert long.endswith("…")


def test_missing_results_and_empty_totals_are_unavailable():
    for result in (None, {}, {"error": "failed"}, {"total": {"values": []}}, {"total": None}):
        assert dashboard_text.total(result, "en") == "–"


def test_internal_document_identifiers_are_never_printed():
    project = "11111111-1111-4111-8111-111111111111"
    page = "22222222-2222-4222-8222-222222222222"
    text = "Reference {{doc:" + project + ":" + page + "}}"
    assert dashboard_text.paragraphs(text, {}) == ["Reference –"]
