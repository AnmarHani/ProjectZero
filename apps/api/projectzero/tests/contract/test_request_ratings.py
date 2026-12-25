# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from projectzero.core.calendar import org_calendar
from projectzero.ins import cards, csv, drill
from projectzero.items.team_work_models import TeamWork
from projectzero.org import changes, teams
from projectzero.req.models import Request, Target
from projectzero.req.rating_models import Rating
from projectzero.req.service import lifecycle
from projectzero.tests.contract.test_lifecycle_api import pz, ok, press
from projectzero.tests.desk import desk, refusal, send  # noqa: F401
from projectzero.tests.give import give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("ratings")]


@pytest.fixture
def resolved(desk):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    lifecycle.take(desk.omar, request.pk)
    lifecycle.resolve(desk.omar, request.pk)
    return request


def test_only_requester_can_write_and_only_managers_also_see_it(desk, resolved):  # noqa: F811
    assert "rate" in pz(desk.sara, resolved)["actions"]
    for user in [desk.mona, desk.omar]:
        assert "rate" not in pz(user, resolved)["actions"]
        assert refusal(press(user, resolved, "rating", {"score": 4})) == (403, "forbidden")
    result = ok(press(desk.sara, resolved, "rating", {"score": 4, "comment": "Friendly help"}))["pz"]
    rating = result["rating"]
    assert rating["score"] == 4 and rating["comment"] == "Friendly help"
    assert pz(desk.mona, resolved)["rating"] == rating
    assert not pz(desk.omar, resolved)["rating"]
    assert not Rating.objects.visible_to(desk.omar.id).exists()
    edited = ok(press(desk.sara, resolved, "rating", {"score": 2}))["pz"]["rating"]
    assert edited == rating | {"score": 2, "comment": ""}
    assert Rating.objects.visible_to(desk.sara.id).count() == 1
    lifecycle.reopen(desk.sara, resolved.pk)
    reopened = pz(desk.sara, resolved)
    assert reopened["rating"] == edited and "rate" not in reopened["actions"]
    assert refusal(press(desk.sara, resolved, "rating", {"score": 1})) == (409, "not_resolved")


@pytest.mark.parametrize(
    "answer", [{"score": 0}, {"score": 6}, {"score": 3.5}, {"score": True}, {"score": 5, "comment": "x" * 1001}]
)
def test_reject_invalid_ratings(desk, resolved, answer):  # noqa: F811
    assert press(desk.sara, resolved, "rating", answer).status_code == 422
    assert not Rating.objects.visible_to(desk.sara.id).exists()


def test_missing_requests_are_hidden_before_validation(desk, resolved, make_user):  # noqa: F811
    other = make_user("outside@example.org")
    for ref in (resolved, uuid4()):
        assert press(other, ref, "rating", {"score": 9}).status_code == 404


@pytest.mark.parametrize("rated", [True, False])
def test_expired_window_prevents_the_first_rating_or_an_edit(desk, resolved, rated):  # noqa: F811
    past = timezone.now() - timedelta(days=8)
    if rated:
        ok(press(desk.sara, resolved, "rating", {"score": 3}))
        Rating.objects.visible_to(desk.sara.id).update(rated_at=past, editable_until=past + timedelta(days=7))
    else:
        lifecycle.confirm(desk.sara, resolved.pk)
        assert "rate" in pz(desk.sara, resolved)["actions"]
        Request.objects.visible_to(desk.sara.id).filter(pk=resolved.pk).update(closed_at=past)
    assert "rate" not in pz(desk.sara, resolved)["actions"]
    assert refusal(press(desk.sara, resolved, "rating", {"score": 4})) == (409, "rating_closed")


