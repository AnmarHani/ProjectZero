# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json
import uuid
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest
from django.test import Client

from projectzero.items.field_models import Field, FieldRole
from projectzero.org import changes, departments, roles, teams
from projectzero.org.models import ProjectPlace
from projectzero.tests.give import ORG, give, take
from plane.app.serializers import IssueViewSerializer
from plane.celery import app
from plane.db.models import Issue, IssueView, Project, State, WorkspaceMember

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("views")]

W = "/api/workspaces/northwind/"
PZ = "/api/pz/"


@pytest.fixture(autouse=True)
def no_tasks(monkeypatch):
    monkeypatch.setattr(app, "send_task", lambda *args, **kwargs: None)


def sign_in(user):
    client = Client()
    client.force_login(user)
    return client


def send(client, method, url, data=None, status=200):
    response = client.generic(method, url, json.dumps(data or {}), content_type="application/json")
    assert response.status_code == status, (method, url, response.content[:500])
    return response.json() if response.content else None


def entry(kind, obj):
    return {"kind": kind, "id": str(obj.id)}


def shared(*entries):
    return {"sharing": "audience", "audience": list(entries)}


def make_view(client, url, **values):
    return send(client, "POST", url, {"name": "Urgent work"} | values, status=201)


def assert_hidden(client, url, missing, method="GET"):
    data = {"name": "Guessed name"} if method in ("PATCH", "PUT") else None
    assert send(client, method, url, data, 404) == send(client, method, missing, data, 404)


def new_project(workspace, name, identifier):
    project = Project.objects.create(name=name, identifier=identifier, workspace=workspace, network=0)
    State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    return project


@pytest.fixture
def env(workspace, make_user):
    project = new_project(workspace, "Website", "WEB")
    people = {
        key: make_user(f"views-{key}@example.com", display_name=key.title())
        for key in ("owner", "inside", "outside", "member", "guest")
    }
    owner, inside, outside, member, guest = people.values()
    place = {"project": project.id}
    give(owner, "manager", place)
    give(inside, "editor", place)
    give(member, "editor", place)
    give(guest, "reader", place)
    give(outside, [], ORG)
    with changes.change(owner, "test") as change:
        dept = departments.create(change, code="DESIGN", name_en="View reviewers department")
        team = teams.create(change, name_en="View reviewers team")
        for person in (inside, outside, guest):
            departments.join(change, dept, person)
            teams.add_member(change, team, person)
    WorkspaceMember.objects.filter(workspace=workspace, member=guest).update(role=5)
    return SimpleNamespace(
        project=project,
        project_url=f"{W}projects/{project.id}/",
        client={key: sign_in(user) for key, user in people.items()},
        people=people,
        team=team,
        department=dept,
    )


@pytest.fixture(params=["project", "workspace"])
def views(env, request):
    return f"{env.project_url if request.param == 'project' else W}views/"


@pytest.mark.parametrize("kind", ["private", "everyone", "person", "team", "department"])
def test_who_sees_a_view(env, views, kind):
    project_view = views != f"{W}views/"
    entries = []
    labels = []
    if kind == "person":
        entries = [entry(kind, env.people[key]) for key in ("inside", "outside", "guest")]
        labels = [env.people[key].display_name for key in ("inside", "outside", "guest")]
    elif kind in ("team", "department"):
        subject = getattr(env, kind)
        entries = [entry(kind, subject)]
        labels = [subject.name_en]

    sharing = shared(*entries) if entries else {"sharing": kind}
    made = make_view(env.client["owner"], views, pz=sharing)
    assert made["access"] == (1 if kind == "everyone" else 0)
    detail = f"{views}{made['id']}/"
    visible = {
        "owner": True,
        "inside": kind != "private",
        "outside": not project_view and kind != "private",
        "member": kind == "everyone",
        "guest": False,
    }
    for key, can_see in visible.items():
        client = env.client[key]
        list_status = 404 if key == "outside" and project_view else 200
        rows = send(client, "GET", views, status=list_status)
        if list_status == 200:
            assert [row["id"] for row in rows] == ([made["id"]] if can_see else [])
        if can_see:
            view = send(client, "GET", detail)
            owner = key == "owner"
            expected_audience = (
                [item | {"label": label} for item, label in zip(entries, labels, strict=True)] if owner else []
            )
            assert view["pz"] == {
                "sharing": sharing["sharing"],
                "audience": view["pz"]["audience"],
                "is_mine": owner,
                "can_change": owner or (not project_view and kind == "everyone"),
                "can_publish": owner,
                "can_delete": owner,
                "owner_gone": False,
            }
            for row in (view, *rows):
                assert sorted(row["pz"]["audience"], key=lambda item: item["id"]) == sorted(
                    expected_audience, key=lambda item: item["id"]
                )
            if not owner:
                assert all(label not in json.dumps(rows + [view]) for label in labels)
        else:
            assert_hidden(client, detail, f"{views}{uuid.uuid4()}/")


