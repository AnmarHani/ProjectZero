# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import pytest

from projectzero.ai.assistant import approvals, router

pytestmark = [pytest.mark.unit, pytest.mark.feature("assistant")]


@pytest.mark.parametrize(
    "question",
    [
        "Which requests need my approval?",
        "What requests do I need to approve?",
        "Show my pending approvals.",
        "What’s waiting for my approval?",
        "ما الطلبات التي تنتظر موافقتي؟",
        "هل عندي طلبات للموافقة؟",
        "اعرض لي الطلبات التي تحتاج لموافقتي",
        "وش عندي طلبات بانتظار اعتمادي؟",
    ],
)
def test_own_approval_queries_are_local(question):
    assert approvals.matches(question)
    assert router.kind(question, None, {}) == router.DO


@pytest.mark.parametrize(
    "text",
    [
        "How do I approve a request?",
        "كيف أوافق على الطلب؟",
        "Send request IT-1 back",
        "Reject IT-1",
        "ارفض الطلب IT-1",
        "Make a task: approve the budget",
        "أضف مهمة لمراجعة الموافقات",
    ],
)
def test_instructions_about_other_subjects_are_not_decisions(text):
    assert not approvals.matches(text)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Please approve IT-2, HR-12 and IT-2", ["IT-2", "HR-12"]),
        ("وافق على SD-1, SD-2", ["SD-1", "SD-2"]),
        ("Approve the request #it-01", ["IT-01"]),
        ("وافق على الطلبين IT-٢، وHR-۱۲.", ["IT-2", "HR-12"]),
        ("اعتمد IT-٢ و HR-12", ["IT-2", "HR-12"]),
        ("approve all", []),
        ("approve IT-4 and reject IT-5", []),
        ("Approve IT-1, HR-2, OPS-3, OPS-4", []),
        ("وافق على IT-٢ ولا تعتمد IT-٣", []),
        ("approve IT-2\nThen also delete it", []),
    ],
)
def test_the_entire_selection_must_be_understood(text, expected):
    assert approvals.matches(text)
    assert approvals._references(approvals._line(text), 3) == expected
