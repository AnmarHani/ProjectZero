# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811

"""Access tokens that are limited to some places: what they show, and that a call through one leaves everything else of
its person as it was."""

import json
import uuid
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest
from django.test import Client

from projectzero.core import by_token, notify
from projectzero.items.field_models import Field, Value
from projectzero.org import access, changes, departments, projector
from projectzero.org.models import ProjectPlace
from projectzero.tests.desk import ask_approval, desk, go_on_leave, person, refusal, staff, step  # noqa: F401
from projectzero.tests.give import give, lend
from projectzero.tests.office import make_project, office  # noqa: F401
from projectzero.tests.tokens import EVERYTHING, program, token, with_secret
from plane.db.models import Issue, IssueRelation, Notification, Page, ProjectMember, ProjectPage

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access", "security")]


def only(project):
    return [{"project": str(project.id)}]


@pytest.fixture
def town(office):
    """Vera works in Website and in Finance, with one item in each and a relation between them. The token is for
    Website."""
    give(office.vera, "editor", {"project": office.web.id})
    office.banner, office.salaries = (
        Issue.objects.create(project=project, name=name, state=project.states["unstarted"])
        for project, name in ((office.web, "Banner"), (office.finance, "Salaries"))
    )
    IssueRelation.objects.create(
        issue=office.banner, related_issue=office.salaries, relation_type="blocked_by", project=office.web
    )
    for project in (office.web, office.finance):
        page = Page.objects.create(workspace=office.workspace, name=f"Doc of {project.name}", owned_by=office.vera)
        ProjectPage.objects.create(workspace=office.workspace, project=project, page=page)
    office.call = program(office.vera, places=only(office.web))
    return office


def of(project, rest="work-items/"):
    return f"projects/{project.id}/{rest}"


def test_other_projects_do_not_exist_for_it(town):
    assert town.call("GET", of(town.web)).json()["results"][0]["name"] == "Banner"
    nowhere = town.call("GET", of(town.finance).replace(str(town.finance.id), str(uuid.uuid4())))
    assert nowhere.status_code == 404
    for rest in ("work-items/", f"work-items/{town.salaries.id}/", "members/", "states/", "docs/", "labels/", ""):
        closed = town.call("GET", of(town.finance, rest))
        assert (closed.status_code, closed.content) == (404, nowhere.content), rest
    assert town.call("GET", f"work-items/WEB-{town.banner.sequence_id}/").status_code == 200
    assert town.call("GET", f"work-items/FIN-{town.salaries.sequence_id}/").status_code == 404
    # Without the limit the same person reads it.
    assert program(town.vera)("GET", of(town.finance)).status_code == 200


def test_lists_and_links_leave_out_what_lies_outside(town):
    everywhere = [
        town.call("GET", "tree/"),
        town.call("GET", "docs/"),
        town.call("GET", of(town.web, "work-items/?expand=issue_relation,issue_related")),
        town.call("GET", of(town.web, f"work-items/{town.banner.id}/relations/")),
        town.call("POST", "work-items/values/read/", {"ids": [str(town.banner.id), str(town.salaries.id)]}),
        town.call("POST", "work-items/effort/read/", {"ids": [str(town.banner.id), str(town.salaries.id)]}),
    ]
    assert [answer.status_code for answer in everywhere] == [200] * 6
    text = "".join(answer.content.decode() for answer in everywhere)
    assert "Website relaunch" in text and "Doc of Website" in text
    for outside in ("Finance", "Salaries", str(town.salaries.id), str(town.finance.id)):
        assert outside not in text
    assert "Finance" in program(town.vera)("GET", "tree/").content.decode()
    assert town.call("GET", f"work-items/{town.salaries.id}/time/").status_code == 404
    me = town.call("GET", "me/").json()["token"]
    assert me["places"] == only(town.web)


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "projects/"),
        ("GET", "work-items/"),
        ("GET", "search/?search=Salaries&workspace_search=true"),
        ("GET", "me/requests/"),
        ("GET", "dashboards/"),
        ("GET", "people/away/"),
        ("GET", "me/notifications/"),
        ("GET", "templates/"),
        ("POST", "automation/flows/"),
        ("POST", "template-schedules/"),
        ("GET", "time/week/"),
        ("GET", "audit/"),
    ],
)
def test_what_reaches_beyond_places_is_closed(town, method, path):
    assert refusal(town.call(method, path, {} if method == "POST" else None)) == (403, "closed_to_limited")


def test_a_search_in_a_project_that_can_reach_further_is_closed(town):
    path = of(town.web, "work-items/search/?search=Salaries&workspace_search=true")
    assert refusal(town.call("GET", path)) == (403, "closed_to_limited")


def test_nothing_outside_can_be_named_in_a_change(town):
    path = of(town.web, f"work-items/{town.banner.id}/")
    IssueRelation.objects.all().delete()
    town.call("POST", path + "relations/", {"relation_type": "blocking", "issues": [str(town.salaries.id)]})
    town.call("POST", path + "sub-items/", {"sub_issue_ids": [str(town.salaries.id)]})
    town.call("PATCH", path, {"parent_id": str(town.salaries.id)})
    assert not IssueRelation.objects.exists()
    town.banner.refresh_from_db(), town.salaries.refresh_from_db()
    assert (town.banner.parent_id, town.salaries.parent_id) == (None, None)
    assert town.call("PATCH", f"work-items/{town.salaries.id}/effort/", {"minutes": 5}).status_code == 405
    assert town.call("PUT", f"work-items/{town.salaries.id}/effort/", {"minutes": 5}).status_code == 404


