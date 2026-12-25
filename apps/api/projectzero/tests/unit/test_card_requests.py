# SPDX-License-Identifier: AGPL-3.0-only

"""Unit tests for the `requests` dashboard card source."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from projectzero.core.models import OrgSettings
from projectzero.ins import cards, sources, spec
from projectzero.items import values
from projectzero.items.field_models import Field, FieldOption, FieldRole
from projectzero.org import changes, departments, roles
from projectzero.req import types
from projectzero.req.models import Request, Status
from projectzero.tests.desk import as_if, both, draft, person, publish, question, send, step, write
from projectzero.tests.give import ORG, give, lend

pytestmark = [
    pytest.mark.unit,
    pytest.mark.django_db,
    pytest.mark.feature("dashboards", "access"),
]


def _count(viewer, filters=None, group_by=None, *, kind=None):
    card_spec = {"source": "requests", "measures": [{"fn": "count"}]}
    if filters:
        card_spec["filters"] = filters
    if group_by:
        card_spec["group_by"] = group_by
    card_kind = kind or ("bar" if group_by else "number")
    return cards.compute(card_kind, card_spec, viewer.id)


def _set_val(issue_id, field, raw, options=()):
    q = {
        "field_id": str(field.id),
        "type": field.type,
        "required": False,
        "options": [{"id": str(o.id)} for o in options],
        "config": field.config,
    }
    values.set(issue_id, {str(field.id): raw}, [q], check_required=False)


def _published_field_id(req_type, q_type):
    return next(q["field_id"] for q in types.questions_of(types.definition(req_type)) if q["type"] == q_type)


@pytest.fixture
def org(workspace, make_user):
    with changes.change(workspace.owner) as ch:
        it = departments.create(ch, code="IT", name_en="IT", name_ar="تقنية المعلومات")
        hr = departments.create(ch, code="HR", name_en="HR", name_ar="الموارد البشرية")
    it.refresh_from_db()
    hr.refresh_from_db()

    mona = make_user("mona@example.com", display_name="Mona")
    omar = make_user("omar@example.com", display_name="Omar")
    sara = make_user("sara@example.com", display_name="Sara")
    lina = make_user("lina@example.com", display_name="Lina")
    give(mona, "manager", {"department": it.id})
    give(lina, "manager", {"department": hr.id})

    laptop = publish(mona, it, name=both("Laptop", "حاسوب"), resolvers=[person(omar)])
    badge = publish(lina, hr, name=both("Badge", "بطاقة"), resolvers=[person(lina)])
    return SimpleNamespace(it=it, hr=hr, mona=mona, omar=omar, sara=sara, lina=lina, laptop=laptop, badge=badge)


def test_requests_source_matches_spec_keys():
    source = sources.get("requests")
    assert source is not None
    assert set(source.groups) == spec.GROUPS["requests"]
    assert set(source.dates) == spec.DATES["requests"]
    assert set(source.measures) == spec.MEASURES["requests"]


def test_access_one_case_per_line_of_visibility(org, make_user):
    # Users for every remaining visibility line.
    proxy = make_user("proxy@example.com", display_name="Proxy")
    approver = make_user("approver@example.com", display_name="Approver")
    viewer = make_user("viewer@example.com", display_name="Viewer")
    admin = make_user("admin@example.com", display_name="Admin")
    stranger = make_user("stranger@example.com", display_name="Stranger")
    temp_ok = make_user("tempok@example.com", display_name="TempOK")
    temp_expired = make_user("tempexp@example.com", display_name="TempExp")
    give(admin, "admin", ORG)

    # 1. Draft (in nobody's total, author included).
    own_draft = write(org.sara, org.laptop, title="Draft laptop")

    # 2. Regular open request by Sara (requester line, resolver line, manager line).
    open_req = send(org.sara, org.laptop, title="Open laptop")

    # 3. Submitted by proxy for Sara (both see via requester line).
    for_sara = as_if(send(proxy, org.laptop, title="Proxy laptop"), requester=org.sara)

    # 4. Waiting for approval (not open: visible to requester, approver, manager, viewer; NOT resolver).
    approval_type = publish(
        org.mona,
        org.it,
        name=both("VPN", "شبكة"),
        form=draft(question("text", both("Reason"), required=True), question("checkbox", both("OK"), required=True))
        | {"chain": {"steps": [step("Lead", person(approver))]}},
        resolvers=[person(org.omar)],
        viewers=[person(viewer)],
    )
    waiting = send(org.sara, approval_type, title="Waiting VPN")

    # 5. Rejected before opening (not in resolver's total).
    rejected_status = Status.objects.get(department=org.it, standard=Status.Standard.REJECTED, is_system=True)
    rejected = as_if(send(org.sara, approval_type, title="Rejected VPN"), opened_at=None, status=rejected_status)

    # 6. admins_can_read switch on when sent.
    with changes.change(org.mona, "test") as ch:
        types.update(ch, org.laptop, admins_can_read=True)
    admin_switch_req = send(org.sara, org.laptop, title="Switch on")
    with changes.change(org.mona, "test") as ch:
        types.update(ch, org.laptop, admins_can_read=False)

    # 7. shared_with_admins_at set.
    shared_req = as_if(send(org.sara, org.laptop, title="Shared"), shared_with_admins_at=timezone.now())

    # 8. Emergency access (active vs expired).
    lend(temp_ok, open_req.pk, until=timedelta(hours=1))
    lend(temp_expired, open_req.pk, until=timedelta(0))

    # Counts per persona.
    assert _count(org.sara)["total"]["count"] == 6  # all except own_draft
    assert _count(proxy)["total"]["count"] == 1  # for_sara
    assert _count(approver)["total"]["count"] == 2  # waiting, rejected
    assert _count(org.omar)["total"]["count"] == 4  # open_req, for_sara, admin_switch_req, shared_req
    assert _count(viewer)["total"]["count"] == 2  # waiting, rejected (even while un-opened)
    assert _count(org.mona)["total"]["count"] == 6  # all submitted in IT, never own_draft
    assert _count(admin)["total"]["count"] == 2  # admin_switch_req, shared_req
    assert _count(temp_ok)["total"]["count"] == 1  # open_req
    assert _count(temp_expired)["total"]["count"] == 0
    assert _count(stranger)["total"]["count"] == 0

    # Draft is absent even if filtered by id / status / requester.
    assert own_draft.submitted_at is None
    assert _count(org.sara, {"status": "draft"})["total"]["count"] == 0
    assert _count(org.mona, {"status": "draft"})["total"]["count"] == 0
    assert _count(admin, {"status": "draft"})["total"]["count"] == 0

    # Also verify deactivated requester sees nothing.
    org.sara.is_active = False
    org.sara.save(update_fields=["is_active"])
    assert _count(org.sara)["total"]["count"] == 0

    # Avoid unused warnings while documenting the fixtures.
    assert {for_sara.pk, waiting.pk, rejected.pk, admin_switch_req.pk, shared_req.pk}


def test_no_leaks_through_groups(org, make_user):
    secret_requester = make_user("secret@example.com", display_name="SecretPerson")
    send(org.sara, org.laptop, title="IT req")
    send(secret_requester, org.badge, title="HR req")

    by_dept = _count(org.omar, group_by={"key": "department"})
    assert [g["key"] for g in by_dept["groups"]] == [str(org.it.id)]
    assert "HR" not in str(by_dept)

    by_type = _count(org.omar, group_by={"key": "type"})
    assert [g["key"] for g in by_type["groups"]] == [str(org.laptop.id)]
    assert "Badge" not in str(by_type)

    by_req = _count(org.omar, group_by={"key": "requester"})
    assert [g["key"] for g in by_req["groups"]] == [str(org.sara.id)]
    assert "SecretPerson" not in str(by_req)


def test_no_leaks_through_averages_and_month_boundary_hours(org):
    other_type = publish(org.mona, org.it, name=both("Other", "آخر"), resolvers=[person(org.mona)])

    # Resolver Omar sees only laptop requests: 2h (across month change) and 4h -> avg = 3h.
    r1 = send(org.sara, org.laptop, title="Cross month")
    as_if(
        r1,
        submitted_at=datetime(2027, 1, 31, 22, 0, tzinfo=UTC),
        opened_at=datetime(2027, 1, 31, 23, 0, tzinfo=UTC),
        resolved_at=datetime(2027, 2, 1, 1, 0, tzinfo=UTC),
    )
    r2 = send(org.sara, org.laptop, title="Four hours")
    as_if(
        r2,
        submitted_at=datetime(2027, 2, 2, 8, 0, tzinfo=UTC),
        opened_at=datetime(2027, 2, 2, 10, 0, tzinfo=UTC),
        resolved_at=datetime(2027, 2, 2, 14, 0, tzinfo=UTC),
    )
    # Unresolved laptop request -> excluded from average, counted in empty_count.
    r3 = send(org.sara, org.laptop, title="Still open")
    as_if(
        r3,
        submitted_at=datetime(2027, 2, 3, 9, 0, tzinfo=UTC),
        opened_at=datetime(2027, 2, 3, 9, 30, tzinfo=UTC),
        resolved_at=None,
    )

    # Hidden type request with an extreme 1000-hour resolution time.
    hidden = send(org.sara, other_type, title="Extreme")
    as_if(
        hidden,
        submitted_at=datetime(2027, 1, 1, 0, 0, tzinfo=UTC),
        opened_at=datetime(2027, 1, 1, 0, 0, tzinfo=UTC),
        resolved_at=datetime(2027, 1, 1, 0, 0, tzinfo=UTC) + timedelta(hours=1000),
    )

    res_omar = cards.compute(
        "number",
        {"source": "requests", "measures": [{"fn": "avg", "key": "time_to_resolve_hours"}]},
        org.omar.id,
    )
    assert res_omar["error"] is None
    assert res_omar["measures"][0]["unit"] == "hours"
    assert res_omar["total"]["values"] == ["3"]
    assert res_omar["total"]["empty_count"] == 1
    assert res_omar["total"]["count"] == 3

    # Mona sees all four (2 + 4 + 1000) / 3 = 335.333333.
    res_mona = cards.compute(
        "number",
        {"source": "requests", "measures": [{"fn": "avg", "key": "time_to_resolve_hours"}]},
        org.mona.id,
    )
    assert res_mona["total"]["values"] == ["335.333333"]
    assert res_mona["total"]["empty_count"] == 1

    # time_to_open_hours: r1=1h, r2=2h, r3=0.5h -> avg = 3.5 / 3 = 1.166667.
    open_time = cards.compute(
        "number",
        {"source": "requests", "measures": [{"fn": "avg", "key": "time_to_open_hours"}]},
        org.omar.id,
    )
    assert open_time["measures"][0]["unit"] == "hours"
    assert open_time["total"]["values"] == ["1.166667"]
    assert open_time["total"]["empty_count"] == 0


def test_published_question_visibility_uses_published_names_and_hides_drafts(org, make_user):
    other_type = publish(org.mona, org.it, name=both("Phone", "هاتف"), resolvers=[person(org.mona)])
    price_id = _published_field_id(org.laptop, "number")
    screen_id = _published_field_id(org.laptop, "dropdown")
    other_price_id = _published_field_id(other_type, "number")

    orig_q = next(q for q in types.questions_of(types.definition(org.laptop)) if q["field_id"] == screen_id)
    opt_13 = orig_q["options"][0]["id"]

    # Modify the draft without publishing: rename published question, add draft option, add brand-new draft question.
    edited = types.definition(org.laptop)
    draft_sections = []
    for section in edited["form"]["sections"]:
        qs = []
        for q in section["questions"]:
            if q["field_id"] == screen_id:
                q = {
                    **q,
                    "label": both("DRAFT RENAMED SCREEN"),
                    "options": [
                        {**q["options"][0], "label": both("DRAFT OPTION NAME")},
                        *q["options"][1:],
                        {"key": "draft-17", "id": None, "label": both("DRAFT 17 INCH")},
                    ],
                }
            qs.append(q)
        draft_sections.append({**section, "questions": qs})
    draft_sections.append(
        {
            "key": "s-draft",
            "title": both("Draft section"),
            "questions": [question("number", both("SECRET DRAFT QUESTION"), key="secret_draft_q")],
        }
    )
    with changes.change(org.mona, "test") as ch:
        types.save_draft(ch, org.laptop, {"form": {"sections": draft_sections}, "chain": {"steps": []}})
    org.laptop.refresh_from_db()
    draft_q_id = next(q["field_id"] for q in org.laptop.draft["form"]["sections"][-1]["questions"])

    req = send(org.sara, org.laptop, number="1500", dropdown=opt_13)

    # Resolver sees published question with published label & published option name (never draft strings).
    by_screen = cards.compute(
        "bar",
        {
            "source": "requests",
            "measures": [{"fn": "sum", "key": f"customproperty_{price_id}"}],
            "group_by": {"key": f"customproperty_{screen_id}"},
        },
        org.omar.id,
    )
    assert by_screen["error"] is None
    assert by_screen["measures"][0]["label"] == "Price"
    assert [g["label"] for g in by_screen["groups"]] == ["13 inch"]
    assert by_screen["total"]["values"] == ["1500"]
    assert "DRAFT" not in str(by_screen)

    # Even department manager gets published names (never draft question/option names) on request cards.
    by_screen_mona = cards.compute(
        "bar",
        {"source": "requests", "measures": [{"fn": "count"}], "group_by": {"key": f"customproperty_{screen_id}"}},
        org.mona.id,
    )
    assert [g["label"] for g in by_screen_mona["groups"]] == ["13 inch"]

    # Unpublished draft question is unavailable to everyone (resolver AND manager).
    for viewer in (org.omar, org.mona, org.sara):
        res = cards.compute(
            "number",
            {"source": "requests", "measures": [{"fn": "sum", "key": f"customproperty_{draft_q_id}"}]},
            viewer.id,
        )
        assert res["error"]["code"] == "field_unavailable"

    # Requester cannot use published question, department field, or org field.
    dept_field = Field.objects.create(scope_type="department", department=org.it, type="number", name_en="Budget")
    org_field = Field.objects.create(scope_type="organization", type="number", name_en="Global")
    _set_val(req.pk, dept_field, "200")
    _set_val(req.pk, org_field, "50")
    for fld_id in (price_id, str(dept_field.id), str(org_field.id)):
        res = cards.compute(
            "number",
            {"source": "requests", "measures": [{"fn": "sum", "key": f"customproperty_{fld_id}"}]},
            org.sara.id,
        )
        assert res["error"]["code"] == "field_unavailable"

    # Resolver of laptop cannot use published question of phone (another type).
    cross = cards.compute(
        "number",
        {"source": "requests", "measures": [{"fn": "sum", "key": f"customproperty_{other_price_id}"}]},
        org.omar.id,
    )
    assert cross["error"]["code"] == "field_unavailable"

    # Resolver CAN use department field and org field, while respecting FieldRole limits.
    limited_dept = Field.objects.create(scope_type="department", department=org.it, type="number", name_en="SecretCost")
    FieldRole.objects.create(field=limited_dept, role=roles.builtin("manager"), can_view=True)
    assert cards.compute(
        "number",
        {"source": "requests", "measures": [{"fn": "sum", "key": f"customproperty_{dept_field.id}"}]},
        org.omar.id,
    )["total"]["values"] == ["200"]
    assert (
        cards.compute(
            "number",
            {"source": "requests", "measures": [{"fn": "sum", "key": f"customproperty_{limited_dept.id}"}]},
            org.omar.id,
        )["error"]["code"]
        == "field_unavailable"
    )
    assert (
        cards.compute(
            "number",
            {"source": "requests", "measures": [{"fn": "sum", "key": f"customproperty_{limited_dept.id}"}]},
            org.mona.id,
        )["error"]
        is None
    )

    # Multi-value custom labels field on department never double-counts total.
    tags = Field.objects.create(scope_type="department", department=org.it, type="labels", name_en="Tags")
    opt_a = FieldOption.objects.create(field=tags, name_en="Urgent", position=0)
    opt_b = FieldOption.objects.create(field=tags, name_en="VIP", position=1)
    _set_val(req.pk, tags, [str(opt_a.id), str(opt_b.id)], [opt_a, opt_b])
    by_tags = cards.compute(
        "bar",
        {
            "source": "requests",
            "measures": [{"fn": "sum", "key": f"customproperty_{price_id}"}],
            "group_by": {"key": f"customproperty_{tags.id}"},
        },
        org.omar.id,
    )
    assert by_tags["total"]["values"] == ["1500"]
    assert by_tags["total"]["count"] == 1
    assert {g["label"]: g["values"] for g in by_tags["groups"]} == {"Urgent": ["1500"], "VIP": ["1500"]}


def test_filters_combine_request_and_work_item_keys_and_scope_notice(org, make_user):
    org_settings = OrgSettings.get()
    org_settings.timezone = "UTC"
    org_settings.save(update_fields=["timezone"])

    price_id = _published_field_id(org.laptop, "number")
    from plane.db.models import IssueAssignee

    r1 = send(org.sara, org.laptop, title="One", number="100")
    as_if(
        r1,
        submitted_at=datetime(2027, 2, 10, 12, 0, tzinfo=UTC),
        opened_at=datetime(2027, 2, 10, 13, 0, tzinfo=UTC),
        resolved_at=datetime(2027, 2, 11, 13, 0, tzinfo=UTC),
        closed_at=datetime(2027, 2, 12, 13, 0, tzinfo=UTC),
    )
    IssueAssignee.objects.create(
        issue=r1.issue, assignee=org.omar, project=r1.issue.project, workspace=r1.issue.workspace
    )
    IssueAssignee.objects.create(
        issue=r1.issue, assignee=org.mona, project=r1.issue.project, workspace=r1.issue.workspace
    )
    r2 = send(org.sara, org.laptop, title="Two", number="500")
    as_if(r2, submitted_at=datetime(2027, 2, 15, 12, 0, tzinfo=UTC))

    # Multi-assignee grouping counts r1 in both assignees while keeping total count at 2.
    by_assignee = _count(org.mona, group_by={"key": "assignees__id"})
    assert by_assignee["total"]["count"] == 2
    assert {g["label"]: g["values"][0] for g in by_assignee["groups"]} == {"Omar": 1, "Mona": 1, "No assignee": 1}

    # Built-in status, priority, and all four request date buckets run cleanly.
    assert _count(org.mona, group_by={"key": "status"})["error"] is None
    assert _count(org.mona, group_by={"key": "priority"})["error"] is None
    for date_key in ("submitted_at", "opened_at", "resolved_at", "closed_at"):
        res = _count(org.mona, group_by={"key": date_key, "bucket": "month"}, kind="line")
        assert res["error"] is None, date_key

    filtered = _count(
        org.mona,
        filters={
            "and": [
                {"department": str(org.it.id)},
                {"status__in": "open,in_progress,waiting_for_requester"},
                {"submitted_at__range": "2027-02-01,2027-02-28"},
                {f"customproperty_{price_id}__gte": "200"},
            ]
        },
    )
    assert filtered["error"] is None
    assert filtered["total"]["count"] == 1
    assert filtered["scope_notice"] is False

    # scope_notice rules:
    # - Manager pinned to IT -> False
    assert _count(org.mona, filters={"department": str(org.it.id)})["scope_notice"] is False
    # - Manager unpinned -> True
    assert _count(org.mona)["scope_notice"] is True
    # - Manager pinned to IT + HR -> True (holds read_all only in IT)
    assert _count(org.mona, filters={"department__in": f"{org.it.id},{org.hr.id}"})["scope_notice"] is True
    # - Resolver pinned to IT -> always True
    assert _count(org.omar, filters={"department": str(org.it.id)})["scope_notice"] is True
    # - Holder of read_all on a single type only -> True
    type_reader = make_user("typereader@example.com", display_name="TypeReader")
    give(type_reader, ["dept.requests.read_all"], {"type": org.laptop.id})
    assert _count(type_reader, filters={"department": str(org.it.id)})["scope_notice"] is True

    # scope_notice does not change when HR has 0 vs 5 requests.
    assert Request.objects.visible_to(org.mona.id).filter(department=org.hr).count() == 0
    before = _count(org.mona, filters={"department__in": f"{org.it.id},{org.hr.id}"})["scope_notice"]
    for i in range(5):
        send(org.sara, org.badge, title=f"HR {i}")
    after = _count(org.mona, filters={"department__in": f"{org.it.id},{org.hr.id}"})["scope_notice"]
    assert before == after is True
