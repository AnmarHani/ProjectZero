# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811 (imported pytest fixtures)

"""No service account has more than whoever gave it, in whatever way somebody tries."""

import pytest

from projectzero.core.errors import Refused
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import access, audience, changes, departments, grants, roles
from projectzero.org.access import machines
from projectzero.org.models import Grant, ProjectPlace, Role
from projectzero.tests import service_accounts
from projectzero.tests.desk import caller, person, refusal
from projectzero.tests.give import EVERYONE, ORG, give
from projectzero.tests.office import office  # noqa: F401
from projectzero.tests.tokens import program
from plane.db.models import Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

ALL = "service-accounts/"
UNKNOWN = "11111111-1111-4111-8111-111111111111"
SEES_TO_THEM = ["org.service_accounts.manage"]


@pytest.fixture
def boss(office, make_user):
    """An org admin who manages Website and has nothing to do with Finance."""
    user = make_user("nadia@office.example.com", display_name="Nadia")
    give(user, "admin", ORG)
    give(user, "manager", {"project": office.web.id})
    return user


@pytest.fixture
def shop(boss):
    return service_accounts.make(boss)


def place(project):
    return {"project": str(project.id)}


def give_role(by, account, role, where, more=()):
    role = roles.builtin(role) if isinstance(role, str) else role
    body = {"place": where, "role": str(role.id), "audience": [person(account), *more]}
    return caller(by)("POST", "grants/", body)


def new_role(*permissions, name="Own"):
    with changes.automatic():
        return Role.objects.create(name_en=name, permissions=list(permissions), tier=15)


def too_much(answer, account):
    """Refused with the name of the account."""
    assert refusal(answer) == (403, "service_account_gains_too_much"), answer.content
    details = answer.json()["details"]
    return (details["account"], details["name"]) == (str(account.id), "Shop")


# When a role is given


def test_what_somebody_has_they_may_give(office, boss, shop):
    answer = give_role(boss, shop, "editor", place(office.web))
    assert answer.status_code == 201, answer.content
    [entry] = answer.json()["audience"]
    assert (entry["label"], entry["service_account"]) == ("Shop", True)
    [row] = caller(boss)("GET", f"{ALL}{shop.id}/").json()["access"]
    assert row == {
        "id": answer.json()["id"],
        "role": answer.json()["role"],
        "place": {"kind": "project", "id": str(office.web.id), "label": "Website relaunch"},
        "can_change": True,
        "by": {"id": str(boss.id), "display_name": "Nadia"},
        "since": row["since"],
    }
    path = f"grants/{row['id']}/"
    assert caller(boss)("PATCH", path, {"role": str(roles.builtin("reader").id)}).status_code == 200
    [row] = caller(boss)("GET", f"{ALL}{shop.id}/").json()["access"]
    assert caller(boss)("DELETE", f"grants/{row['id']}/").status_code == 204
    assert caller(boss)("GET", f"{ALL}{shop.id}/").json()["access"] == []


def test_an_admin_gives_no_role_where_they_have_none(office, boss, shop):
    """To a person they may, because they decide about access everywhere."""
    assert too_much(give_role(boss, shop, "reader", place(office.finance)), shop)
    assert give_role(boss, office.sara, "reader", place(office.finance)).status_code == 201
    assert too_much(give_role(boss, shop, "reader", ORG), shop)
    assert not Grant.objects.filter(audience__entries__user=shop).exists()


def test_nor_a_place_whose_name_they_do_not_know(office, boss, shop, make_user):
    """The role was given by somebody who has it there."""
    vera = office.vera
    give(vera, SEES_TO_THEM, ORG)
    give(vera, "manager", place(office.finance))
    assert give_role(vera, shop, "editor", place(office.finance)).status_code == 201
    [row] = caller(boss)("GET", f"{ALL}{shop.id}/").json()["access"]
    assert (row["place"]["label"], row["can_change"]) == (None, True)
    assert too_much(caller(boss)("PATCH", f"grants/{row['id']}/", {"role": str(roles.builtin("reader").id)}), shop)
    assert caller(boss)("DELETE", f"grants/{row['id']}/").status_code == 204, "less is always possible"


