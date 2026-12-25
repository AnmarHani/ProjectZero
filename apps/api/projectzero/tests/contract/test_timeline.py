# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
# ruff: noqa: F811 (imported pytest fixtures)

from datetime import date, timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from projectzero.items.field_models import ItemType
from projectzero.items.meeting_models import Meeting
from projectzero.org.access.plane_filters import visible_activity
from projectzero.tests.desk import caller, desk, send  # noqa: F401
from projectzero.tests.give import give, take
from projectzero.tests.office import office  # noqa: F401
from plane.db.models import Issue, IssueActivity, IssueRelation, IssueType

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("timeline")]


def dates(start, end):
    def day(n):
        return date(2027, 1, n).isoformat() if n else None

    return {"start_date": day(start), "target_date": day(end)}


def task(project, name, start=1, end=3, **kwargs):
    return Issue.objects.create(project=project, name=name, **dates(start, end), **kwargs)


def post(user, action, status=200, **data):
    response = caller(user)("POST", "timeline/", {"action": action, **data})
    assert response.status_code == status, response.content
    return response.json()


def link(user, a, b, *, remove=False, **params):
    return post(user, "unlink" if remove else "link", **{"from": str(a.pk), "to": str(b.pk)}, **params)


def move(user, item, start, end, *, previous=None, preview=False, **params):
    return post(
        user,
        "preview" if preview else "move",
        id=str(item.pk),
        previous=previous or dates(1, 3),
        **dates(start, end),
        **params,
    )


def actual(item):
    item.refresh_from_db()
    return {
        key: value.isoformat() if value else None
        for key, value in (("start_date", item.start_date), ("target_date", item.target_date))
    }


def test_dates_are_persisted_and_recorded_as_the_caller(office):
    item = task(office.web, "Sort boxes", None, None)
    response = move(office.sara, item, 5, 7, previous=dates(None, None))
    assert response == {"changes": [{"id": str(item.pk), "name": item.name, **dates(5, 7)}], "cascade": None}
    assert actual(item) == dates(5, 7)
    assert item.updated_by_id == office.sara.id
    assert set(IssueActivity.objects.filter(issue=item, actor=office.sara).values_list("field", flat=True)) == {
        "start_date",
        "target_date",
    }
    move(office.sara, item, 5, 9, previous=dates(5, 7))
    assert move(office.sara, item, 6, 7, previous=dates(5, 7), status=409)["code"] == "stale"
    assert actual(item) == dates(5, 9)


@pytest.mark.parametrize(
    "bad",
    [
        {"id": "not-an-id"},
        {"previous": None},
        {"start_date": "2027-02-29"},
        {"start_date": "2027-01-10"},
        {"target_date": ["2027-01-03"]},
        {"cascade": True},
    ],
)
def test_invalid_dates_or_missing_concurrency_checks_do_not_change_the_item(office, bad):
    item = task(office.web, "Pack cartons")
    data = {"id": str(item.id), **dates(2, 4), "previous": dates(1, 3)} | bad
    post(office.sara, "move", status=422, **data)
    assert actual(item) == dates(1, 3)
    assert not IssueActivity.objects.filter(issue=item).exists()


def test_blockers_use_the_native_direction_and_refuse_duplicates_and_cycles(office):
    a, b, c = [task(office.web, name) for name in ("Prepare", "Pack", "Send")]
    user = office.sara
    edge = link(user, a, b)["edge"]
    assert edge == {"from": str(a.id), "to": str(b.id), "type": "FS", "delay": 0}
    assert IssueRelation.objects.filter(issue=b, related_issue=a, relation_type="blocked_by").exists()
    assert actual(b) == dates(1, 3)
    assert link(user, a, b, status=409)["code"] == "duplicate"
    assert link(user, b, a, status=409)["code"] == "cycle"
    assert link(user, a, a, status=409)["code"] == "cycle"
    link(user, b, c)
    assert link(user, c, a, status=409)["code"] == "cycle"
    assert post(user, "read", ids=[str(a.id)])["edges"] == [edge]
    link(user, a, b, remove=True)
    assert not IssueRelation.objects.filter(issue=b, related_issue=a).exists()
    assert IssueActivity.objects.filter(issue=a, actor=user, field="blocking", verb="deleted").exists()
    assert IssueActivity.objects.filter(issue=b, actor=user, field="blocked_by", verb="updated").exists()
    link(user, c, a)


