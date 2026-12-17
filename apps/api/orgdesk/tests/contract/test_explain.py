# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid
from datetime import timedelta

import pytest
from django.test import Client, RequestFactory
from django.utils import timezone

from orgdesk.core.errors import not_found_response
from orgdesk.org import changes
from orgdesk.org.access.explain import explain
from orgdesk.org.models import Department, Grant, Group, ItemAccess
from orgdesk.tests.give import EVERYONE, ORG, give
from plane.db.models import Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-04.5")]


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com", display_name="Sara")


@pytest.fixture
def omar(make_user):
    return make_user("omar@example.com", display_name="Omar")


@pytest.fixture
def ask(omar):
    """Omar calls an address."""
    client = Client()
    client.force_login(omar)

    def get(path, **query):
        query = {name: json.dumps(value) if isinstance(value, dict) else str(value) for name, value in query.items()}
        return client.get(f"/api/od/{path}", query)

    return get


@pytest.fixture
def project(workspace):
    def make(name):
        made = Project.objects.create(name=name, identifier=name[:3].upper(), workspace=workspace, network=0)
        State.objects.create(name="Todo", project=made, default=True)
        return made

    return make


@pytest.fixture
def web(project):
    return {"project": str(project("Website").id)}


@pytest.fixture
def item(web):
    return Issue.objects.create(name="Secret plan", project_id=web["project"])


@pytest.fixture
def it(sara):
    """A department with Sara in it."""
    with changes.automatic():
        made = Department.objects.create(code="IT", name_en="IT")
        made.members.create(user=sara)
    return made


@pytest.fixture
def group(sara):
    """A group with Sara in it."""
    with changes.automatic():
        made = Group.objects.create(name_en="Design", name_ar="التصميم")
        made.members.create(user=sara)
    return made


def refusal(response):
    return response.status_code, response.json()["code"]


def reasons(response):
    assert response.status_code == 200
    return response.json()["reasons"]


class TestPlace:
    def test_one_reason_for_each_way_in(self, ask, omar, sara, web, it, group, make_user):
        give(omar, "project_manager", web)
        both = [{"kind": "person", "id": sara.id}, {"kind": "group", "id": group.id}]
        given = give(both, "member", web)
        with changes.automatic():
            Grant.objects.filter(id=given.id).update(created_by=omar)
        give([{"kind": "department", "id": it.id}, {"kind": "person", "id": omar.id}], "viewer", web)
        give([EVERYONE], "viewer", web)
        give(sara, "resolver", {"department": it.id})
        with changes.automatic():
            Grant.objects.filter(id=give(sara, "project_manager", web).id).update(revoked_at=timezone.now())

        shown = reasons(ask("access/explain/", person=sara.id, place=web))
        assert sorted((reason["role"]["key"], reason["via"]["kind"], reason["via"]["label"]) for reason in shown) == [
            ("member", "group", "Design"),
            ("member", "person", "Sara"),
            ("viewer", "department", "IT"),
            ("viewer", "everyone", "Everyone"),
        ]
        [direct] = [reason for reason in shown if reason["via"]["kind"] == "person"]
        assert direct == {
            "kind": "grant",
            "grant": str(given.id),
            "place": web,
            "label": "Website",
            "role": direct["role"],
            "via": {"kind": "person", "id": str(sara.id), "label": "Sara"},
            "by": {"id": str(omar.id), "display_name": "Omar"},
            "since": direct["since"],
            "until": None,
        }
        assert reasons(ask("access/explain/", person=make_user("new@example.com").id, place=web))[0]["by"] is None
        sara.is_active = False
        sara.save()
        assert reasons(ask("access/explain/", person=sara.id, place=web)) == []

    def test_the_organization_stands_for_every_place(self, ask, omar, sara, web, it, project):
        give(omar, "org_admin", ORG)
        give(sara, ["org.audit.read"], ORG)
        give(sara, "viewer", web)
        give(sara, "resolver", {"department": it.id})
        give(omar, "viewer", {"project": project("Omar's").id})
        shown = reasons(ask("access/explain/", person=sara.id, place=ORG))
        assert [(reason["place"], reason["label"]) for reason in shown] == [
            (ORG, "The whole organization"),
            (web, None),
            ({"department": str(it.id)}, "IT"),
        ], "an org admin who is not in the project is not told its name"

    def test_is_for_those_who_decide_there(self, ask, omar, sara, web, it):
        own = {"department": str(it.id)}
        give(omar, "member", web)
        give(omar, "department_manager", own)
        give(sara, "viewer", web)
        assert reasons(ask("access/explain/", person=sara.id, place=own)) == []
        refused = [
            ask("access/explain/", person=who, place=place)
            for who in (sara.id, uuid.uuid4())
            for place in (web, ORG, {"project": str(uuid.uuid4())})
        ]
        assert {response.content for response in refused} == {refused[0].content}
        assert refusal(refused[0]) == (403, "forbidden")

    def test_what_does_not_exist(self, ask, omar, sara, web, make_user):
        give(omar, "org_admin", ORG)
        bot = make_user("bot@example.com", is_bot=True)
        for who, place in ((sara.id, {"project": uuid.uuid4()}), (uuid.uuid4(), web), (bot.id, web)):
            place = {kind: str(id) for kind, id in place.items()}
            assert refusal(ask("access/explain/", person=who, place=place)) == (404, "not_found")
        for query, field in (
            ({"person": sara.id}, "place"),
            ({"place": web}, "person"),
            ({"person": sara.id, "place": {"team": "x"}}, "place"),
        ):
            response = ask("access/explain/", **query)
            assert refusal(response) == (422, "invalid")
            assert response.json()["details"]["fields"].keys() == {field}


