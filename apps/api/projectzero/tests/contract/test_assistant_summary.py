# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A work-item summary stays in the panel unless someone selects the proposed comment and confirms."""

import pytest

from projectzero.tests.contract.test_assistant_run import confirm, results
from projectzero.tests.office import _empty_line, ask, of, office  # noqa: F401
from plane.db.models import Issue, IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]


@pytest.mark.parametrize("verb", ["Summarize", "لخّص"])
def test_summary_is_displayed_before_optional_comment(office, ask, fake_ai, verb):  # noqa: F811
    item = Issue.objects.create(name="Review the launch", project=office.web, state=office.web.states["unstarted"])
    events = ask(f"{verb} WEB-{item.sequence_id}", model="summary", project=office.web)
    text = "".join(chunk["text"] for chunk in of("delta", events))
    assert "printer" in text and "<b>" not in text, events
    assert len(fake_ai.requests) == 1 and item.name in str(fake_ai.requests)
    [proposal] = of("step", events)
    assert proposal["kind"] == "item.comment" and proposal["checked"] is False
    assert proposal["fields"]["text"] == text.strip()
    assert not IssueComment.objects.filter(issue=item).exists()
    steps = [{"signed": proposal["signed"], "fields": {"text": "Reviewed the draft."}, "anyway": False}]
    for _ in range(2):
        assert results(confirm(office.sara, steps))[0]["state"] == "done"
    [posted] = IssueComment.objects.filter(issue=item)
    assert "Reviewed the draft." in posted.comment_html and "printer" not in posted.comment_html


def test_no_summary_of_an_invisible_item(office, ask, fake_ai):  # noqa: F811
    item = Issue.objects.create(name="Hidden story", project=office.finance, state=office.finance.states["unstarted"])
    for ref in [f"FIN-{item.sequence_id}", "FIN-90012"]:
        events = ask(f"Summarize {ref}", model="summary")
        assert of("error", events)[0]["code"] == "nothing_found"
        assert not fake_ai.requests and not of("step", events)
