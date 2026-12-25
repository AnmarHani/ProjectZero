# SPDX-License-Identifier: AGPL-3.0-only

"""Contract tests for card drill-down `POST /api/pz/dashboards/{id}/cards/{card}/items/`."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from projectzero.items import values
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import audience, changes, departments, roles
from projectzero.req import rows as req_rows
from projectzero.req import types
from projectzero.tests.desk import as_if, both, caller, person, publish, refusal, send
from projectzero.tests.give import give
from plane.db.models import Issue, IssueAssignee, IssueLabel, Label, Project, State

pytestmark = [
    pytest.mark.contract,
    pytest.mark.django_db,
    pytest.mark.feature("dashboards", "access"),
]

WORK_ITEM_KEYS = {
    "id",
    "name",
    "sequence_id",
    "project_id",
    "project_identifier",
    "state_id",
    "priority",
    "assignee_ids",
    "target_date",
}


def _set_val(issue, field, raw):
    q = {"field_id": str(field.id), "type": field.type, "required": False, "options": [], "config": field.config}
    values.set(issue.id, {str(field.id): raw}, [q], check_required=False)


def _all_drill_pages(call, board_id, card_id, *, filters=None, group=None, per_page=2):
    collected, cursor, last = [], 0, None
    while True:
        resp = call(
            "POST",
            f"dashboards/{board_id}/cards/{card_id}/items/",
            {"filters": filters or {}, "group": group, "cursor": cursor, "per_page": per_page},
        )
        assert resp.status_code == 200, resp.content
        body = resp.json()
        assert body["error"] is None
        collected.extend(body["results"])
        last = body
        if body["next_cursor"] is None:
            break
        cursor = int(body["next_cursor"])
    return collected, last


def _shared_board(call, viewers, *, filters=None):
    resp = call("POST", "dashboards/", {"name": {"en": "Shared", "ar": "مشترك"}})
    assert resp.status_code == 201, resp.content
    board_id = resp.json()["id"]
    patch_body = {"sharing": {"view": [{"kind": "person", "id": str(u.id)} for u in viewers], "edit": []}}
    if filters is not None:
        patch_body["filters"] = filters
    patched = call("PATCH", f"dashboards/{board_id}/", patch_body)
    assert patched.status_code == 200, patched.content
    return board_id


def _add_card(call, board_id, kind, spec, title="Card", y=0):
    resp = call(
        "POST",
        f"dashboards/{board_id}/cards/",
        {"kind": kind, "title": title, "spec": spec, "layout": {"x": 0, "y": y, "w": 6, "h": 3}},
    )
    assert resp.status_code == 201, resp.content
    return resp.json()["id"]


@pytest.fixture
def env(workspace, make_user):
    proj_a = Project.objects.create(name="Alpha", identifier="ALP", workspace=workspace, network=0)
    proj_b = Project.objects.create(name="Beta", identifier="BET", workspace=workspace, network=0)
    state_a = State.objects.create(name="Todo", project=proj_a, group="unstarted", default=True, color="#60646C")
    state_b = State.objects.create(name="Todo", project=proj_b, group="unstarted", default=True, color="#60646C")
    lbl_a1 = Label.objects.create(name="L1", project=proj_a, workspace=workspace, color="#111111")
    lbl_a2 = Label.objects.create(name="L2", project=proj_a, workspace=workspace, color="#222222")
    lbl_b1 = Label.objects.create(name="L1B", project=proj_b, workspace=workspace, color="#333333")

    with changes.change(workspace.owner) as ch:
        it = departments.create(ch, code="IT", name_en="IT", name_ar="تقنية المعلومات")
    it.refresh_from_db()

    mona = make_user("mona@example.com", display_name="Mona")
    omar = make_user("omar@example.com", display_name="Omar")
    sara = make_user("sara@example.com", display_name="Sara")
    dana = make_user("dana@example.com", display_name="Dana")

    give(mona, "manager", {"project": proj_a.id})
    give(mona, "manager", {"project": proj_b.id})
    give(mona, "manager", {"department": it.id})
    give(omar, "editor", {"project": proj_a.id})
    give(sara, "editor", {"project": proj_a.id})

    score = Field.objects.create(scope_type="organization", type="number", name_en="Score")
    secret = Field.objects.create(scope_type="project", project=proj_a, type="number", name_en="Secret")
    FieldRole.objects.create(field=secret, role=roles.builtin("manager"), can_view=True)

    # Work items in A and B (including multi-label and empty score rows).
    base_time = datetime(2027, 1, 10, 10, 0, tzinfo=UTC)
    for idx, (proj, state, prio, val, lbls) in enumerate(
        (
            (proj_a, state_a, "high", "10", (lbl_a1, lbl_a2)),
            (proj_a, state_a, "high", None, (lbl_a1,)),
            (proj_a, state_a, "low", "20", ()),
            (proj_b, state_b, "high", "30", (lbl_b1,)),
            (proj_b, state_b, "low", None, ()),
        )
    ):
        item = Issue.objects.create(name=f"W{idx}", project=proj, state=state, priority=prio)
        Issue.objects.filter(pk=item.pk).update(created_at=base_time + timedelta(hours=idx))
        IssueAssignee.objects.create(issue=item, assignee=omar, project=proj, workspace=workspace)
        for lbl in lbls:
            IssueLabel.objects.create(issue=item, label=lbl, project=proj, workspace=workspace)
        if val is not None:
            _set_val(item, score, val)

    # Requests in IT: laptop resolved by Omar, extra only Mona resolves.
    laptop = publish(mona, it, name=both("Laptop"), resolvers=[person(omar)])
    extra = publish(mona, it, name=both("Extra"), resolvers=[person(mona)])
    r1 = send(sara, laptop, title="R1")
    as_if(r1, opened_at=base_time, resolved_at=base_time + timedelta(hours=2))
    r2 = send(sara, laptop, title="R2")
    as_if(r2, opened_at=base_time + timedelta(hours=1), resolved_at=None)
    r3 = send(sara, extra, title="R3")
    as_if(r3, opened_at=base_time + timedelta(hours=2), resolved_at=base_time + timedelta(hours=5))

    calls = {name: caller(u) for name, u in (("Mona", mona), ("Omar", omar), ("Sara", sara), ("Dana", dana))}
    assert audience.audiences_of(mona.id) or True
    return SimpleNamespace(
        proj_a=proj_a,
        proj_b=proj_b,
        lbl_a1=lbl_a1,
        score=score,
        secret=secret,
        it=it,
        laptop=laptop,
        mona=mona,
        omar=omar,
        sara=sara,
        dana=dana,
        r1=r1,
        r2=r2,
        r3=r3,
        calls=calls,
    )


def test_drill_down_equals_card_figure_for_five_specs_and_three_personas(env):
    board_id = _shared_board(env.calls["Mona"], [env.omar, env.sara])
    score_key = f"customproperty_{env.score.id}"
    card_specs = [
        # 1. Ungrouped count
        ("ungrouped", "number", {"source": "work_items", "measures": [{"fn": "count"}]}, None, {}),
        # 2. Grouped by priority
        (
            "grouped",
            "bar",
            {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "priority"}},
            {"key": "high", "empty": False},
            {},
        ),
        # 3. Grouped by multi-value labels__id
        (
            "multi",
            "bar",
            {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "labels__id"}},
            {"key": str(env.lbl_a1.id), "empty": False},
            {},
        ),
        # 4. Empty values for first measure
        (
            "empty",
            "number",
            {"source": "work_items", "measures": [{"fn": "sum", "key": score_key}]},
            {"key": None, "empty": True},
            {},
        ),
        # 5. All three filter trees (dashboard + card + visit)
        (
            "three_trees",
            "bar",
            {
                "source": "work_items",
                "measures": [{"fn": "count"}],
                "group_by": {"key": "priority"},
                "filters": {"priority": "high"},
            },
            {"key": "high", "empty": False},
            {"project_id": str(env.proj_a.id)},
        ),
    ]
    # Apply dashboard filter tree on case 5 using a second dashboard.
    board_filtered = _shared_board(env.calls["Mona"], [env.omar, env.sara], filters={f"{score_key}__isnull": False})

    for label, kind, card_spec, group, visit_filters in card_specs:
        target_board = board_filtered if label == "three_trees" else board_id
        card_id = _add_card(env.calls["Mona"], target_board, kind, card_spec, title=label)
        for persona in ("Mona", "Omar", "Sara"):
            data_resp = env.calls[persona](
                "POST", f"dashboards/{target_board}/cards/{card_id}/data/", {"filters": visit_filters}
            )
            assert data_resp.status_code == 200
            data = data_resp.json()
            assert data["error"] is None, (label, persona, data)

            if label == "empty":
                expected = data["total"]["empty_count"]
            elif group is None:
                expected = data["total"]["count"]
            else:
                matched = [g for g in data["groups"] if g["key"] == group["key"]]
                expected = matched[0]["values"][0] if matched else 0

            rows, page = _all_drill_pages(
                env.calls[persona], target_board, card_id, filters=visit_filters, group=group, per_page=2
            )
            assert len(rows) == expected, (label, persona, expected, len(rows))
            assert page["source"] == "work_items"
            for row in rows:
                assert set(row) == WORK_ITEM_KEYS


def test_drill_down_requests_matches_rows_shape_and_persona_counts(env):
    board_id = _shared_board(env.calls["Mona"], [env.omar, env.sara])
    card_id = _add_card(
        env.calls["Mona"],
        board_id,
        "bar",
        {
            "source": "requests",
            "measures": [{"fn": "avg", "key": "time_to_resolve_hours"}],
            "group_by": {"key": "department"},
        },
        title="Req resolve",
    )
    for persona, want_all, want_empty in (("Mona", 3, 1), ("Omar", 2, 1), ("Sara", 3, 1)):
        all_rows, last = _all_drill_pages(
            env.calls[persona], board_id, card_id, group={"key": str(env.it.id), "empty": False}, per_page=2
        )
        assert len(all_rows) == want_all, persona
        assert last["source"] == "requests"
        # Compare keys directly against `projectzero.req.rows.rows`.
        sample = req_rows.rows(env.r1.__class__.objects.visible_to(env.mona.id).filter(pk=env.r1.pk), env.mona.id)[0]
        assert set(all_rows[0]) == set(sample)
        assert set(all_rows[0]["pz"]) == set(sample["pz"])

        empty_rows, _ = _all_drill_pages(
            env.calls[persona], board_id, card_id, group={"key": str(env.it.id), "empty": True}, per_page=50
        )
        assert len(empty_rows) == want_empty, persona
        assert empty_rows[0]["id"] == str(env.r2.pk)


def test_drill_down_unavailable_field_private_dashboard_and_per_page_limit(env):
    board_id = _shared_board(env.calls["Mona"], [env.omar])
    secret_card = _add_card(
        env.calls["Mona"],
        board_id,
        "number",
        {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{env.secret.id}"}]},
    )
    resp = env.calls["Omar"]("POST", f"dashboards/{board_id}/cards/{secret_card}/items/", {"filters": {}})
    assert resp.status_code == 200
    body = resp.json()
    assert body["results"] == []
    assert body["next_cursor"] is None
    assert body["error"]["code"] == "field_unavailable"

    # Request card using a published question unavailable to requester.
    price_id = next(q["field_id"] for q in types.questions_of(types.definition(env.laptop)) if q["type"] == "number")
    req_board = _shared_board(env.calls["Mona"], [env.sara])
    req_card = _add_card(
        env.calls["Mona"],
        req_board,
        "number",
        {"source": "requests", "measures": [{"fn": "sum", "key": f"customproperty_{price_id}"}]},
    )
    req_resp = env.calls["Sara"]("POST", f"dashboards/{req_board}/cards/{req_card}/items/", {})
    assert req_resp.status_code == 200
    assert req_resp.json()["results"] == []
    assert req_resp.json()["error"]["code"] == "field_unavailable"

    # per_page > 100 refused.
    too_many = env.calls["Mona"]("POST", f"dashboards/{board_id}/cards/{secret_card}/items/", {"per_page": 101})
    assert too_many.status_code == 422

    # Private dashboard returns identical 404 body for stranger vs missing ID.
    there = env.calls["Dana"]("POST", f"dashboards/{board_id}/cards/{secret_card}/items/", {})
    nowhere = env.calls["Dana"]("POST", f"dashboards/{uuid.uuid4()}/cards/{secret_card}/items/", {})
    assert (there.status_code, there.content) == (nowhere.status_code, nowhere.content)
    assert refusal(there) == (404, "not_found")


def test_logged_time_and_approval_measures_are_per_visible_item(env):
    from django.utils import timezone
    from projectzero.proj.time_models import TimeEntry
    from projectzero.req.models import Step

    def preview(reader, source, *keys):
        return env.calls[reader](
            "POST",
            "dashboards/preview/",
            {"kind": "number", "spec": {"source": source, "measures": [{"fn": "sum", "key": key} for key in keys]}},
        ).json()

    for name, minutes in [("W0", 30), ("W0", 60), ("W3", 120)]:
        TimeEntry.objects.create(
            issue=Issue.objects.get(name=name), user=env.omar, minutes=minutes, entry_date=timezone.now().date()
        )
    TimeEntry.objects.create(
        issue=Issue.objects.get(name="W0"), user=env.omar, started_at=timezone.now(), entry_date=timezone.now().date()
    )
    for reader, expected_values in [("Omar", ["1.5", "2"]), ("Mona", ["3.5", "3"])]:
        result = preview(reader, "work_items", "logged_hours", "time_entries")
        assert result["error"] is None
        assert result["total"]["values"] == expected_values

    now = timezone.now()
    for request, state, number in [
        (env.r1, Step.State.COMPLETE, 11),
        (env.r2, Step.State.ACTIVE, 12),
        (env.r3, Step.State.COMPLETE, 13),
        (env.r1, Step.State.UPCOMING, 14),
    ]:
        Step(
            request=request,
            cycle=1,
            number=number,
            rule=Step.Rule.ALL,
            state=state,
            activated_at=now - timedelta(hours=2) if state != Step.State.UPCOMING else None,
            completed_at=now if state == Step.State.COMPLETE else None,
        ).save()
    for reader, expected in [("Mona", "4"), ("Omar", "2")]:
        report = preview(reader, "requests", "approved_hours", "approval_wait_hours")
        assert report["error"] is None
        assert report["total"]["values"][0] == expected
        assert float(report["total"]["values"][1]) == pytest.approx(2, abs=0.01)
    assert preview("Dana", "requests", "approved_hours")["total"]["values"] == [None]
