# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import uuid
from types import SimpleNamespace

import pytest

from projectzero.ins import ready_made, spec, starters
from projectzero.ins.dashboard_models import Dashboard
from projectzero.org import changes, departments
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give, take
from plane.db.models import Issue, IssueAssignee, Project, State

pytestmark = [
    pytest.mark.contract,
    pytest.mark.django_db,
    pytest.mark.feature("dashboards"),
]


@pytest.fixture
def org(workspace, make_user):
    project = Project.objects.create(name="Main", identifier="MAIN", workspace=workspace, network=0)
    other = Project.objects.create(name="Other", identifier="OTHER", workspace=workspace, network=0)
    manager, reader, editor, outsider = [
        make_user(f"{role}@example.com", language="ar" if role == "reader" else "en")
        for role in ("manager", "reader", "editor", "outsider")
    ]
    grant = give(manager, "manager", {"project": project.id})
    give(reader, "reader", {"project": project.id})
    give(editor, "editor", {"project": project.id})
    give(manager, "reader", {"project": other.id})
    give(outsider, "admin", ORG)
    for place in (project, other):
        state = State.objects.create(name="Todo", project=place, group="unstarted", default=True, color="#60646C")
        item = Issue.objects.create(name=place.name, project=place, state=state)
        IssueAssignee.objects.create(issue=item, assignee=manager, project=place, workspace=workspace)
    return SimpleNamespace(
        project=str(project.id),
        other=str(other.id),
        reader_user=reader,
        manager_user=manager,
        editor_user=editor,
        grant=grant,
        manager=caller(manager),
        reader=caller(reader),
        editor=caller(editor),
        outsider=caller(outsider),
        reader_id=str(reader.id),
    )


def _templates(call):
    return {row["ready_made"]: row for row in call("GET", "dashboards/?tab=ready_made").json()["results"]}


def _count(call, page, kind="number", **body):
    card = next(card for card in page["cards"] if card["kind"] == kind)
    response = call("POST", f"dashboards/{page['id']}/cards/{card['id']}/data/", body).json()
    assert response["error"] is None
    return response["total"]["count"]


def test_ready_made_is_stable_and_uses_each_viewers_access_language_and_assignments(org):
    rows = _templates(org.manager)
    assert set(rows) == set(ready_made.TEMPLATES)
    assert set(_templates(org.outsider)) == set(rows) - {"budget"}
    del rows["budget"]
    assert _templates(org.reader)["my-work"]["name"]["label"] == "أسبوعي"
    assert _templates(org.outsider)["project-overview"]["id"] == rows["project-overview"]["id"]
    for key, row in rows.items():
        assert row["source_projects"] == []
        assert row["owner"] is None and not row["owner_gone"] and not row["can_edit"] and not row["is_mine"]
        path = f"dashboards/{row['id']}/"
        page = org.manager("GET", path).json()
        arabic = org.reader("GET", path).json()
        assert len(page["cards"]) == row["card_count"] == len(ready_made.TEMPLATES[key]["cards"])
        assert all(spec.check(card["kind"], card["spec"]) == card["spec"] for card in page["cards"])
        assert arabic["cards"][0]["title"] != page["cards"][0]["title"]
        if key == "project-overview":
            assert [_count(call, page) for call in (org.manager, org.reader, org.outsider)] == [2, 1, 0]
        if key == "my-work":
            assert [_count(call, page, "bar") for call in (org.manager, org.reader)] == [2, 0]
        assert org.outsider("PATCH", path, {"owner": "me"}).status_code == 403
        assert org.outsider("PATCH", path, {"filters": {}}).status_code == 403
        assert org.outsider("DELETE", path).status_code == 403
        assert org.manager("DELETE", f"{path}cards/{page['cards'][0]['id']}/").status_code == 403
        assert org.reader("POST", f"{path}cards/", page["cards"][0]).status_code == 403
        response = org.reader("POST", f"{path}copy/", {})
        assert response.status_code == 201
        copy = response.json()
        assert copy["ready_made"] is None and copy["owner"]["id"] == org.reader_id
        assert copy["cards"][0]["title"] == arabic["cards"][0]["title"]
        assert org.manager("GET", f"dashboards/{copy['id']}/").status_code == 404
        assert org.reader("PATCH", f"dashboards/{copy['id']}/", {"name": {"ar": "نسخة"}}).status_code == 200
    assert len(org.reader("GET", "dashboards/?tab=mine").json()["results"]) == len(rows)
    assert not org.manager("GET", "dashboards/").json()["results"]