def test_a_project_guest_with_all_features_can_read_a_shared_view(env):
    env.project.guest_view_all_features = True
    env.project.save(update_fields=["guest_view_all_features"])
    views = f"{env.project_url}views/"
    owner, guest = (env.client[key] for key in ("owner", "guest"))
    public = make_view(owner, views, access=1)
    audience = make_view(owner, views, pz=shared(entry("team", env.team)))

    assert {row["id"] for row in send(guest, "GET", views)} == {public["id"], audience["id"]}
    for view in (public, audience):
        detail = f"{views}{view['id']}/"
        assert send(guest, "GET", detail)["pz"]["can_change"] is False
        send(guest, "PATCH", detail, {"name": "Guest edit"}, 403)


def test_a_workspace_guest_can_see_their_own_view(env):
    owner, guest = (env.client[key] for key in ("owner", "guest"))
    views = f"{W}views/"
    make_view(owner, views, access=1)
    own = make_view(guest, views)
    assert [row["id"] for row in send(guest, "GET", views)] == [own["id"]]
    assert send(guest, "GET", f"{views}{own['id']}/")["pz"]["is_mine"] is True


@pytest.mark.feature("access")
def test_project_readers_keep_private_copies_and_need_a_separate_permission_to_publish(env):
    views = f"{env.project_url}views/"
    owner, guest, member = (env.client[key] for key in ("owner", "guest", "member"))
    place = {"project": env.project.id}
    give(env.people["guest"], ["project.reports.create"], place)
    private = make_view(guest, views)
    detail = f"{views}{private['id']}/"
    assert private["pz"]["can_change"] and not private["pz"]["can_publish"]
    send(guest, "PATCH", detail, {"name": "My list"})
    send(guest, "PATCH", detail, {"access": 1}, 403)
    send(member, "POST", views, {"name": "Public", "access": 1}, 403)
    send(guest, "POST", views, {"name": "Shared", "pz": shared(entry("team", env.team))}, 403)
    assert_hidden(owner, detail, f"{views}{uuid.uuid4()}/")
    grant = give(env.people["guest"], ["project.views.manage"], place)
    assert send(guest, "PATCH", detail, {"access": 1})["pz"]["can_publish"]
    assert send(owner, "PATCH", detail, {"name": "Revised"})["owned_by"] == str(env.people["guest"].id)
    take(grant)
    send(guest, "PATCH", detail, {"name": "Unauthorized"}, 403)
    send(guest, "PATCH", detail, {"name": "Bundled", "pz": {"sharing": "private"}}, 403)
    assert send(guest, "PATCH", detail, {"pz": {"sharing": "private"}})["pz"]["can_change"]
    send(guest, "DELETE", detail, status=204)


@pytest.mark.feature("access", "views")
def test_only_creator_sets_controls_and_a_shared_editor_never_changes_the_audience(env):
    views = f"{env.project_url}views/"
    owner, guest = (env.client[key] for key in ("owner", "guest"))
    give(env.people["guest"], ["project.views.manage"], {"project": env.project.id})
    display = {"layout": "list", "pz_controls": ["layout", "grouping"]}
    row = make_view(owner, views, pz=shared(entry("person", env.people["guest"])), display_filters=display)
    detail = f"{views}{row['id']}/"
    visible = send(guest, "GET", detail)
    assert visible["pz"]["can_change"] and not visible["pz"]["can_publish"]
    assert visible["pz"]["audience"] == []
    send(guest, "PATCH", detail, {"pz": visible["pz"]}, 403)
    send(guest, "PATCH", detail, {"access": 1}, 403)
    send(guest, "PATCH", detail, {"display_filters": {"pz_controls": []}}, 403)
    changed = send(guest, "PATCH", detail, {"display_filters": {"layout": "board"}})
    assert changed["display_filters"] == display | {"layout": "board"}
    assert send(owner, "GET", detail)["pz"]["audience"] == row["pz"]["audience"]
    send(owner, "PATCH", detail, {"display_filters": {"pz_controls": ["invalid"]}}, 422)