def test_never_what_runs_the_organization(office, boss, shop):
    """Not even one permission of it, and not by the Owner."""
    give(boss, "owner", ORG)
    for role in (new_role("org.audit.read"), new_role("org.emergency.use", "project.read", name="Other")):
        answer = give_role(boss, shop, role, ORG)
        assert refusal(answer) == (403, "service_account_no_admin")
        assert answer.json()["details"] == {"account": str(shop.id), "name": "Shop"}
    assert give_role(boss, shop, "admin", ORG).status_code == 403
    assert give_role(boss, shop, "owner", ORG).status_code == 403


def test_only_by_name_and_on_its_own(office, boss, shop):
    answer = give_role(boss, shop, "reader", place(office.web), [person(office.sara)])
    assert refusal(answer) == (422, "service_account_alone")
    assert refusal(give_role(boss, shop, "reader", place(office.web), [EVERYONE])) == (422, "service_account_alone")


def test_for_others_there_is_no_such_account(office, boss, shop):
    """Whoever decides about a project and sees to no service account."""
    give(office.sara, "manager", place(office.web))
    answers = []
    for id in (str(shop.id), UNKNOWN):
        body = {"place": place(office.web), "role": str(roles.builtin("reader").id)}
        answers.append(caller(office.sara)("POST", "grants/", body | {"audience": [{"kind": "person", "id": id}]}))
    assert answers[0].status_code == 422 and answers[0].json() == answers[1].json()
    given = give(shop, "reader", place(office.web))
    path = f"grants/{given.id}/"
    assert refusal(caller(office.sara)("PATCH", path, {"role": str(roles.builtin("editor").id)})) == (403, "forbidden")
    assert caller(office.sara)("DELETE", path).status_code == 204, "but it may lose its role where they decide"


def test_never_by_token(office, boss, shop):
    call = program(boss)
    body = {"place": place(office.web), "role": str(roles.builtin("reader").id), "audience": [person(shop)]}
    assert call("POST", "grants/", body).status_code == 422
    given = give(shop, "reader", place(office.web))
    assert call("PATCH", f"grants/{given.id}/", {"role": body["role"]}).status_code == 404
    assert call("DELETE", f"grants/{given.id}/").status_code == 404


def test_the_page_offers_what_may_be_given(office, boss):
    def offered(project, query=""):
        path = f'grants/?place={{"project":"{project.id}"}}{query}'
        return {role["key"] for role in caller(boss)("GET", path).json()["roles"]}

    assert "reader" in offered(office.finance)
    assert offered(office.finance, "&for=service_account") == set()
    assert {"reader", "editor", "manager"} <= offered(office.web, "&for=service_account")


# When something else gives it more


@pytest.fixture
def second(office, make_user):
    """A second admin who may do everything with roles and only reads in Website."""
    user = make_user("tariq@office.example.com", display_name="Tariq")
    give(user, "admin", ORG)
    give(user, "reader", place(office.web))
    return user


def test_a_role_that_changes_afterwards(office, boss, second, shop):
    role = new_role("project.read")
    give(boss, role, place(office.web))
    assert give_role(boss, shop, role, place(office.web)).status_code == 201
    more = {"permissions": ["project.read", "project.items.write"], "reason": "test"}
    answer = caller(second)("PATCH", f"roles/{role.id}/", more)
    assert too_much(answer, shop) and answer.json()["details"]["permissions"] == ["project.items.write"]
    role.refresh_from_db()
    assert role.permissions == ["project.read"]
    assert caller(boss)("PATCH", f"roles/{role.id}/", more).status_code == 200, "Nadia writes there herself"
    admin = {"permissions": [*more["permissions"], "org.audit.read"], "reason": "test"}
    assert refusal(caller(boss)("PATCH", f"roles/{role.id}/", admin)) == (403, "service_account_no_admin")