def test_a_department_is_everything_in_it_now(town, make_user):
    with changes.change(town.workspace.owner, "test") as ch:
        sales = departments.create(ch, code="SA", name_en="Sales", name_ar="المبيعات")
    give(town.vera, "manager", {"department": sales.id})
    fair = make_project(town.workspace, "Fair", "FAIR")
    call = program(town.vera, places=[{"department": str(sales.id)}])
    assert call("GET", of(fair)).status_code == 404
    with changes.automatic():
        ProjectPlace.objects.update_or_create(project=fair, defaults={"department": sales})
    projector.project([town.vera.id])
    assert call("GET", of(fair)).status_code == 200
    assert call("GET", of(town.web)).status_code == 404


def test_the_limit_never_gives_what_the_person_lost(town):
    made, text = token(town.vera, places=only(town.finance))
    ProjectMember.objects.filter(member=town.vera, project=town.finance).update(is_active=False)
    assert with_secret(text)("GET", of(town.finance)).status_code == 404


def test_only_the_answer_is_limited(town):
    """Memberships, notices and the rights of everybody else follow from everything that a person has."""
    used = by_token.Used(uuid.uuid4(), "Nightly", town.vera.id, EVERYTHING, tuple(only(town.web)))
    finance = {"project": town.finance.id}
    before = list(ProjectMember.objects.order_by("id").values())
    with by_token.use(used):
        assert not access.can(town.vera.id, "project.read", finance)
        assert not access.can_open(town.vera.id, town.salaries.id)
        projector.project([town.vera.id, town.sara.id])
        with changes.change(town.vera, "test"):
            assert access.can(town.vera.id, "project.read", finance)
        notify.send(
            next(kind for kind, about in notify.KINDS.items() if about.about_item),
            [town.vera.id],
            item_id=town.salaries.id,
            title_key="tokens.made_title",
            text_key="tokens.made_text",
            params={"name": "x"},
        )
        assert not access.can(town.vera.id, "project.read", finance)
    assert list(ProjectMember.objects.order_by("id").values()) == before
    assert Notification.objects.filter(receiver=town.vera, project=town.finance).count() == 1


def test_a_change_through_it_leaves_all_memberships(town):
    before = list(ProjectMember.objects.order_by("id").values("project", "member", "role", "is_active"))
    path = of(town.web, "work-items/")
    made = town.call("POST", path, {"name": "New", "assignee_ids": [str(town.lina.id)]})
    assert made.status_code == 201, made.content
    assert town.call("PATCH", f"{path}{made.json()['id']}/", {"name": "Newer"}).status_code < 300
    assert town.call("POST", f"{path}{made.json()['id']}/comments/", {"comment_html": "<p>Hi</p>"}).status_code == 201
    assert list(ProjectMember.objects.order_by("id").values("project", "member", "role", "is_active")) == before


@pytest.mark.parametrize("limited", [False, True])
def test_emergency_access_gives_a_token_nothing(town, limited):
    lend(town.sara, town.salaries.id)
    client = Client()
    client.force_login(town.sara)
    item = f"projects/{town.web.id}/issues/{town.banner.id}/issue-relation/"
    assert str(town.salaries.id) in client.get(f"/api/workspaces/northwind/{item}").content.decode()
    call = program(town.sara, places=only(town.web) if limited else None)
    answer = call("GET", of(town.web, f"work-items/{town.banner.id}/relations/"))
    assert answer.status_code == 200 and str(town.salaries.id) not in answer.content.decode()


@pytest.fixture
def linked(workspace, desk, staff):
    """Sara sent a request that Lina decides about, and Huda stands in for Lina. All three work in Website, where the
    field of one item names the request."""
    web = make_project(workspace, "Website", "WEB")
    people = {"requester": desk.sara, "approver": staff["Lina"], "stand_in": staff["Huda"]}
    for user in people.values():
        give(user, "editor", {"project": web.id})
    request = ask_approval(desk, step("one", person(staff["Lina"])))
    go_on_leave(staff["Lina"], staff["Huda"])
    banner, empty = (
        Issue.objects.create(project=web, name=name, state=web.states["unstarted"]) for name in ("Banner", "Flyer")
    )
    field = Field.objects.create(scope_type="project", project=web, type="relation", name_en="Asked for in")
    Value.objects.create(field=field, issue=banner, value_item=request.issue)
    return SimpleNamespace(web=web, people=people, request=request, banner=banner, empty=empty, field=str(field.id))


@pytest.mark.feature("requests", "custom_fields")
@pytest.mark.parametrize("who", ["requester", "approver", "stand_in"])
def test_a_relation_shows_no_request_that_the_token_is_not_for(linked, who):
    user, id, path = linked.people[who], str(linked.request.pk), of(linked.web)

    def through(call):
        """What the value shows, what the filter finds, and what comes of linking it once more."""
        read = call("POST", "work-items/values/read/", {"ids": [str(linked.banner.id)]}).json()["values"]
        filters = json.dumps({f"customproperty_{linked.field}__in": id})
        found = call("GET", f"{path}?{urlencode({'filters': filters})}").json()["results"]
        linking = call("PUT", f"work-items/{linked.empty.id}/values/", {linked.field: id})
        Value.objects.filter(issue=linked.empty).delete()
        return read[str(linked.banner.id)][linked.field], [row["name"] for row in found], linking

    shown, found, linking = through(program(user, {"work": "write", "requests": "read"}))
    assert (shown["id"], shown["name"], found) == (id, linked.request.issue.name, ["Banner"])
    assert linking.status_code == 200, linking.content
    for call in (program(user, {"work": "write"}), program(user, places=only(linked.web))):
        shown, found, linking = through(call)
        assert (shown, found) == ({"private": True}, [])
        assert linking.status_code == 422
        unknown = call("PUT", f"work-items/{linked.empty.id}/values/", {linked.field: str(uuid.uuid4())})
        assert linking.content == unknown.content
