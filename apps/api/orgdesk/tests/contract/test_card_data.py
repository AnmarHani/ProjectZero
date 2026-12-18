# SPDX-License-Identifier: AGPL-3.0-only

"""Contract tests for card data & preview endpoints, access isolation, filter/notice privacy and starters (TK-301)."""

import uuid
from types import SimpleNamespace

import pytest

from orgdesk.ins.dashboard_models import Card
from orgdesk.items import values
from orgdesk.items.field_models import Field, FieldRole
from orgdesk.org import roles
from orgdesk.tests.desk import caller, refusal
from orgdesk.tests.give import give
from plane.db.models import Issue, IssueAssignee, Project, State

pytestmark = [
    pytest.mark.contract,
    pytest.mark.django_db,
    pytest.mark.fr("FR-20.3", "FR-20.4", "FR-20.5", "FR-20.6", "FR-20.10", "FR-20.11", "FR-08.3", "NFR-03"),
]


def _set_val(issue, field, raw):
    q = {"field_id": str(field.id), "type": field.type, "required": False, "options": [], "config": field.config}
    values.set(issue.id, {str(field.id): raw}, [q], check_required=False)


@pytest.fixture
def org(workspace, make_user):
    """Two projects with identical items. Sara is manager of A, Omar is member of A, Huda is in both, Dana in none."""
    proj_a = Project.objects.create(name="Project A", identifier="PRJA", workspace=workspace, network=0)
    proj_b = Project.objects.create(name="Project B", identifier="PRJB", workspace=workspace, network=0)
    state_a = State.objects.create(name="Todo", project=proj_a, group="unstarted", default=True, color="#60646C")
    state_b = State.objects.create(name="Todo", project=proj_b, group="unstarted", default=True, color="#60646C")

    sara = make_user("sara@example.com", display_name="Sara")
    omar = make_user("omar@example.com", display_name="Omar")
    huda = make_user("huda@example.com", display_name="Huda")
    dana = make_user("dana@example.com", display_name="Dana")
    only_b = make_user("onlyb@example.com", display_name="OnlyB")

    give(sara, "project_manager", {"project": proj_a.id})
    give(omar, "member", {"project": proj_a.id})
    give(huda, "member", {"project": proj_a.id})
    give(huda, "member", {"project": proj_b.id})
    give(only_b, "member", {"project": proj_b.id})

    score = Field.objects.create(scope_type="organization", type="number", name_en="Score", name_ar="النقاط")
    salary = Field.objects.create(scope_type="project", project=proj_a, type="number", name_en="Salary")
    FieldRole.objects.create(field=salary, role=roles.builtin("project_manager"), can_view=True)

    # Same 3 items in each project (2 with score, 1 empty).
    for proj, state, assignee in ((proj_a, state_a, omar), (proj_b, state_b, only_b)):
        for idx, (prio, val, sal) in enumerate((("high", "10", "500"), ("high", "30", "1500"), ("low", None, "200"))):
            item = Issue.objects.create(name=f"{proj.identifier}-{idx}", project=proj, state=state, priority=prio)
            IssueAssignee.objects.create(issue=item, assignee=assignee, project=proj, workspace=workspace)
            if val is not None:
                _set_val(item, score, val)
            if proj == proj_a:
                _set_val(item, salary, sal)

    call = {name: caller(user) for name, user in (("Sara", sara), ("Omar", omar), ("Huda", huda), ("Dana", dana))}
    return SimpleNamespace(
        proj_a=proj_a,
        proj_b=proj_b,
        state_a=state_a,
        state_b=state_b,
        sara=sara,
        omar=omar,
        huda=huda,
        dana=dana,
        only_b=only_b,
        score=score,
        salary=salary,
        call=call,
    )