class TestItem:
    def lend(self, item, user, by, until=timedelta(hours=24)):
        with changes.automatic():
            return ItemAccess.objects.create(
                issue=item, user=user, reason="Private words", granted_by=by, expires_at=timezone.now() + until
            )

    def test_the_project_and_emergency_access(self, ask, omar, sara, web, item, make_user):
        give(omar, "project_manager", web)
        give(sara, "viewer", web)
        give(sara, ["project.money.read"], web)
        lent = self.lend(item, sara, omar)
        self.lend(item, sara, omar, until=timedelta(seconds=-1))
        self.lend(item, make_user("lina@example.com"), omar)
        response = ask("access/explain/", person=sara.id, item=item.id)
        through_project, emergency = reasons(response)
        assert through_project["role"]["key"] == "viewer"
        assert emergency == {
            "kind": "emergency_access",
            "grant": None,
            "place": web,
            "label": "Website",
            "role": None,
            "via": None,
            "by": {"id": str(omar.id), "display_name": "Omar"},
            "since": emergency["since"],
            "until": emergency["until"],
        }
        assert emergency["until"].startswith(lent.expires_at.strftime("%Y-%m-%dT%H:%M"))
        assert "Private words" not in response.content.decode()
        assert explain(sara.id, item_id=uuid.uuid4()) == []

    @pytest.mark.fr("FR-04.8")
    def test_is_not_found_when_the_caller_cannot_open_it(self, ask, omar, sara, web, item):
        """Also for an org admin: the answer would tell who is involved."""
        give(sara, "viewer", web)
        closed = not_found_response(RequestFactory().get("/")).content

        def same():
            answers = [ask("access/explain/", person=sara.id, item=id) for id in (item.id, uuid.uuid4())]
            answers.append(ask("access/explain/", person=sara.id, item=item.id, place=web))
            return {(answer.status_code, answer.content) for answer in answers}

        assert same() == {(404, closed)}
        give(omar, "org_admin", ORG)
        assert same() == {(404, closed)}
        self.lend(item, omar, omar)
        assert len(reasons(ask("access/explain/", person=sara.id, item=item.id))) == 1

    def test_is_refused_to_a_reader_who_does_not_decide(self, ask, omar, sara, web, item):
        give(omar, "member", web)
        assert refusal(ask("access/explain/", person=sara.id, item=item.id)) == (403, "forbidden")


@pytest.mark.fr("FR-03")
class TestGroupUsage:
    @pytest.mark.fr("FR-04.13")
    def test_names_what_the_caller_may_see_and_counts_the_rest(self, ask, omar, group, web, it, project):
        give(omar, "org_admin", ORG)
        address = f"groups/{group.id}/usage/"
        assert ask(address).json() == {"uses": [], "hidden": {}}
        everybody = [{"kind": "group", "id": group.id}]
        app = {"project": str(project("App").id)}
        for role, place in (("member", web), ("viewer", app), ("project_manager", app)):
            give(everybody, role, place)
        give(everybody, "resolver", {"department": it.id})
        with changes.automatic():
            Grant.objects.filter(id=give(everybody, "viewer", web).id).update(revoked_at=timezone.now())

        answer = ask(address)
        department = {"kind": "grant", "place": {"department": str(it.id)}, "role": "Resolver", "label": "IT"}
        assert answer.json() == {"uses": [department], "hidden": {"project": 3}}
        assert "Website" not in answer.content.decode()
        give(omar, "viewer", web)
        website = {"kind": "grant", "place": web, "role": "Member", "label": "Website"}
        assert ask(address).json() == {"uses": [website, department], "hidden": {"project": 2}}

    def test_is_for_those_who_manage_groups(self, ask, omar, group):
        for id in (group.id, uuid.uuid4()):
            assert refusal(ask(f"groups/{id}/usage/")) == (403, "forbidden")
        give(omar, ["org.groups.manage"], ORG)
        assert refusal(ask(f"groups/{uuid.uuid4()}/usage/")) == (404, "not_found")

    def test_is_shown_when_a_group_in_use_cannot_be_deleted(self, ask, omar, group, web):
        give(omar, ["org.groups.manage"], ORG)
        give([{"kind": "group", "id": group.id}], "member", web)
        client = Client()
        client.force_login(omar)
        response = client.delete(f"/api/od/groups/{group.id}/")
        assert refusal(response) == (409, "group_in_use")
        assert response.json()["details"] == {"uses": [], "hidden": {"project": 1}}