@pytest.mark.feature("access")
def test_workspace_publication_checks_legacy_and_rich_project_selections_before_and_after_a_change(env, workspace):
    other = new_project(workspace, "Finance", "FIN")
    owner, views = env.client["owner"], f"{W}views/"
    first, second = str(env.project.id), str(other.id)
    row = make_view(owner, views, filters={"project": [first]}, access=1)
    detail = f"{views}{row['id']}/"
    picked = {"or": [{"project_id": first}, {"NOT": {"not": {"project_id__in": second}}}]}
    send(owner, "PATCH", detail, {"rich_filters": picked}, 403)
    send(owner, "PATCH", detail, {"filters": {"project": [first, second]}}, 403)
    grant = give(env.people["owner"], ["project.views.manage"], {"project": other.id})
    send(owner, "PATCH", detail, {"rich_filters": picked})
    take(grant)
    send(owner, "PATCH", detail, {"rich_filters": {}}, 403)
    assert send(owner, "GET", detail)["rich_filters"] == picked


def test_plane_view_methods_keep_their_shapes(env, views):
    owner, member = (env.client[key] for key in ("owner", "member"))
    omitted = make_view(owner, views)
    explicit = make_view(owner, views, access=0)
    for view in (omitted, explicit):
        assert (view["access"], view["pz"]["sharing"]) == (0, "private")
        assert_hidden(member, f"{views}{view['id']}/", f"{views}{uuid.uuid4()}/")

    made = make_view(owner, views, access=1, name_ar="عمل عاجل")
    detail = f"{views}{made['id']}/"
    assert (made["access"], made["pz"]["sharing"], made["name_ar"]) == (1, "everyone", "عمل عاجل")
    base_keys = set(IssueViewSerializer(IssueView.objects.get(pk=made["id"])).data)
    changed = send(owner, "PUT", detail, {"name": "All work", "name_ar": "كل العمل"})
    assert (changed["name"], changed["name_ar"]) == ("All work", "كل العمل")
    patched = send(owner, "PATCH", detail, {"name": "All tasks"})
    listed = send(member, "GET", views)
    retrieved = send(member, "GET", detail)
    for payload in (made, changed, patched, retrieved, *listed):
        native_keys = base_keys | ({"is_favorite"} if views != f"{W}views/" and "is_favorite" in payload else set())
        assert payload.keys() == native_keys | {"name_ar", "pz"}
    assert (patched["name"], patched["name_ar"], patched["pz"]["sharing"]) == ("All tasks", "كل العمل", "everyone")
    [row] = listed
    assert (row["name_ar"], retrieved["name_ar"]) == ("كل العمل", "كل العمل")
    send(owner, "DELETE", detail, status=204)
    assert send(member, "GET", views) == []


def test_only_the_owner_changes_audience_and_everyone_editors_can_rename(env, views):
    owner, inside = (env.client[key] for key in ("owner", "inside"))
    view = make_view(owner, views, pz=shared(entry("team", env.team)))
    detail = f"{views}{view['id']}/"
    for method in ("PUT", "PATCH", "DELETE"):
        send(inside, method, detail, {"name": "Another name"}, 403)

    public = send(owner, "PATCH", detail, {"access": 1})
    assert public["pz"]["sharing"] == "everyone"
    if views != f"{W}views/":
        send(inside, "PATCH", detail, {"name": "A new name"}, 403)
        give(env.people["inside"], ["project.views.manage"], {"project": env.project.id})
    changed = send(inside, "PATCH", detail, {"name": "A new name"})
    assert (changed["name"], changed["owned_by"], changed["pz"]["sharing"]) == (
        "A new name",
        str(env.people["owner"].id),
        "everyone",
    )
    send(inside, "PATCH", detail, {"access": 0}, 403)
    send(inside, "PATCH", detail, {"pz": shared(entry("person", env.people["inside"]))}, 403)
    send(inside, "DELETE", detail, status=403)
    private = send(owner, "PATCH", detail, {"pz": {"sharing": "private"}})
    assert (private["pz"]["sharing"], private["pz"]["audience"], private["access"]) == ("private", [], 0)
    for method in ("GET", "PATCH", "DELETE"):
        assert_hidden(inside, detail, f"{views}{uuid.uuid4()}/", method)