def test_access_isolation_and_viewer_in_none_gets_zeros(org):
    """Two projects with the same items; a viewer in one sees only that project's numbers; a viewer in none gets
    zeros and scope_notice=True, not an error."""
    spec_all = {
        "source": "work_items",
        "measures": [{"fn": "avg", "key": f"customproperty_{org.score.id}"}],
        "group_by": {"key": "priority"},
    }
    spec_pinned_a = spec_all | {"filters": {"project_id": str(org.proj_a.id)}}

    as_omar = org.call["Omar"]("POST", "dashboards/preview/", {"kind": "bar", "spec": spec_all}).json()
    as_omar_a = org.call["Omar"]("POST", "dashboards/preview/", {"kind": "bar", "spec": spec_pinned_a}).json()
    as_huda = org.call["Huda"]("POST", "dashboards/preview/", {"kind": "bar", "spec": spec_all}).json()
    as_dana = org.call["Dana"]("POST", "dashboards/preview/", {"kind": "bar", "spec": spec_all}).json()

    assert as_omar["error"] is None
    assert as_omar["groups"] == as_omar_a["groups"]
    assert (
        as_omar["total"]
        == as_omar_a["total"]
        == {
            "values": ["20"],
            "combined": None,
            "empty_count": 1,
            "count": 3,
        }
    )
    assert as_omar["scope_notice"] is True
    assert as_omar_a["scope_notice"] is False

    # Huda sees both projects (6 items, 2 empty).
    assert as_huda["total"]["count"] == 6
    assert as_huda["total"]["empty_count"] == 2

    # Dana is in no project: built-in cards answer zeros and scope_notice=True (not an error); custom fields are hidden.
    assert as_dana["error"]["code"] == "field_unavailable"
    dana_grouped = org.call["Dana"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "bar",
            "spec": {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "priority"}},
        },
    ).json()
    assert dana_grouped["error"] is None
    assert dana_grouped["groups"] == []
    assert dana_grouped["total"] == {"values": [0], "combined": None, "empty_count": 0, "count": 0}
    assert dana_grouped["scope_notice"] is True

    dana_count = org.call["Dana"](
        "POST",
        "dashboards/preview/",
        {"kind": "number", "spec": {"source": "work_items", "measures": [{"fn": "count"}]}},
    ).json()
    assert dana_count["error"] is None
    assert dana_count["total"] == {"values": [0], "combined": None, "empty_count": 0, "count": 0}
    assert dana_count["scope_notice"] is True


def test_no_leaks_through_counts_groups_or_empty_count(org):
    """Grouped by project_id or assignees__id: hidden projects and people only in them never appear, not even with 0."""
    by_project = org.call["Omar"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "bar",
            "spec": {
                "source": "work_items",
                "measures": [{"fn": "sum", "key": f"customproperty_{org.score.id}"}],
                "group_by": {"key": "project_id"},
            },
        },
    ).json()
    assert [g["key"] for g in by_project["groups"]] == [str(org.proj_a.id)]
    assert by_project["groups"][0]["empty_count"] == 1
    assert str(org.proj_b.id) not in str(by_project)
    assert "Project B" not in str(by_project)

    by_assignee = org.call["Omar"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "bar",
            "spec": {
                "source": "work_items",
                "measures": [{"fn": "count"}],
                "group_by": {"key": "assignees__id"},
            },
        },
    ).json()
    assert [g["key"] for g in by_assignee["groups"]] == [str(org.omar.id)]
    assert "OnlyB" not in str(by_assignee)


