# SPDX-License-Identifier: AGPL-3.0-only

"""Plane's list endpoints filter by custom fields, relative dates and `@me`/`@my_department`, with no oracle for
hidden fields."""

import json
import uuid
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode

import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core.models import OrgSettings
from projectzero.items import query, values
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import changes, departments, roles
from projectzero.org.models import Department
from projectzero.tests.give import give
from plane.db.models import Issue, IssueAssignee, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("views")]

W = "/api/workspaces/northwind/"


@pytest.fixture
def env(workspace, make_user):
    web = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    fin = Project.objects.create(name="Finance", identifier="FIN", workspace=workspace, network=0)
    State.objects.create(name="Todo", project=web, group="unstarted", default=True, color="#000")
    State.objects.create(name="Todo", project=fin, group="unstarted", default=True, color="#000")

    huda = make_user("huda@example.com")
    sara = make_user("sara@example.com")
    omar = make_user("omar@example.com")
    give(huda, "manager", {"project": web.id})
    give(sara, "editor", {"project": web.id})
    give(omar, "editor", {"project": web.id})
    give(huda, "editor", {"project": fin.id})

    items = {
        "Alpha": Issue.objects.create(name="Alpha", project=web, priority="high"),
        "Bravo": Issue.objects.create(name="Bravo", project=web, priority="low"),
        "Charlie": Issue.objects.create(name="Charlie", project=web, priority="low"),
    }
    secret = Issue.objects.create(name="Payroll", project=fin, priority="high")

    open_field = Field.objects.create(scope_type="project", project=web, type="number", name_en="Score")
    secret_field = Field.objects.create(scope_type="project", project=web, type="number", name_en="Salary")
    FieldRole.objects.create(field=secret_field, role=roles.builtin("manager"), can_view=True)

    for fld, mapping in (
        (open_field, {"Alpha": "100", "Bravo": "50", "Charlie": "10"}),
        (secret_field, {"Alpha": "5000", "Bravo": "200", "Charlie": "100"}),
    ):
        q = {"field_id": str(fld.id), "type": fld.type, "required": False, "options": []}
        for name, raw in mapping.items():
            values.set(items[name].id, {str(fld.id): raw}, [q], check_required=False)

    return SimpleNamespace(
        web=web,
        fin=fin,
        huda=huda,
        sara=sara,
        omar=omar,
        items=items,
        secret=secret,
        open_field=open_field,
        secret_field=secret_field,
    )


def call(user, path, tree=None):
    client = Client(raise_request_exception=False)
    client.force_login(user)
    suffix = f"?{urlencode({'filters': json.dumps(tree)})}" if tree is not None else ""
    return client.get(f"{W}{path}{suffix}")


def names_and_total(response):
    assert response.status_code == 200, response.content
    body = response.json()
    return sorted(row["name"] for row in body["results"]), body["total_count"]


class TestNoOracleAndDroppedFields:
    def test_limited_field_cannot_be_probed_directly_in_or_or_in_not(self, env):
        path = f"projects/{env.web.id}/issues/"
        hidden = f"customproperty_{env.secret_field.id}__gte"
        bogus = f"customproperty_{uuid.uuid4()}__gte"

        # Manager sees the real filter working.
        assert names_and_total(call(env.huda, path, {hidden: "1000"})) == (["Alpha"], 1)

        # Member gets the exact same result as no filter and as a made-up field ID.
        baseline = names_and_total(call(env.sara, path))
        assert names_and_total(call(env.sara, path, {hidden: "1000"})) == baseline
        assert names_and_total(call(env.sara, path, {bogus: "1000"})) == baseline
        assert names_and_total(call(env.sara, path, {"not": {hidden: "1000"}})) == baseline
        assert names_and_total(call(env.sara, path, {"or": [{hidden: "1000"}]})) == baseline
        assert names_and_total(call(env.sara, path, {"not": {"or": [{hidden: "1000"}]}})) == baseline

        # Inside an OR with a real condition, the dropped condition (or empty group) must not widen OR to all items.
        only_high = names_and_total(call(env.sara, path, {"priority__exact": "high"}))
        assert only_high == (["Alpha"], 1)
        assert (
            names_and_total(call(env.sara, path, {"or": [{"priority__exact": "high"}, {hidden: "1000"}]})) == only_high
        )
        assert (
            names_and_total(call(env.sara, path, {"or": [{"priority__exact": "high"}, {"and": [{hidden: "1000"}]}]}))
            == only_high
        )

    def test_deleted_field_still_runs_and_is_reported_ignored(self, env):
        key = f"customproperty_{env.open_field.id}__gte"
        env.open_field.hidden_at = timezone.now()
        env.open_field.save(update_fields=["hidden_at"])

        qs, ignored = query.apply(Issue.objects.filter(project=env.web), {key: "50"}, env.sara.id, env.web.id)
        assert ignored == [key]
        assert qs.count() == 3
        assert names_and_total(call(env.sara, f"projects/{env.web.id}/issues/", {key: "50"})) == (
            ["Alpha", "Bravo", "Charlie"],
            3,
        )