def test_invalid_audience_leaves_the_view_and_its_filters_unchanged(env, views, make_user):
    owner = env.client["owner"]
    disabled = make_user("disabled@example.com", is_active=False)
    saved = {"filters": {"priority": ["urgent"]}, "pz": shared(entry("team", env.team))}
    view = make_view(owner, views, **saved)
    detail = f"{views}{view['id']}/"
    invalid = [
        shared(),
        shared(entry("person", disabled)),
        shared({"kind": "everyone"}),
        *(shared({"kind": kind, "id": str(uuid.uuid4())}) for kind in ("person", "team", "department")),
    ]
    for data in invalid:
        for method, url in (("POST", views), ("PATCH", detail)):
            result = send(owner, method, url, {"name": "Failed write", "filters": {}, "pz": data}, 422)
            assert result["code"] == "invalid_audience"
    [kept] = send(owner, "GET", views)
    assert (kept["id"], kept["name"], kept["filters"], kept["pz"]) == (
        view["id"],
        view["name"],
        view["filters"],
        view["pz"],
    )


def test_filter_and_display_data_survive_sharing_changes(env, views):
    owner, member = (env.client[key] for key in ("owner", "member"))
    cost = Field.objects.create(scope_type="project", project=env.project, type="number", name_en="Cost")
    settings = {
        "filters": {"priority": ["urgent"]},
        "rich_filters": {"and": [{"priority__exact": "urgent"}, {f"customproperty_{cost.id}__gte": "10"}]},
        "display_filters": {"layout": "board", "group_by": "state", "order_by": "-created_at"},
        "display_properties": {"priority": True, "assignee": False},
    }
    view = make_view(owner, views, **settings)
    detail = f"{views}{view['id']}/"
    changed = send(owner, "PATCH", detail, {"pz": shared(entry("person", env.people["member"]))})
    read = send(member, "GET", detail)
    for payload in (view, changed, read):
        assert {key: payload[key] for key in settings} == settings


@pytest.mark.feature("custom_fields")
def test_editors_without_a_saved_field_see_no_value_and_do_not_erase_the_filter(env, views):
    owner, member = (env.client[key] for key in ("owner", "member"))
    cost = Field.objects.create(scope_type="project", project=env.project, type="number", name_en="Budget")
    FieldRole.objects.create(field=cost, role=roles.builtin("manager"), can_view=True)
    key = f"customproperty_{cost.id}"
    common = {"priority__exact": "urgent"}
    settings = {
        "rich_filters": {"and": [common, {"not": {"or": [{f"{key}__gte": "712345.67"}]}}]},
        "display_filters": {"layout": "table", "group_by": key, "order_by": "-" + key},
        "display_properties": {key: True, "priority": True, "customproperty_team": True},
    }
    made = make_view(owner, views, access=1, **settings)
    detail = f"{views}{made['id']}/"
    assert made["rich_filters"] == settings["rich_filters"]
    for row in [send(member, "GET", detail), *send(member, "GET", views)]:
        assert row["pz"]["filters_limited"] is True
        assert key not in json.dumps(row)
        assert "712345.67" not in json.dumps(row)
        assert row["rich_filters"] == {"and": [common]}
        assert row["display_properties"] == {"priority": True, "customproperty_team": True}
        assert row["display_filters"] == {"layout": "table"}
    send(member, "PATCH", detail, {"rich_filters": {}, "display_filters": {"layout": "board"}}, 403)
    send(member, "PATCH", detail, {"rich_filters": settings["rich_filters"]}, 403)
    if views != f"{W}views/":
        give(env.people["member"], ["project.views.manage"], {"project": env.project.id})
        send(member, "PATCH", detail, {"rich_filters": {}}, 403)
    send(member, "PATCH", detail, {"name": "Today"})
    owner_row = send(owner, "GET", detail)
    assert owner_row["name"] == "Today"
    assert {key: owner_row[key] for key in settings} == settings
    cost.delete()
    deleted = send(owner, "GET", detail)
    assert deleted["pz"]["filters_limited"] is True
    assert deleted["rich_filters"] == {"and": [common]}
    assert IssueView.objects.get(id=made["id"]).rich_filters == settings["rich_filters"]