@pytest.mark.parametrize(("kind", "start"), [("FS", 12), ("SS", 9), ("FF", 9), ("SF", 7)])
def test_preview_and_explicit_confirmation_with_all_dependency_types(office, kind, start):
    a, b = task(office.web, "Prepare"), task(office.web, "Pack", 4, 6)
    edge = link(office.sara, a, b, type=kind, delay=2)["edge"]
    assert post(office.sara, "read", ids=[str(b.id)])["edges"] == [edge]
    preview = move(office.sara, a, 7, 9, preview=True)
    assert preview["changes"] == [
        {"id": str(a.id), "name": a.name, **dates(7, 9)},
        {"id": str(b.id), "name": b.name, **dates(start, start + 2)},
    ]
    assert actual(a) == dates(1, 3)
    assert actual(b) == dates(4, 6)
    assert preview["cascade"]
    move(office.sara, a, 7, 9, cascade=preview["cascade"])
    assert actual(a) == dates(7, 9)
    assert actual(b) == dates(start, start + 2)


def test_move_only_and_resize_leave_unaffected_successors_alone(office):
    a, b = task(office.web, "Prepare"), task(office.web, "Pack", 4, 6)
    IssueRelation.objects.create(issue=b, related_issue=a, project=office.web, relation_type="blocked_by")
    assert move(office.sara, a, 2, 3, preview=True)["cascade"] is None
    assert move(office.sara, a, 2, 5, preview=True)["cascade"]
    move(office.sara, a, 2, 5)
    assert actual(a) == dates(2, 5)
    assert actual(b) == dates(4, 6)


def test_fork_join_uses_latest_constraint_and_rechecks_the_preview(office):
    root, left, right, final = [task(office.web, name) for name in ("A", "B", "C", "D")]
    user = office.sara
    link(user, root, left)
    link(user, root, right, delay=2)
    link(user, left, final)
    link(user, right, final)
    plan = move(user, root, 2, 4, preview=True)
    assert len(plan["changes"]) == 4
    assert plan["changes"][-1] == {"id": str(final.id), "name": "D", **dates(10, 12)}
    for actor, end, token in ((office.lina, 4, plan["cascade"]), (user, 5, plan["cascade"]), (user, 4, "forged")):
        assert move(actor, root, 2, end, cascade=token, status=409)["code"] == "stale"
    move(office.lina, final, 2, 4)
    assert move(user, root, 2, 4, cascade=plan["cascade"], status=409)["code"] == "stale"
    assert actual(root) == actual(left) == actual(right) == dates(1, 3)
    assert actual(final) == dates(2, 4)


def test_hidden_successor_is_anonymous_and_cannot_be_edited_or_traversed(office):
    user = office.sara
    a, b = task(office.web, "Mail"), task(office.finance, "PRIVATE payroll", 4, 6)
    grant = give(user, "editor", {"project": office.finance.id})
    link(user, a, b, type="SS", delay=5)
    preview = move(user, a, 7, 8, preview=True)
    assert preview["cascade"]
    take(grant)
    report = post(user, "read", ids=[str(a.id), str(b.id)])
    assert report == {
        "visible": [str(a.id)],
        "writable": [str(a.id)],
        "edges": [{"from": str(a.id), "to": None, "type": "FS", "delay": 0}],
    }
    now = move(user, a, 7, 8, preview=True)
    assert now["cascade"] is None and "PRIVATE" not in str(now) and str(b.id) not in str(now)
    move(user, a, 7, 8, cascade=preview["cascade"], status=409)
    move(user, b, 5, 7, status=404)
    assert link(user, a, b, status=404) == post(user, "link", status=404, **{"from": str(a.id), "to": str(uuid4())})
    link(user, a, b, remove=True, status=404)
    assert actual(a) == dates(1, 3) and actual(b) == dates(4, 6)


def test_relation_history_hides_the_number_and_id_of_a_formerly_visible_successor(office):
    a, b = task(office.web, "First"), task(office.finance, "Private")
    grant = give(office.sara, "editor", {"project": office.finance.id})
    link(office.sara, a, b)
    link(office.sara, a, b, remove=True)
    take(grant)
    entries = visible_activity(IssueActivity.objects.filter(issue=a, field="blocking"), office.sara)
    assert {entry.verb for entry in entries} == {"updated", "deleted"}
    for entry in entries:
        assert entry.old_identifier is None
        assert "FIN-" not in (entry.new_value or entry.old_value)