def test_a_paused_one_gains_nothing_meanwhile(office, boss, second, shop):
    role = new_role("project.read")
    give(shop, role, place(office.web))
    caller(boss)("POST", f"{ALL}{shop.id}/pause/")
    more = {"permissions": ["project.read", "project.items.write"], "reason": "test"}
    assert too_much(caller(second)("PATCH", f"roles/{role.id}/", more), shop)


def test_a_second_admin_with_less(office, boss, second, shop):
    given = give(shop, "reader", place(office.web))
    editor = str(roles.builtin("editor").id)
    assert too_much(caller(second)("PATCH", f"grants/{given.id}/", {"role": editor}), shop)
    assert too_much(give_role(second, shop, "editor", place(office.web)), shop)
    assert give_role(second, shop, "reader", place(office.web)).status_code == 201


def test_a_project_that_moves_under_another_department(office, boss, second, shop):
    """The account works in Sales. Whoever moves Website there gives it Website."""
    with changes.change(boss, "test") as ch:
        sales, it = (departments.create(ch, code=code, name_en=code) for code in ("SAL", "IT"))
    with changes.automatic():
        ProjectPlace.objects.create(project=office.web, department=it)
    give(boss, "manager", {"department": sales.id})
    assert give_role(boss, shop, "editor", {"department": str(sales.id)}).status_code == 201

    def move(by):
        where = {"kind": "project", "id": str(office.web.id), "department": str(sales.id), "folder": None}
        path = f"places/preview/?kind=project&id={office.web.id}&department={sales.id}&folder="
        shown = caller(by)("GET", path)
        assert shown.status_code == 200, shown.content
        assert "Shop" in {line["who"]["label"] for line in shown.json()["gain"]}, "the preview says so"
        return caller(by)("PUT", "places/", where | {"token": shown.json()["token"], "reason": "test"})

    for spot in (it, sales):
        give(second, ["dept.structure.manage"], {"department": spot.id})
    answer = move(second)
    assert too_much(answer, shop) and "project.items.write" in answer.json()["details"]["permissions"]
    assert ProjectPlace.objects.get(project=office.web).department == it
    give(boss, "manager", {"department": it.id})
    assert move(boss).status_code == 204
    assert access.can(shop.id, "project.items.write", place(office.web))


def test_a_field_that_only_some_roles_see(office, boss, shop):
    """The permission is the same and the field is not. So the role itself counts too."""
    secret = new_role("project.read", "project.items.write", name="Pay")
    field = Field.objects.create(scope_type="project", project=office.web, type="text", name_en="Salary")
    FieldRole.objects.create(field=field, role=secret, can_view=True)
    answer = give_role(boss, shop, secret, place(office.web))
    assert too_much(answer, shop) and answer.json()["details"]["permissions"] == []
    give(boss, secret, place(office.web))
    assert give_role(boss, shop, secret, place(office.web)).status_code == 201


def test_a_field_that_opens_to_other_roles(office, boss, shop):
    """Nadia manages Website and has no Pay. The account edits there."""
    give(shop, "editor", place(office.web))
    pay = new_role("project.read", name="Pay")
    field = Field.objects.create(scope_type="project", project=office.web, type="text", name_en="Salary")
    FieldRole.objects.create(field=field, role=pay, can_view=True)
    pay, manager, editor = (str(role.id) for role in (pay, roles.builtin("manager"), roles.builtin("editor")))
    call, one = caller(boss), f"fields/{field.id}/"
    for wrong in ({"view_roles": [pay, editor]}, {"edit_roles": [editor]}):
        assert too_much(call("PATCH", one, wrong), shop)
    new = {"scope": place(office.web), "type": "text", "name": {"en": "Bonus", "ar": ""}, "view_roles": [editor]}
    assert too_much(call("POST", "fields/", new), shop)
    assert [str(row.role_id) for row in FieldRole.objects.all()] == [pay], "nothing of it was saved"
    # Nobody gains by these, or she sees the field too.
    assert call("PATCH", one, {"name": {"en": "Wage", "ar": ""}, "view_roles": [pay]}).status_code == 200
    assert call("PATCH", one, {"view_roles": [pay, manager, editor]}).status_code == 200
    assert call("PATCH", one, {"view_roles": [editor]}).status_code == 200, "the account sees it already"


