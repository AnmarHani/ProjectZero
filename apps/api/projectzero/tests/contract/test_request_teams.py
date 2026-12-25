# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from types import SimpleNamespace
from uuid import uuid4

import pytest

from projectzero.items import team_work
from projectzero.org import changes
from projectzero.org.models import Team
from projectzero.tests.desk import caller, desk, person, refusal, send, set_people, staff  # noqa: F401
from projectzero.tests.give import give, take
from plane.db.models import IssueActivity, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("team_work")]


@pytest.fixture
def crew(desk, staff):  # noqa: F811
    with changes.automatic():
        team = Team.objects.create(name_en="Equipment")
        team.members.create(user=desk.omar)
        team.members.create(user=staff["Huda"])
    place = {"type": desk.laptop.id}
    grant = give([{"kind": "team", "id": team.id}], "resolver", place)
    give(staff["Adam"], "reader", place)
    request = send(desk.sara, desk.laptop)
    return SimpleNamespace(
        team=team,
        request=request,
        grant=grant,
        path=f"requests/{request.pk}/",
        manager=caller(desk.mona),
        first=caller(desk.omar),
        second=caller(staff["Huda"]),
        reader=caller(staff["Adam"]),
        other=caller(staff["Lina"]),
        requester=caller(desk.sara),
    )


def press(who, crew, command, data=None):
    response = who("POST", crew.path + command + "/", data)
    assert response.status_code == 200, response.content
    return response.json()["pz"]


def assign(crew):
    return press(crew.manager, crew, "give-to-team", {"team": str(crew.team.id)})


def mine(who):
    response = who("GET", "me/team-work/")
    assert response.status_code == 200, response.content
    return response.json()["teams"]


@pytest.mark.feature("team_work")
def test_membership_is_not_permission_and_a_reader_cannot_set_a_team(crew, desk):  # noqa: F811
    options = f"items/team-options/?type={desk.laptop.id}"
    assert crew.manager("GET", options).json() == [{"id": str(crew.team.id), "label": "Equipment", "department": None}]
    assert crew.reader("GET", options).status_code == 403
    for action in ("give-to-team", "join", "leave"):
        assert crew.other("POST", crew.path + action + "/").status_code == 404
    command = crew.path + "give-to-team/"
    assert crew.reader("POST", command, {"team": str(crew.team.id)}).status_code == 403
    assert refusal(crew.manager("POST", command, {"team": str(uuid4())})) == (422, "invalid_team")
    answer = assign(crew)
    assert answer["team"] == {"id": str(crew.team.id), "label": "Equipment"}
    assert crew.manager("POST", crew.path + "take/").status_code == 403
    assert crew.manager("GET", "me/to-resolve/").json()["results"] == []
    assert crew.first("GET", "me/to-resolve/").json()["results"][0]["team"] == answer["team"]
    url = f"departments/{desk.it.id}/requests/?team="
    [row] = crew.manager("GET", url + str(crew.team.id)).json()["results"]
    assert row["team"] == answer["team"] and row["can"] == ["assign", "status"]
    assert crew.first("GET", url + str(crew.team.id)).json()["results"][0]["can"] == ["take"]
    assert crew.first("GET", url + str(uuid4())).json()["counts"]["all"] == 0
    take(crew.grant)
    assert mine(crew.first) == [] and mine(crew.second) == []
    assert crew.second("GET", crew.path).status_code == 404
    assert crew.first("GET", crew.path).json()["pz"]["team"] == answer["team"]


@pytest.mark.feature("team_work")
@pytest.mark.feature("team_work")
@pytest.mark.feature("team_work")
def test_arrives_once_take_and_leave_keep_the_team(crew, desk):  # noqa: F811
    assign(crew)
    assign(crew)
    assert Notification.objects.filter(data__pz__kind=team_work.ARRIVED).count() == 2
    [group] = mine(crew.first)
    [item] = group["items"]
    assert item["kind"] == "request" and item["can"] == ["take"] and item["ref"] == "IT-1"
    first = press(crew.first, crew, "take")["assignee"]
    assert first == {"id": str(desk.omar.id), "display_name": "Omar"}
    lost = crew.second("POST", crew.path + "take/")
    assert refusal(lost) == (409, "already_taken")
    assert lost.json()["details"]["by"] == first
    assert mine(crew.second)[0]["items"][0]["can"] == ["join"]
    assert crew.manager("POST", crew.path + "join/").status_code == 403
    press(crew.second, crew, "join")
    assert mine(crew.first)[0]["items"][0]["can"] == ["leave"]
    left = press(crew.first, crew, "leave")
    assert left["status"]["standard"] == "in_progress" and left["assignee"]["display_name"] == "Huda"
    last = press(crew.second, crew, "leave")
    assert last["status"]["standard"] == "open" and last["assignees"] == [] and last["team"]["label"] == "Equipment"
    assert IssueActivity.objects.filter(issue_id=crew.request.pk, field="assignees").count() == 4
    assert press(crew.manager, crew, "give-to-team", {"team": None})["team"] is None


@pytest.mark.feature("team_work")
def test_two_resolvers_can_resolve_reopen_and_reassign(crew, desk):  # noqa: F811
    assign(crew)
    press(crew.first, crew, "take")
    shared = press(crew.second, crew, "join")
    assert [p["display_name"] for p in shared["assignees"]] == ["Omar", "Huda"]
    assert shared["assignee"] == shared["assignees"][0]
    assert crew.second("GET", crew.path).json()["pz"]["assignees"] == shared["assignees"]
    assert press(crew.second, crew, "resolve")["assignees"] == shared["assignees"]
    assert not mine(crew.first)
    reopened = press(crew.requester, crew, "reopen")
    assert reopened["status"]["standard"] == "in_progress" and reopened["assignees"] == shared["assignees"]
    assigned = press(crew.manager, crew, "assign", {"resolver": str(desk.omar.id)})
    assert assigned["assignees"] == [shared["assignee"]] and assigned["team"] == shared["team"]


def test_losing_one_resolver_keeps_the_other(crew, desk):  # noqa: F811
    press(crew.first, crew, "take")
    press(crew.second, crew, "join")
    with changes.change(desk.mona, "test") as change:
        set_people(change, desk.laptop, resolvers=[person(desk.omar)])
    data = crew.first("GET", crew.path).json()["pz"]
    assert data["status"]["standard"] == "in_progress" and data["assignees"] == [data["assignee"]]
    assert data["assignee"]["id"] == str(desk.omar.id)
