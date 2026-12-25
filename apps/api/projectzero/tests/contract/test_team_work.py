# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.db import connections
from django.test import Client

from projectzero.core.audit_models import AuditEntry
from projectzero.items import plane_lists, query, team_work
from projectzero.items.team_work_models import TeamWork
from projectzero.org import changes
from projectzero.org.models import Team
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import EVERYONE, give, take
from plane.db.models import Issue, IssueActivity, Notification, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("team_work")]


@pytest.fixture
def work(workspace, make_user):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    todo = State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#333")
    item = Issue.objects.create(project=project, state=todo, name="Design")
    people = {
        name: make_user(name.lower() + "@example.org", display_name=name)
        for name in ("Lead", "One", "Two", "Reader", "Other")
    }
    with changes.automatic():
        team = Team.objects.create(name_en="Crew")
        second = Team.objects.create(name_en="Second")
        team.members.create(user=people["One"])
        team.members.create(user=people["Two"])
    place = {"project": project.pk}
    grant = give([{"kind": "team", "id": team.id}], "editor", place)
    give(people["Lead"], "editor", place)
    give(people["Reader"], "reader", place)
    return SimpleNamespace(
        project=project,
        item=item,
        team=team,
        other=second,
        grant=grant,
        place=place,
        path=f"items/{item.pk}/team/",
        options=f"items/team-options/?project={project.pk}",
        **people,
    )


def set_team(work):
    response = caller(work.Lead)("PUT", work.path, {"team": str(work.team.pk)})
    assert response.status_code == 200, response.content
    return response.json()


def own(person):
    answer = caller(person)("GET", "me/team-work/")
    assert answer.status_code == 200, answer.content
    return answer.json()["teams"]


@pytest.mark.feature("team_work")
def test_only_teams_named_by_live_writing_grants(work):
    assert caller(work.Other)("GET", work.options).status_code == 404
    give([EVERYONE], "editor", work.place)
    give([{"kind": "team", "id": work.other.id}], "reader", work.place)
    call = caller(work.One)
    assert call("GET", work.options).json() == [{"id": str(work.team.id), "label": "Crew", "department": None}]
    for team_id in [uuid4(), work.other.pk]:
        assert refusal(call("PUT", work.path, {"team": str(team_id)})) == (422, "invalid_team")
    take(work.grant)
    assert call("GET", work.options).json() == []


def test_rights_and_no_visibility_from_the_field(work):
    unknown = caller(work.Other)
    for method, suffix in [("GET", ""), ("PUT", ""), ("POST", "take/"), ("POST", "join/"), ("POST", "leave/")]:
        assert unknown(method, work.path + suffix).status_code == 404
    reader = caller(work.Reader)
    assert reader("GET", work.path).json()["can"] == []
    assert reader("PUT", work.path, {"team": str(work.team.pk)}).status_code == 403
    assert reader("GET", work.options).status_code == 403
    assert reader("POST", work.path + "take/").status_code == 403
    assert set_team(work)["team"]["label"] == "Crew"
    assert caller(work.Lead)("POST", work.path + "take/").status_code == 403
    assert own(work.Lead) == []
    take(work.grant)
    assert own(work.One) == [] and caller(work.One)("GET", work.path).status_code == 404
    give(work.One, "editor", work.place)
    assert own(work.One) == []
    assert caller(work.One)("GET", work.path).json()["team"]["label"] == "Crew"


@pytest.mark.feature("team_work")
def test_team_receives_one_notice_and_sees_unfinished_only(work):
    set_team(work)
    set_team(work)
    rows = Notification.objects.filter(data__pz__kind=team_work.ARRIVED)
    assert sorted(rows.values_list("receiver_id", flat=True)) == sorted([work.One.pk, work.Two.pk])
    assert TeamWork.objects.get().given_by == work.Lead
    assert IssueActivity.objects.filter(issue=work.item, field="team", actor=work.Lead).count() == 1
    assert AuditEntry.objects.filter(action="item.team_changed", target_id=work.item.pk).count() == 1
    [group] = own(work.One)
    assert group["team"]["label"] == "Crew"
    [item] = group["items"]
    assert (item["kind"], item["id"], item["can"]) == ("task", str(work.item.pk), ["take"])
    assert {"key": "my_teams", "count": 1} in caller(work.One)("GET", "me/").json()["tabs"]
    done = State.objects.create(project=work.project, name="Done", group="completed", color="#090")
    Issue.objects.filter(pk=work.item.id).update(state=done)
    assert own(work.One) == []