def test_satisfaction_needs_five_answers_and_shows_the_response_denominator(desk):  # noqa: F811
    report = {"source": "request_ratings", "measures": [{"fn": "avg", "key": "rating_score"}]}
    requests = [send(desk.sara, desk.laptop, title=f"Device {n}") for n in range(6)]
    for request in requests:
        lifecycle.take(desk.omar, request.pk)
        lifecycle.resolve(desk.omar, request.pk)
    for score, request in enumerate(requests[:4], 1):
        ok(press(desk.sara, request, "rating", {"score": score, "comment": "Private feedback"}))
    assert cards.compute("number", report, desk.mona.pk)["error"]["code"] == "too_few_ratings"
    assert drill.list_items("number", report, desk.mona.pk)["results"] == []
    ok(press(desk.sara, requests[4], "rating", {"score": 5}))
    for other in [desk.omar, desk.sara]:
        assert cards.compute("number", report, other.pk)["error"]["code"] == "too_few_ratings"
        assert drill.list_items("number", report, other.pk)["results"] == []
    visible = cards.compute("number", report, desk.mona.pk)
    assert visible["total"]["values"] == ["3"]
    assert visible["total"]["count"] == 6
    assert "5 of 6" in visible["report_note"]
    eligible = drill.list_items("number", report, desk.mona.pk)["results"]
    assert len(eligible) == 6 and "Private feedback" not in str(eligible)
    assert "Private feedback" not in csv.render(visible, "en").decode("utf-8-sig")
    fraction = report | {"measures": [{"fn": "sum", "key": "rated_requests"}, {"fn": "count"}], "combine": "divide"}
    assert cards.compute("progress", fraction, desk.mona.id)["total"]["combined"] == "0.833333"
    stars = report | {"measures": [{"fn": "count"}], "group_by": {"key": "rating"}}
    assert cards.compute("bar", stars, desk.mona.pk)["error"]["code"] == "too_few_ratings"
    for req in requests[:4]:
        ok(press(desk.sara, req, "rating", {"score": 5}))
    chart = cards.compute("bar", stars, desk.mona.pk)
    assert [row["values"] for row in chart["groups"]] == [[5]]
    assert chart["total"]["count"] == 6 and "5 of 6" in chart["report_note"]
    assert drill.list_items("bar", stars, desk.mona.pk, group={"key": "5"})["results"] == []
    lifecycle.reopen(desk.sara, requests[2].pk)
    assert cards.compute("number", report, desk.mona.pk)["error"]["code"] == "too_few_ratings"


def test_rating_drill_hides_teams_outside_the_readers_directory(desk, workspace, make_user):  # noqa: F811
    reader = make_user("type-manager@example.org")
    give(reader, "manager", {"type": desk.laptop.pk})
    with changes.change(workspace.owner) as ch:
        team = teams.create(ch, name_en="Private support", department=desk.it)
    for n in range(5):
        item = send(desk.sara, desk.laptop, title=f"Equipment {n}")
        lifecycle.take(desk.omar, item.pk)
        lifecycle.resolve(desk.omar, item.pk)
        ok(press(desk.sara, item, "rating", {"score": 4, "comment": "Private feedback"}))
    TeamWork.objects.create(issue_id=item.pk, team=team)
    report = {"source": "request_ratings", "measures": [{"fn": "avg", "key": "rating_score"}]}

    def details(viewer):
        rows = drill.list_items("number", report, viewer.pk)["results"]
        assert len(rows) == 5 and "Private feedback" not in str(rows)
        return next(row["pz"]["team"] for row in rows if row["id"] == item.pk)

    assert details(desk.mona)["id"] == team.pk
    assert details(reader) is None
    with changes.change(workspace.owner) as ch:
        teams.add_member(ch, team, reader)
    assert details(reader)["id"] == team.pk
    with changes.change(workspace.owner) as ch:
        teams.remove_member(ch, team, reader)
    assert details(reader) is None


def test_paused_clock_cannot_be_late_and_hidden_requests_never_enter_a_service_card(desk, make_user):  # noqa: F811
    now = timezone.now()
    fresh = send(desk.sara, desk.laptop)
    for kind in ("response", "resolution"):
        Target.objects.system("test").create(
            request=fresh,
            kind=kind,
            minutes=90,
            started_at=now - timedelta(hours=1),
            paused_at=now if kind == "resolution" else None,
            warn_at=now - timedelta(minutes=1),
            due_at=now + timedelta(minutes=10) if kind == "response" else now - timedelta(minutes=1),
            calendar_id=org_calendar().pk,
        )
    spec = {"source": "service_targets", "group_by": {"key": "target_state"}, "measures": [{"fn": "count"}]}
    found = cards.compute("bar", spec, desk.mona.id)
    assert {g["key"] for g in found["groups"]} == {"at_risk", "paused"}
    assert found["total"]["count"] == 2
    late_or_due = spec | {"filters": {"target_state__in": "late,at_risk"}}
    assert cards.compute("bar", late_or_due, desk.mona.id)["total"]["count"] == 1
    assert (
        drill.list_items("bar", spec, desk.mona.id, group={"key": "paused"})["results"][0]["target"]["due_at"] is None
    )
    assert not cards.compute("bar", spec, make_user("external@example.org").id)["total"]["count"]
    Target.objects.of(fresh).filter(kind="response").update(
        completed_at=now,
        elapsed=timedelta(minutes=120),
        met=False,
    )
    hours = {"source": "service_targets", "measures": [{"fn": "avg", "key": "hours_over_target"}]}
    assert cards.compute("number", hours, desk.mona.pk)["total"]["values"] == ["0.5"]