def test_requests_meetings_and_read_only_projects_cannot_be_moved_or_linked(office, desk):
    item = task(office.web, "Work")
    meeting = task(office.web, "Kickoff")
    now = timezone.now()
    Meeting.objects.create(issue=meeting, starts_at=now, ends_at=now + timedelta(hours=1))
    request = send(desk.sara, desk.laptop)
    give(desk.sara, "editor", {"project": office.web.id})
    report = post(desk.sara, "read", ids=[str(row.pk) for row in (item, meeting, request)])
    assert set(report["visible"]) == {str(item.pk), str(meeting.pk)}
    assert report["writable"] == [str(item.pk)]
    assert post(office.vera, "read", ids=[str(item.id)])["writable"] == []
    move(office.vera, item, 2, 4, status=403)
    move(desk.sara, meeting, 2, 4, status=403)
    move(desk.sara, request, 2, 4, status=404)
    link(desk.sara, item, meeting, status=403)
    link(desk.sara, item, request, status=404)
    assert actual(meeting) == actual(item) == dates(1, 3)


@pytest.mark.parametrize("bad", [{"type": "invalid"}, {"delay": True}, {"delay": -1}, {"delay": 3651}])
def test_rejects_invalid_links(office, bad):
    a, b = task(office.web, "A"), task(office.web, "B")
    link(office.sara, a, b, status=422, **bad)
    assert not IssueRelation.objects.filter(issue=b, related_issue=a).exists()


def test_one_day_bars_keep_missing_dates_when_pushed(office):
    a = task(office.web, "Announce", 1, None)
    b = task(office.web, "Deliver", None, 3)
    link(office.sara, a, b)
    params = dict(previous=dates(1, None))
    preview = move(office.sara, a, 5, None, preview=True, **params)
    assert preview["cascade"]
    move(office.sara, a, 5, None, cascade=preview["cascade"], **params)
    assert actual(a) == dates(5, None) and actual(b) == dates(None, 6)


def test_a_private_path_blocks_a_cycle_without_exposing_the_path(office):
    a, b = task(office.web, "Start"), task(office.web, "Finish")
    hidden = task(office.finance, "Hidden plan")
    IssueRelation.objects.create(issue=hidden, related_issue=a, project=office.finance, relation_type="blocked_by")
    IssueRelation.objects.create(issue=b, related_issue=hidden, project=office.web, relation_type="blocked_by")
    refusal = link(office.sara, b, a, status=409)
    assert refusal["code"] == "cycle"
    assert hidden.name not in str(refusal) and str(hidden.id) not in str(refusal)
    assert move(office.sara, a, 6, 7, preview=True)["cascade"] is None


def test_stale_unlink_never_removes_a_new_dependency_or_an_unrelated_link(office):
    a, b = task(office.web, "A"), task(office.web, "B")
    link(office.sara, a, b, type="FF", delay=1)
    assert link(office.sara, a, b, remove=True, type="FS", status=409)["code"] == "stale"
    assert link(office.sara, a, b, remove=True, type="FF", delay=0, status=409)["code"] == "stale"
    link(office.sara, a, b, remove=True, type="FF", delay=1)
    relation = IssueRelation.objects.create(issue=b, related_issue=a, project=office.web, relation_type="relates_to")
    link(office.sara, a, b, remove=True, status=404)
    assert IssueRelation.objects.filter(pk=relation.pk).exists()


def test_milestones_match_visible_items_and_types_that_are_switched_off_too(office):
    def milestone(project):
        kind = IssueType.objects.create(workspace=office.workspace, name=project.identifier)
        ItemType.objects.create(
            project=project, name_en=kind.name, issue_type=kind, category=ItemType.Category.TASK, is_milestone=True
        )
        return task(project, "Launch", type=kind)

    visible, hidden = milestone(office.web), milestone(office.finance)
    ordinary = task(office.web, "Plan")
    ids = [str(item.pk) for item in (visible, hidden, ordinary)]
    assert post(office.sara, "read", ids=ids)["milestones"] == [str(visible.pk)]
    IssueType.objects.filter(pk=visible.type_id).update(is_active=False)
    assert post(office.sara, "read", ids=ids)["milestones"] == [str(visible.pk)]
    IssueType.objects.filter(pk=visible.type_id).update(deleted_at=timezone.now())
    assert "milestones" not in post(office.sara, "read", ids=ids)


def test_read_batches_handle_empty_and_invalid_input(office):
    assert post(office.sara, "read", ids=[]) == {"visible": [], "writable": [], "edges": []}
    for ids in [None, "invalid", [{}], [str(uuid4())] * 1001]:
        post(office.sara, "read", ids=ids, status=422)
    post(office.sara, "delete", status=422)