@pytest.mark.feature("team_work")
@pytest.mark.feature("team_work")
def test_take_join_leave_and_collision(work, django_capture_on_commit_callbacks, monkeypatch):
    first, second = caller(work.One), caller(work.Two)
    set_team(work)
    scheduled = []
    monkeypatch.setattr(team_work.issue_activity, "delay", lambda **kwargs: scheduled.append(kwargs))
    with django_capture_on_commit_callbacks(execute=True):
        taken = first("POST", work.path + "take/")
        assert taken.status_code == 200, taken.content
        assert taken.json()["can"] == ["set", "leave"]
    assert scheduled and scheduled[-1]["notification"] and scheduled[-1]["actor_id"] == str(work.One.pk)
    collision = second("POST", work.path + "take/")
    assert refusal(collision) == (409, "already_taken")
    assert collision.json()["details"]["by"] == {"id": str(work.One.pk), "display_name": "One"}
    assert own(work.Two)[0]["items"][0]["can"] == ["join"]
    assert {"key": "my_teams", "count": 0} in second("GET", "me/work-tabs/").json()["tabs"]
    joined = second("POST", work.path + "join/")
    assert {row["display_name"] for row in joined.json()["assignees"]} == {"One", "Two"}
    assert first("POST", work.path + "leave/").json()["can"] == ["set", "join"]
    answer = second("POST", work.path + "leave/").json()
    assert answer["assignees"] == [] and answer["team"]["label"] == "Crew"
    assert first("PUT", work.path, {"team": None}).json()["team"] is None
    assert not TeamWork.objects.exists()
    assert caller(work.Lead)("POST", work.path + "take/").status_code == 200


@pytest.mark.feature("team_work")
@pytest.mark.django_db(transaction=True)
def test_two_simultaneous_takers_get_one_assignee_and_a_conflict(work, monkeypatch):
    set_team(work)
    barrier = Barrier(2, timeout=15)
    lock = team_work.task
    monkeypatch.setattr(team_work.issue_activity, "delay", lambda **kwargs: None)

    def together(*args, **kwargs):
        barrier.wait()
        return lock(*args, **kwargs)

    def claim(user):
        try:
            return caller(user)("POST", work.path + "take/")
        finally:
            connections.close_all()

    monkeypatch.setattr(team_work, "task", together)
    with ThreadPoolExecutor(2) as pool:
        winner, loser = sorted(pool.map(claim, [work.One, work.Two]), key=lambda response: response.status_code)
    assert winner.status_code == 200, winner.content
    assert refusal(loser) == (409, "already_taken")
    [person] = winner.json()["assignees"]
    assert loser.json()["details"]["by"] == person
    assert own(work.One)[0]["items"][0]["assignees"] == [person]


@pytest.mark.feature("team_work")
def test_group_filter_and_usage(work):
    set_team(work)
    empty = Issue.objects.create(name="No team", project=work.project)
    items = Issue.issue_objects.filter(project=work.project)
    selected, _ = query.apply(items, {"team__in": [str(work.team.pk)]}, work.One.id)
    assert list(selected) == [work.item]
    selected, _ = query.apply(items, {"team__isnull": True}, work.One.id)
    assert list(selected) == [empty]
    assert plane_lists.group_values("team", items) == [str(work.team.pk), "None"]
    assert plane_lists.grouped(items, "team", None).get(id=work.item.id).team == work.team.pk
    assert list(items.filter(**plane_lists.group_filters({"field_group": "team:None"}, "GET"))) == [empty]
    client = Client()
    client.force_login(work.One)
    response = client.get(f"/api/workspaces/northwind/projects/{work.project.id}/issues/?group_by=team")
    assert response.status_code == 200, response.content
    groups = response.json()["results"]
    assert {key: [item["name"] for item in group["results"]] for key, group in groups.items()} == {
        str(work.team.pk): [work.item.name],
        "None": [empty.name],
    }
    take(work.grant)
    give(work.Lead, "admin", {"organization": True})
    response = caller(work.Lead)("DELETE", f"teams/{work.team.id}/")
    assert refusal(response) == (409, "team_in_use")
    assert response.json()["details"]["uses"][0]["kind"] == "items"