class TestNestingLimitsAndDynamic:
    def test_nesting_uppercase_depth_and_100_condition_cap(self, env):
        path = f"projects/{env.web.id}/issues/"
        score = f"customproperty_{env.open_field.id}"

        nested = {
            "and": [
                {"OR": [{f"{score}__gte": "80"}, {"and": [{"priority__exact": "low"}, {f"{score}__gte": "40"}]}]},
                {"not": {f"{score}__lt": "20"}},
            ]
        }
        assert names_and_total(call(env.sara, path, nested)) == (["Alpha", "Bravo"], 2)

        # Depth 5 accepted, depth 6 refused.
        d5 = {"and": [{"or": [{"and": [{"or": [{f"{score}__gte": "50"}]}]}]}]}
        assert call(env.sara, path, d5).status_code == 200
        d6 = {"and": [d5]}
        assert call(env.sara, path, d6).status_code == 400

        # 101 conditions refused with too_many_conditions.
        too_many = {"or": [{f"{score}__gte": "1"} for _ in range(101)]}
        res = call(env.sara, path, too_many)
        assert res.status_code == 400
        assert res.json()["code"] == "too_many_conditions"

    def test_relative_created_at_in_org_timezone_and_people_tokens(self, env):
        path = f"projects/{env.web.id}/issues/"
        settings = OrgSettings.get()
        settings.timezone = "Asia/Riyadh"
        settings.save(update_fields=["timezone"])

        Issue.objects.filter(pk=env.items["Alpha"].pk).update(created_at=datetime(2025, 12, 31, 22, 30, tzinfo=UTC))
        Issue.objects.filter(pk=env.items["Bravo"].pk).update(created_at=datetime(2025, 12, 31, 18, 0, tzinfo=UTC))
        Issue.objects.filter(pk=env.items["Charlie"].pk).update(created_at=datetime(2025, 12, 30, 12, 0, tzinfo=UTC))

        with patch("projectzero.items.query.dynamic.timezone.localdate", return_value=date(2026, 1, 1)):
            assert names_and_total(call(env.sara, path, {"created_at__relative": "today"})) == (["Alpha"], 1)
            assert names_and_total(call(env.sara, path, {"created_at__relative": "yesterday"})) == (["Bravo"], 1)

        # @me and @my_department on Plane's assignee_id.
        IssueAssignee.objects.create(issue=env.items["Alpha"], assignee=env.sara, project=env.web)
        IssueAssignee.objects.create(issue=env.items["Bravo"], assignee=env.omar, project=env.web)
        assert names_and_total(call(env.sara, path, {"assignee_id__in": "@me"})) == (["Alpha"], 1)
        assert names_and_total(call(env.sara, path, {"assignee_id__in": "@my_department"})) == ([], 0)

        with changes.change(env.sara, "test") as ch:
            dept = Department.objects.create(name_en="Engineering", code="ENG")
            departments.add_member(ch, dept, env.sara)
            departments.add_member(ch, dept, env.omar)
        assert names_and_total(call(env.sara, path, {"assignee_id__in": "@my_department"})) == (["Alpha", "Bravo"], 2)

    def test_access_is_never_widened_across_projects(self, env):
        # Sara is not in Finance; filtering workspace issues by priority=high never returns Finance's item.
        res = call(env.sara, "issues/", {"priority__exact": "high"})
        assert names_and_total(res) == (["Alpha"], 1)
        # Huda is in both projects and sees both.
        assert names_and_total(call(env.huda, "issues/", {"priority__exact": "high"})) == (["Alpha", "Payroll"], 2)


@pytest.mark.feature("views")
@pytest.mark.parametrize("scope", ["issues/", "user-issues/{person}/"])
class TestWorkspaceLayouts:
    def test_board_and_calendar_keep_the_same_assignments_and_order_as_table(self, env, scope):
        person = env.sara.id
        path = scope.format(person=person)
        for item in [*env.items.values(), env.secret]:
            IssueAssignee.objects.create(issue=item, assignee_id=person, project=item.project)
        Issue.objects.filter(name__in=["Bravo", "Charlie", "Payroll"]).update(target_date="2027-03-31")
        Issue.objects.create(name="Unassigned", project=env.web, target_date="2027-03-31")

        def page(**query):
            params = {"assignees": person, "order_by": "sequence_id", **query}
            response = call(env.sara, path + "?" + urlencode(params))
            assert response.status_code == 200, response.content
            assert b"Payroll" not in response.content
            return response.json()

        def names(block):
            return [row["name"] for row in block["results"]]

        table = page()
        assert names(table) == ["Alpha", "Bravo", "Charlie"]
        assert table["total_count"] == 3
        assert names(page(no_due_date=1)) == ["Alpha"]
        board = page(group_by="priority", sub_group_by="project_id")
        assert names(board["results"]["low"]["results"][str(env.web.id)]) == ["Bravo", "Charlie"]
        assert str(env.fin.id) not in str(board["results"])
        calendar = {"group_by": "target_date", "target_date": "2027-03-01;after,2027-03-31;before", "per_page": 1}
        first = page(**calendar)
        assert first["total_count"] == 2 and first["next_page_results"]
        assert list(first["results"]) == ["2027-03-31"]
        assert names(first["results"]["2027-03-31"]) == ["Bravo"]
        last = page(**calendar, cursor=first["next_cursor"])
        assert names(last["results"]["2027-03-31"]) == ["Charlie"]
        assert not last["next_page_results"]
        assert page(group_by="target_date", target_date="2027-04-01;after")["results"] == {}

    def test_grouped_guest_only_sees_items_they_created(self, env, scope, make_user):
        guest = make_user("reader@example.com")
        give(guest, "reader", {"project": env.web.id})
        Issue.objects.filter(pk=env.items["Bravo"].pk).update(created_by=guest)
        for item in env.items.values():
            IssueAssignee.objects.create(issue=item, assignee=guest, project=env.web)
        path = scope.format(person=guest.id)
        response = call(guest, path + "?group_by=priority")
        assert response.status_code == 200, response.content
        assert response.json()["total_count"] == 1
        assert [row["name"] for row in response.json()["results"]["low"]["results"]] == ["Bravo"]
        assert call(guest, path + "?group_by=priority&sub_group_by=priority").status_code == 400
        assert call(guest, path + "?group_by=unknown").status_code == 400