def _list(call, tab="all"):
    response = call("GET", f"dashboards/?tab={tab}")
    assert response.status_code == 200
    return response.json()["results"]


def test_project_dashboard_creation_and_listing_are_retired(org):
    new = {"name": {"en": "Main report"}, "project": org.project, "starter": "work_items"}
    for call in (org.manager, org.reader, org.outsider):
        assert refusal(call("POST", "dashboards/", new)) == (422, "invalid_dashboard")
        assert refusal(call("GET", f"dashboards/?project={org.project}")) == (422, "invalid_dashboard")
    assert not Dashboard.objects.filter(project_id=org.project).exists()


def test_only_current_project_managers_can_recover_legacy_reports_by_private_copy(org):
    legacy = Dashboard.objects.create(
        name_en="Old report", project_id=org.project, filters={"project_id__in": org.project}
    )
    starters.add(legacy, "work_items", "en")
    path = f"dashboards/{legacy.id}/"
    [row] = _list(org.manager)
    assert row["id"] == str(legacy.id)
    assert row["project"] == {"id": org.project, "label": "Main"}
    assert row["source_projects"] == [row["project"]]
    assert row["owner"] is None and not row["owner_gone"] and not row["can_edit"]
    assert _list(org.manager, "mine") == _list(org.manager, "shared") == []
    page = org.manager("GET", path).json()
    assert _count(org.manager, page) == 1
    card = f"{path}cards/{page['cards'][0]['id']}/"
    for call in (org.reader, org.editor, org.outsider):
        assert _list(call) == []
        for method, url in (("GET", path), ("POST", f"{path}copy/"), ("POST", f"{card}data/")):
            assert refusal(call(method, url, {})) == (404, "not_found")
    assert org.manager("PATCH", path, {"sharing": {"view": [], "edit": []}}).status_code == 403
    assert org.manager("PATCH", path, {"owner": "me"}).status_code == 403
    assert org.manager("PATCH", card, {"title": "No"}).status_code == 403
    assert org.manager("DELETE", path).status_code == 403
    copy = org.manager("POST", f"{path}copy/", {}).json()
    assert copy["project"] is None and copy["is_mine"] and not copy["is_shared"]
    assert copy["can_edit"] and _count(org.manager, copy) == 1
    assert org.reader("GET", f"dashboards/{copy['id']}/").status_code == 404
    take(org.grant)
    # Without a refresh, a total may be thirty seconds old.
    assert _count(org.manager, copy, refresh=True) == 0
    assert org.manager("POST", f"{path}copy/", {}).status_code == 404
    assert org.manager("GET", path).status_code == 404
    [remaining] = _list(org.manager)
    assert remaining["id"] == copy["id"] and remaining["source_projects"] == []