def test_team_usage_tracks_replacement_and_view_removal(env, views):
    give(env.people["owner"], ["org.groups.manage"], ORG)
    owner, inside = (env.client[key] for key in ("owner", "inside"))
    team = f"{PZ}teams/{env.team.id}/"
    assert send(owner, "GET", f"{team}usage/")["uses"] == []

    made = make_view(owner, views, pz=shared(entry("team", env.team)))
    detail = f"{views}{made['id']}/"
    [use] = send(owner, "GET", f"{team}usage/")["uses"]
    expected_place = {"organization": True} if views == f"{W}views/" else {"project": str(env.project.id)}
    assert (use["kind"], use["place"]) == ("view", expected_place)
    assert made["name"] in json.dumps(use)
    assert send(owner, "DELETE", team, status=409)["code"] == "team_in_use"

    send(owner, "PATCH", detail, {"pz": shared(entry("person", env.people["member"]))})
    assert_hidden(inside, detail, f"{views}{uuid.uuid4()}/")
    assert send(owner, "GET", f"{team}usage/")["uses"] == []
    send(owner, "PATCH", detail, {"pz": shared(entry("team", env.team))})
    send(owner, "DELETE", detail, status=204)
    assert send(owner, "GET", f"{team}usage/")["uses"] == []
    send(owner, "DELETE", team, status=204)


def test_only_settings_manager_can_clean_up_an_orphaned_shared_view(env, views):
    owner, cleaner, member = (env.client[key] for key in ("owner", "inside", "member"))
    give(env.people["inside"], ["org.settings.manage", "org.people.manage"], ORG)
    made = make_view(owner, views, pz=shared(entry("team", env.team), entry("person", env.people["member"])))
    private = make_view(owner, views)
    other_team = make_view(owner, views, pz=shared(entry("person", env.people["member"])))
    detail = f"{views}{made['id']}/"
    for method in ("PATCH", "DELETE"):
        send(cleaner, method, detail, {"name": "New name"}, 403)

    send(cleaner, "POST", f"{PZ}people/{env.people['owner'].id}/deactivate/", {"confirm": True}, 204)
    if views != f"{W}views/":
        send(cleaner, "PATCH", detail, {"name": "Retired"}, 403)
        give(env.people["inside"], ["project.views.manage"], {"project": env.project.id})
    retired = send(cleaner, "GET", detail)
    assert (retired["pz"]["owner_gone"], retired["pz"]["can_change"], retired["pz"]["audience"]) == (True, True, [])
    assert retired["pz"]["can_delete"] is True
    assert send(member, "GET", detail)["pz"]["can_change"] is False
    send(member, "DELETE", detail, status=403)
    assert_hidden(cleaner, f"{views}{private['id']}/", f"{views}{uuid.uuid4()}/", "DELETE")
    assert_hidden(cleaner, f"{views}{other_team['id']}/", f"{views}{uuid.uuid4()}/", "DELETE")
    assert send(cleaner, "PATCH", detail, {"name": "Retired"})["name"] == "Retired"
    send(cleaner, "DELETE", detail, status=204)
    assert send(cleaner, "GET", views) == []


def test_search_and_export_names_follow_the_readers_current_access(env):
    owner, inside, member, outside = (env.client[key] for key in ("owner", "inside", "member", "outside"))
    views = f"{env.project_url}views/"
    made = make_view(owner, views, pz=shared(entry("team", env.team)))
    search = f"{W}search/?search=Urgent&entities=issue_view&workspace_search=true"

    def results(who):
        return [row["id"] for row in send(who, "GET", search)["results"]["issue_view"]]

    def filename(who):
        response = who.post(
            f"{PZ}exports/work-items/",
            {"format": "csv", "project": str(env.project.id), "view": made["id"]},
            content_type="application/json",
        )
        assert response.status_code == 200
        return response["Content-Disposition"]

    assert results(inside) == [made["id"]]
    assert results(member) == results(outside) == []
    assert made["name"] in filename(inside)
    assert made["name"] not in filename(member)
    send(owner, "PATCH", f"{views}{made['id']}/", {"pz": {"sharing": "private"}})
    assert results(inside) == []
    assert made["name"] not in filename(inside)


