# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811

"""What a program can do about roles: only with the area for them, never for its own account, and what it has given to
others is named when its token is revoked."""

import json

import pytest

from projectzero.org import audience, changes, departments, teams
from projectzero.org.models import Grant, Person, Role, TeamMember
from projectzero.org.roles import builtin
from projectzero.org.tokens.areas import AREAS
from projectzero.tests.desk import caller, person, refusal
from projectzero.tests.give import EVERYONE, ORG, give
from projectzero.tests.office import office  # noqa: F401
from projectzero.tests.tokens import EVERYTHING, program, token, with_secret

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access", "security")]

WHY = {"reason": "For the night"}


@pytest.fixture
def town(office):
    """Sara is an org admin and manages Website. She and Lina are in the team Night, and she is in the department Sales
    with Adam. Vera has nothing to do with either."""
    give(office.sara, "admin", ORG)
    office.own = give(office.sara, "manager", {"project": office.web.id})
    with changes.change(office.workspace.owner, "test") as ch:
        office.sales = departments.create(ch, code="SA", name_en="Sales")
        office.night = teams.create(ch, name_en="Night")
        office.day = teams.create(ch, name_en="Day")
        for user in (office.sara, office.lina):
            office.night.members.create(user=user)
        for user in (office.sara, office.adam):
            departments.join(ch, office.sales, user)
    office.call = program(office.sara)
    return office


def at(project):
    return {"project": str(project.id)}


def grant(call, place, entries, role="editor", **more):
    return call("POST", "grants/", {"place": place, "role": str(builtin(role).id), "audience": entries, **more})


def grants():
    return set(Grant.objects.filter(revoked_at=None).values_list("id", "role", "audience"))


@pytest.mark.parametrize("left_out", ["access", None])
def test_nothing_but_its_area_gives_a_role(town, left_out):
    """One token has every area but this one, and one has only this one."""
    areas = {"access": "write"} if left_out is None else {key: EVERYTHING[key] for key in AREAS if key != left_out}
    call, web, night, sales = program(town.sara, areas), town.web.id, town.night.id, town.sales.id
    vera = str(town.vera.id)
    joins = [
        ("POST", f"teams/{night}/members/", {"person": vera}),
        ("DELETE", f"teams/{night}/members/", {"person": vera}),
        ("PATCH", f"teams/{night}/members/", {"person": vera, "is_lead": True}),
        ("POST", f"departments/{sales}/members/", {"person": vera}),
        ("DELETE", f"departments/{sales}/members/", {"person": vera}),
        ("PATCH", f"people/{vera}/", {"teams": [str(night)]}),
        ("POST", f"people/{vera}/reactivate/", {}),
    ]
    gives = [
        ("POST", "roles/", {}),
        ("PATCH", f"roles/{builtin('editor').id}/", {}),
        ("GET", f"grants/?place={json.dumps(at(town.web))}", None),
        ("POST", "grants/", {}),
        ("DELETE", f"grants/{town.own.id}/", {}),
        ("POST", f"projects/{web}/members/", {"members": []}),
    ]
    before = grants()
    for method, path, body in joins if left_out is None else joins + gives:
        assert refusal(call(method, path, body)) == (403, "area_not_given"), path
    assert grants() == before and TeamMember.objects.count() == 2


@pytest.mark.parametrize("why", [{}, WHY])
@pytest.mark.parametrize("through", ["person", "team", "department", "everyone", "with somebody else"])
def test_a_token_gives_its_own_account_no_role(town, through, why):
    entries = {
        "person": [person(town.sara)],
        "team": [{"kind": "team", "id": str(town.night.id)}],
        "department": [{"kind": "department", "id": str(town.sales.id)}],
        "everyone": [EVERYONE],
        "with somebody else": [person(town.vera), person(town.sara)],
    }[through]
    before = grants()
    # Something more than the person has, and something that they have already through another role.
    for project, role in ((town.finance, "editor"), (town.web, "reader")):
        assert refusal(grant(town.call, at(project), entries, role, **why)) == (403, "own_access")
    assert grants() == before
    if why:
        assert grant(caller(town.sara), at(town.finance), entries, **why).status_code == 201