def test_no_token_says_who_sees_a_field(office, boss, shop):
    """Otherwise an account that manages fields opens each of them to itself."""
    give(shop, ["project.read", "project.fields.manage"], place(office.web))
    field = Field.objects.create(scope_type="project", project=office.web, type="text", name_en="Salary")
    FieldRole.objects.create(field=field, role=new_role("project.read", name="Pay"), can_view=True)
    for account in (shop, boss):
        call = program(account)
        for given in ({"view_roles": []}, {"edit_roles": []}):
            assert refusal(call("PATCH", f"fields/{field.id}/", given)) == (403, "own_access")
        new = {"scope": place(office.web), "type": "text", "name": {"en": "Bonus", "ar": ""}}
        assert refusal(call("POST", "fields/", new | {"view_roles": []})) == (403, "own_access")
        assert call("POST", "fields/", new).status_code == 201
    assert FieldRole.objects.filter(field=field, can_view=True).count() == 1


def test_a_change_by_nobody_gives_nothing(office, shop):
    """Such as a command on the server."""
    with pytest.raises(Refused) as refused, changes.change(None) as ch:
        grants.give(ch, roles.builtin("reader"), audience.make([person(shop)]), {"project": office.web.id})
    assert refused.value.code == "service_account_gains_too_much"


def test_a_new_project_is_no_gain(office, boss, shop):
    """Whoever adds a project to a department gives it to everybody who works there."""
    with changes.change(boss, "test") as ch:
        sales = departments.create(ch, code="SAL", name_en="Sales")
    give(shop, "editor", {"department": sales.id})
    give(office.sara, "maintainer", {"department": sales.id})
    with changes.change(office.sara, "test"):
        made = Project.objects.create(name="Shelf", identifier="SHELF", workspace=office.workspace, network=0)
        ProjectPlace.objects.create(project=made, department=sales)
    assert access.can(shop.id, "project.read", place(made))


# Its tokens


def test_a_token_is_for_those_who_have_what_the_account_has(office, boss, second, shop):
    give(shop, "editor", place(office.web))
    path = f"{ALL}{shop.id}/tokens/"
    body = {"name": "Backend", "areas": {"work": "read"}, "places": None, "expires_at": None}
    made = caller(boss)("POST", path, body)
    assert made.status_code == 201, made.content
    one = f"{path}{made.json()['id']}/"
    turn = {"old_secret_ends": "now", "expires_at": None}
    for method, address, wanted in (
        ("POST", path, body),
        ("PATCH", one, {"areas": {"work": "write"}}),
        ("POST", f"{one}rotate/", turn),
    ):
        answer = caller(second)(method, address, wanted)
        assert refusal(answer) == (403, "service_account_has_more"), address
        assert "project.items.write" in answer.json()["details"]["permissions"]
    assert caller(second)("DELETE", one).json() == {"goes_on": []}, "revoking is always possible"


def test_a_token_for_the_places_that_somebody_has(office, boss, second, shop):
    """The account has more elsewhere, which the token leaves out."""
    give(shop, "reader", place(office.web))
    give(shop, "editor", place(office.finance))
    path = f"{ALL}{shop.id}/tokens/"
    body = {"name": "Backend", "areas": {"work": "read"}, "places": None, "expires_at": None}
    assert refusal(caller(second)("POST", path, body)) == (403, "service_account_has_more")
    made = caller(second)("POST", path, body | {"places": [place(office.web)]})
    assert made.status_code == 201, made.content
    wider = {"places": [place(office.web), place(office.finance)]}
    one = f"{path}{made.json()['id']}/"
    assert refusal(caller(second)("PATCH", one, wider)) == (403, "service_account_has_more")


def test_what_counts_is_what_a_key_does(office, shop):
    """`held` is what a call of the account would find."""
    give(shop, "editor", place(office.web))
    assert machines.held()[shop.id] == access.whole(shop.id)