def test_favourites_follow_audience_membership(env):
    owner, inside, member = (env.client[key] for key in ("owner", "inside", "member"))
    view = make_view(owner, f"{env.project_url}views/", pz=shared(entry("team", env.team)))
    view_id = view["id"]
    favourites = f"{env.project_url}user-favorite-views/"
    send(member, "POST", favourites, {"view": view_id}, 404)
    send(inside, "POST", favourites, {"view": view_id}, 204)
    detail = f"{env.project_url}views/{view_id}/"
    assert send(inside, "GET", detail)["is_favorite"] is True

    send(inside, "DELETE", f"{favourites}{view_id}/", status=204)
    assert send(inside, "GET", detail)["is_favorite"] is False
    all_favourites = f"{W}user-favorites/"
    body = {"entity_type": "view", "entity_identifier": view_id, "project_id": str(env.project.id)}
    made = send(inside, "POST", all_favourites, body)
    assert made["entity_data"]["id"] == view_id
    assert view_id in json.dumps(send(inside, "GET", all_favourites))

    with changes.change(env.people["owner"], "test") as change:
        teams.remove_member(change, env.team, env.people["inside"])
    assert_hidden(inside, detail, f"{env.project_url}views/{uuid.uuid4()}/")
    assert view_id not in json.dumps(send(inside, "GET", all_favourites))


@pytest.mark.feature("views")
def test_a_shared_list_view_cannot_give_or_keep_access_to_items(env, workspace):
    owner, inside, outside = (env.client[key] for key in ("owner", "inside", "outside"))
    work_list = new_project(workspace, "Private work list", "LIST")
    with changes.automatic():
        ProjectPlace.objects.create(project=work_list, department=env.department, kind=ProjectPlace.Kind.LIST)
    give(env.people["owner"], "manager", {"project": work_list.id})
    inherited = give([entry("team", env.team)], "editor", {"department": env.department.id})
    give(env.people["inside"], "editor", {"project": work_list.id})
    Issue.objects.create(name="Own work list item", project=work_list, priority="urgent")
    other = new_project(workspace, "Another private project", "SECRET")
    give(env.people["owner"], "editor", {"project": other.id})
    Issue.objects.create(name="Owner-only item", project=other, priority="urgent")

    path = f"{W}projects/{work_list.id}/"
    filters = {"priority__exact": "urgent"}
    audience = shared(entry("team", env.team))
    made = make_view(owner, f"{path}views/", pz=audience, rich_filters=filters)
    global_view = make_view(owner, f"{W}views/", pz=audience, rich_filters=filters)
    detail = f"{path}views/{made['id']}/"
    assert send(outside, "GET", detail)["id"] == made["id"]

    take(inherited)
    # The department's default Reader grant also reaches members of the department.
    with changes.change(env.people["owner"], "test") as change:
        departments.remove_member(change, env.department, env.people["outside"])

    unknown = f"{W}projects/{uuid.uuid4()}/"
    assert_hidden(outside, detail, f"{unknown}views/{made['id']}/")
    assert_hidden(outside, f"{path}views/", f"{unknown}views/")
    suffix = "?" + urlencode({"filters": json.dumps(filters)})
    assert_hidden(outside, f"{path}issues/{suffix}", f"{unknown}issues/{suffix}")

    expected = {"owner": ["Own work list item", "Owner-only item"], "inside": ["Own work list item"], "outside": []}
    for key, names in expected.items():
        client = env.client[key]
        shared_filter = send(client, "GET", f"{W}views/{global_view['id']}/")["rich_filters"]
        query = urlencode({"filters": json.dumps(shared_filter)})
        issues = send(client, "GET", f"{W}issues/?{query}")
        assert issues["total_count"] == len(names)
        assert sorted(row["name"] for row in issues["results"]) == sorted(names)
    assert send(inside, "GET", detail)["id"] == made["id"]