def test_a_token_gives_its_own_account_no_membership(town):
    sara = str(town.sara.id)
    refused = [
        town.call("POST", f"teams/{town.day.id}/members/", {"person": sara, **WHY}),
        town.call("PATCH", f"people/{sara}/", {"teams": [str(town.day.id)], **WHY}),
        # Whoever is somebody's manager reads more of them.
        town.call("PATCH", f"people/{town.vera.id}/", {"manager": sara, **WHY}),
    ]
    assert [refusal(answer) for answer in refused] == [(403, "own_access")] * 3
    assert not town.day.members.exists() and Person.objects.get(user=town.vera).manager_id is None


def test_a_token_changes_no_role_that_its_account_has(town):
    for_team = give([{"kind": "team", "id": town.night.id}], "reader", {"project": town.finance.id})
    role = Role.objects.get(id=give(town.sara, ["project.read"], {"project": town.finance.id}).role_id)
    before = grants()
    refused = [
        town.call("DELETE", f"grants/{town.own.id}/", WHY),
        town.call("PATCH", f"grants/{town.own.id}/", {"role": str(builtin("reader").id), **WHY}),
        town.call("DELETE", f"grants/{for_team.id}/", WHY),
        town.call("DELETE", f"teams/{town.night.id}/members/", {"person": str(town.sara.id), **WHY}),
        town.call("PATCH", f"roles/{role.id}/", {"permissions": ["project.read", "project.items.write"], **WHY}),
    ]
    assert [refusal(answer) for answer in refused] == [(403, "own_access")] * 5
    assert grants() == before and town.night.members.count() == 2
    role.refresh_from_db()
    assert role.permissions == ["project.read"]
    assert town.call("PATCH", f"roles/{role.id}/", {"name": {"en": "Reads it"}}).status_code == 200


def test_whoever_makes_a_project_with_a_token_manages_it(town):
    made = town.call("POST", "projects/", {"name": "Fair", "identifier": "FAIR", "department": None})
    assert made.status_code == 201, made.content
    assert audience.members(*Grant.objects.filter(project=made.json()["id"]).values_list("audience", flat=True)) == {
        town.sara.id
    }


@pytest.mark.feature("audit")
def test_what_it_gave_to_others_is_named_when_it_is_revoked(town):
    made, text = token(town.sara)
    call = with_secret(text)
    given = grant(call, at(town.web), [person(town.vera)])
    assert given.status_code == 201, given.content
    taken = grant(call, at(town.web), [person(town.adam)], "maintainer").json()
    assert call("DELETE", f"grants/{taken['id']}/", {}).status_code == 204
    # Sara does not work there, so its name is not told.
    hidden = grant(call, at(town.finance), [person(town.lina)]).json()
    added = call("POST", f"teams/{town.day.id}/members/", {"person": str(town.vera.id)})
    assert added.status_code < 300, added.content
    role = Role.objects.get(id=give(town.vera, ["project.read"], {"project": town.finance.id}).role_id)
    more = call("PATCH", f"roles/{role.id}/", {"permissions": ["project.read", "project.items.write"]})
    assert more.status_code == 200, more.content

    goes_on = caller(town.sara)("DELETE", f"me/tokens/{made.id}/").json()["goes_on"]
    assert sorted(goes_on, key=lambda each: (each["kind"], each["name"])) == [
        {"kind": "grant", "id": hidden["id"], "name": "Lina: Editor in a project"},
        {"kind": "grant", "id": given.json()["id"], "name": "Vera: Editor in Website relaunch"},
        {"kind": "role", "id": str(role.id), "name": "Test"},
        {"kind": "team", "id": str(town.day.id), "name": "Vera in Day"},
    ]