def test_project_selections_never_share_and_labels_follow_each_readers_current_access(org):
    made = org.manager("POST", "dashboards/", {"name": {"en": "Both"}, "starter": "work_items"}).json()
    path = f"dashboards/{made['id']}/"
    assert made["source_projects"] == []
    filters = {"project_id__in": f"{org.other},{org.project},{org.other}"}
    main, other = {"id": org.project, "label": "Main"}, {"id": org.other, "label": "Other"}
    assert org.manager("PATCH", path, {"filters": filters}).json()["source_projects"] == [main, other]
    assert _list(org.reader) == []
    assert org.reader("GET", path).status_code == 404
    sharing = {"view": [{"kind": "person", "id": org.reader_id}], "edit": []}
    assert not org.manager("GET", path).json()["can_publish"]
    assert org.manager("PATCH", path, {"sharing": sharing}).status_code == 403
    give(org.manager_user, ["project.reports.create"], {"project": org.other})
    assert org.manager("PATCH", path, {"sharing": sharing}).status_code == 200
    _templates(org.manager)
    [owned] = _list(org.manager)
    assert owned["source_projects"] == [main, other] and owned["card_count"] == 3
    assert _list(org.manager, "mine") == [owned]
    assert _list(org.reader, "mine") == []
    [shared] = _list(org.reader, "shared")
    assert _list(org.reader) == [shared] == org.reader("GET", "dashboards/").json()["results"]
    assert shared["id"] == made["id"] and shared["source_projects"] == [main]
    assert org.reader("GET", path).json()["source_projects"] == [main]
    assert _count(org.reader, made) == 1
    assert _list(org.editor) == []
    take(org.grant)
    assert _list(org.manager)[0]["source_projects"] == [other]
    assert not _list(org.manager)[0]["can_edit"]
    assert org.manager("PATCH", path, {"filters": {}}).status_code == 403
    assert _list(org.reader)[0]["source_projects"] == [main]
    assert org.manager("PATCH", path, {"sharing": {"view": [], "edit": []}}).status_code == 200
    assert org.reader("GET", path).status_code == 404
    assert _list(org.reader) == []


@pytest.mark.feature("access", "dashboards")
def test_project_dashboard_requires_both_manual_edit_sharing_and_a_grant_on_each_source(org):
    made = org.manager("POST", "dashboards/", {"name": {"en": "Plans"}}).json()
    path = f"dashboards/{made['id']}/"
    spec = {"source": "work_items", "measures": [{"fn": "count"}], "filters": {"project_id": org.project}}
    body = {"kind": "number", "spec": spec, "layout": {"x": 0, "y": 0, "w": 4, "h": 2}}
    card = org.manager("POST", f"{path}cards/", body).json()
    widget = f"{path}cards/{card['id']}/"
    project = {"project": org.project}
    give(org.editor_user, ["project.views.manage"], project)
    give(org.reader_user, ["project.reports.create"], project)
    assert org.reader("GET", path).status_code == 404
    sharing = {
        "view": [{"kind": "person", "id": org.reader_id}],
        "edit": [{"kind": "person", "id": str(org.editor_user.id)}],
    }
    assert org.manager("PATCH", path, {"sharing": sharing}).status_code == 200
    assert org.reader("PATCH", widget, {"title": "Viewer"}).status_code == 403
    assert org.editor("PATCH", widget, {"title": "Only View editor"}).status_code == 403
    copy = org.editor("POST", path + "copy/", {}).json()
    assert copy["can_edit"] and not copy["can_publish"] and not copy["is_shared"]
    assert org.editor("PATCH", f"dashboards/{copy['id']}/", {"sharing": sharing}).status_code == 403
    grant = give(org.editor_user, ["project.reports.create"], project)
    assert org.editor("PATCH", widget, {"title": "Edited"}).status_code == 200
    assert org.editor("PATCH", path, {"sharing": sharing}).status_code == 403
    assert org.editor("DELETE", path).status_code == 403
    other = spec | {"filters": {"project_id__in": org.other}}
    assert org.editor("POST", path + "cards/", body | {"spec": other}).status_code == 403
    assert org.editor("PATCH", widget, {"spec": other}).status_code == 403
    assert org.manager("PATCH", path, {"filters": other["filters"]}).status_code == 403
    take(grant)
    assert not org.editor("GET", path).json()["can_edit"]
    assert org.editor("DELETE", widget).status_code == 403
    assert org.editor("PATCH", path, {"layout": []}).status_code == 403
    [kept] = org.manager("GET", path).json()["cards"]
    assert kept["title"] == "Edited" and kept["spec"]["filters"] == spec["filters"]