def test_no_leaks_through_restricted_field_filters_or_measures(org):
    """Filter on a manager-only field is ignored for a member; measure on it returns the exact same field_unavailable
    body as a made-up UUID."""
    restricted_filter = {f"customproperty_{org.salary.id}__gte": "1000"}
    base = {"source": "work_items", "measures": [{"fn": "count"}]}

    as_omar_filtered = org.call["Omar"](
        "POST", "dashboards/preview/", {"kind": "number", "spec": base | {"filters": restricted_filter}}
    ).json()
    as_omar_plain = org.call["Omar"]("POST", "dashboards/preview/", {"kind": "number", "spec": base}).json()
    as_sara_filtered = org.call["Sara"](
        "POST", "dashboards/preview/", {"kind": "number", "spec": base | {"filters": restricted_filter}}
    ).json()

    assert as_omar_filtered["ignored"] == [f"customproperty_{org.salary.id}__gte"]
    assert as_omar_filtered["total"] == as_omar_plain["total"]
    assert as_omar_filtered["total"]["values"] == [3]
    assert as_sara_filtered["ignored"] == []
    assert as_sara_filtered["total"]["values"] == [1]

    # Measure on restricted field vs made-up UUID: identical error body (ignoring computed_at).
    made_up = uuid.uuid4()
    restricted_measure = org.call["Omar"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "number",
            "spec": {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{org.salary.id}"}]},
        },
    ).json()
    fake_measure = org.call["Omar"](
        "POST",
        "dashboards/preview/",
        {
            "kind": "number",
            "spec": {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{made_up}"}]},
        },
    ).json()
    assert restricted_measure["error"] == {
        "code": "field_unavailable",
        "message": "A field this card uses is not available. Choose another field.",
    }
    assert {k: v for k, v in restricted_measure.items() if k != "computed_at"} == {
        k: v for k, v in fake_measure.items() if k != "computed_at"
    }


def test_scope_notice_never_depends_on_hidden_project_data(org):
    """scope_notice is equal when the hidden project has 0 items and when it has 100 items."""
    spec_all = {"source": "work_items", "measures": [{"fn": "count"}]}
    spec_pinned_a = spec_all | {"filters": {"project_id": str(org.proj_a.id)}}
    spec_mixed = spec_all | {"filters": {"project_id__in": f"{org.proj_a.id},{org.proj_b.id}"}}

    Issue.all_objects.filter(project=org.proj_b).delete()
    with_zero = [
        org.call["Omar"]("POST", "dashboards/preview/", {"kind": "number", "spec": s}).json()["scope_notice"]
        for s in (spec_all, spec_pinned_a, spec_mixed)
    ]

    Issue.objects.bulk_create(
        Issue(name=f"Hidden {n}", project=org.proj_b, workspace=org.proj_b.workspace, state=org.state_b)
        for n in range(100)
    )
    with_hundred = [
        org.call["Omar"]("POST", "dashboards/preview/", {"kind": "number", "spec": s}).json()["scope_notice"]
        for s in (spec_all, spec_pinned_a, spec_mixed)
    ]

    assert with_zero == with_hundred == [True, False, True]


def test_saved_card_data_combines_all_three_filter_trees_and_hides_private_dashboards(org):
    """POST /dashboards/{id}/cards/{card}/data/ applies dashboard + card + visit filters, returns 200 Result,
    and returns the single 404 body for dashboards the caller cannot see."""
    made = org.call["Sara"](
        "POST", "dashboards/", {"name": {"en": "Work", "ar": "العمل"}, "starter": "work_items"}
    ).json()
    board_id = made["id"]
    assert (
        org.call["Sara"](
            "PATCH", f"dashboards/{board_id}/", {"filters": {"project_id": str(org.proj_a.id)}}
        ).status_code
        == 200
    )

    # All three starter cards compute cleanly with 200 and no error.
    for card in made["cards"]:
        ans = org.call["Sara"]("POST", f"dashboards/{board_id}/cards/{card['id']}/data/", {"filters": {}})
        assert ans.status_code == 200
        body = ans.json()
        assert body["error"] is None, card["title"]
        assert body["scope_notice"] is False

    # Card filter (priority=high) + visit filter (score>=20) -> only the single item with score 30 matches.
    card_resp = org.call["Sara"](
        "POST",
        f"dashboards/{board_id}/cards/",
        {
            "kind": "number",
            "title": "High big",
            "spec": {
                "source": "work_items",
                "measures": [{"fn": "sum", "key": f"customproperty_{org.score.id}"}],
                "filters": {"priority": "high"},
            },
            "layout": {"x": 0, "y": 6, "w": 4, "h": 2},
        },
    ).json()
    res = org.call["Sara"](
        "POST",
        f"dashboards/{board_id}/cards/{card_resp['id']}/data/",
        {"filters": {f"customproperty_{org.score.id}__gte": "20"}},
    )
    assert res.status_code == 200
    assert res.json()["total"]["values"] == ["30"]
    assert res.json()["total"]["count"] == 1

    # Stranger gets the exact same 404 body for a private dashboard as for a non-existent one.
    there = org.call["Dana"]("POST", f"dashboards/{board_id}/cards/{card_resp['id']}/data/", {"filters": {}})
    nowhere = org.call["Dana"]("POST", f"dashboards/{uuid.uuid4()}/cards/{card_resp['id']}/data/", {"filters": {}})
    assert (there.status_code, there.content) == (nowhere.status_code, nowhere.content)
    assert refusal(there) == (404, "not_found")

    # Preview stores nothing.
    before_cards = Card.objects.count()
    preview = org.call["Sara"](
        "POST",
        "dashboards/preview/",
        {"kind": "number", "spec": {"source": "work_items", "measures": [{"fn": "count"}]}, "filters": {}},
    )
    assert preview.status_code == 200
    assert preview.json()["total"]["values"] == [3]
    assert Card.objects.count() == before_cards