def test_groups_include_only_positive_selections_on_work_and_time_cards(org):
    made = org.manager("POST", "dashboards/", {"name": {"en": "Sources"}}).json()
    path = f"dashboards/{made['id']}/"

    def add(source, filters):
        body = {"source": source, "measures": [{"fn": "count"}], "filters": filters}
        card = {"kind": "number", "spec": body, "layout": {"x": 0, "y": 0, "w": 4, "h": 2}}
        assert org.manager("POST", f"{path}cards/", card).status_code == 201

    add("requests", {"project_id": org.other})
    add("work_items", {"not": {"project_id__in": org.project}})
    add("time_entries", {"OR": [{"NOT": {"project_id": org.other}}, {"priority": "low"}]})
    assert _list(org.manager)[0]["source_projects"] == []
    add("work_items", {"and": [{"project_id": org.project}, {"not": {"project_id": org.other}}]})
    assert _list(org.manager)[0]["source_projects"] == [{"id": org.project, "label": "Main"}]
    add("time_entries", {"or": [{"project_id__in": org.other}, {"project_id": org.project}]})
    [row] = _list(org.manager)
    assert [item["id"] for item in row["source_projects"]] == [org.project, org.other]
    assert org.manager("GET", path).json()["source_projects"] == row["source_projects"]


def test_department_share_requires_current_membership(org, workspace):
    with changes.change(workspace.owner) as ch:
        department = departments.create(ch, code="IT", name_en="IT")
        departments.join(ch, department, org.reader_user)
    page = org.manager("POST", "dashboards/", {"name": {"en": "Department report"}}).json()
    path = f"dashboards/{page['id']}/"
    sharing = {"view": [{"kind": "department", "id": str(department.id)}], "edit": []}
    assert org.manager("PATCH", path, {"sharing": sharing}).status_code == 200
    assert _list(org.reader, "shared")[0]["id"] == page["id"]
    assert _list(org.editor) == []
    with changes.change(workspace.owner) as ch:
        departments.remove_member(ch, department, org.reader_user)
    assert _list(org.reader) == []
    assert org.reader("GET", path).status_code == 404


@pytest.mark.feature("dashboards")
def test_copy_remaps_only_local_references_and_does_not_copy_audiences(org):
    original = org.manager("POST", "dashboards/", {"name": {"en": "Private"}, "starter": "work_items"}).json()
    path = f"dashboards/{original['id']}/"
    assert org.outsider("POST", f"{path}copy/", {}).status_code == 404
    sharing = {"view": [{"kind": "person", "id": org.reader_id}], "edit": []}
    filters = {"priority__in": "high"}
    assert org.manager("PATCH", path, {"sharing": sharing, "filters": filters}).status_code == 200
    widget = original["cards"][0]
    text = "{{widget:" + widget["id"].upper() + "}}"
    literal = " {{dashboard}} {{viewer}} {{widget:" + str(uuid.uuid4()) + "}} {{unknown}}"
    body = {"kind": "text", "spec": {"text": text + text + literal}, "layout": widget["layout"] | {"y": 8}}
    note = org.manager("POST", f"{path}cards/", body).json()
    group = {
        "kind": "group",
        "title": "Group",
        "spec": {"members": [note["id"], widget["id"]]},
        "layout": body["layout"],
    }
    assert org.manager("POST", f"{path}cards/", group).status_code == 201
    assert org.reader("GET", "dashboards/?tab=shared").json()["results"][0]["id"] == original["id"]
    response = org.reader("POST", f"{path}copy/", {"name": {"en": "Copy"}})
    assert response.status_code == 201
    copy = response.json()
    assert copy["is_mine"] and copy["can_edit"] and not copy["is_shared"]
    assert copy["sharing"] == {"view": [], "edit": []} and copy["filters"] == filters and copy["name"]["en"] == "Copy"
    by_kind = {card["kind"]: card for card in copy["cards"]}
    target = by_kind["number"]["id"]
    assert target != widget["id"]
    assert by_kind["group"]["spec"]["members"] == [by_kind["text"]["id"], target]
    assert by_kind["text"]["spec"]["text"] == ("{{widget:" + target + "}}") * 2 + literal
    assert org.manager("GET", f"dashboards/{copy['id']}/").status_code == 404
    assert org.reader("GET", f"{path}cards/{widget['id']}/data.csv").status_code == 200
