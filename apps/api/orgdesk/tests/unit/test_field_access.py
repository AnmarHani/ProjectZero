# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from django.utils import timezone

from orgdesk.items import field_access
from orgdesk.items.field_models import Field, FieldRole
from orgdesk.org import access, changes, departments
from orgdesk.org.models import Role
from orgdesk.tests.desk import desk  # noqa: F401
from orgdesk.tests.give import ORG, give
from plane.db.models import Project

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-08.3")]

WRITES = ["project.read", "project.items.write"]


@pytest.fixture
def project(workspace):
    def make(code):
        return Project.objects.create(name=code, identifier=code, workspace=workspace, network=0)

    return make


@pytest.fixture
def web(project):
    return project("WEB")


@pytest.fixture
def roles():
    """Two roles that may both edit items, and one that may only read."""
    with changes.automatic():
        return {
            name: Role.objects.create(name_en=name, place_type="project", permissions=keys, tier=15)
            for name, keys in {"A": WRITES, "B": WRITES, "reader": ["project.read"]}.items()
        }


def field(view=(), edit=(), **columns):
    scope = next((kind for kind in ("project", "department") if kind in columns), "organization")
    made = Field.objects.create(scope_type=scope, type="text", name_en="x", **columns)
    for role in {*view, *edit}:
        FieldRole.objects.create(field=made, role=role, can_view=role in view, can_edit=role in edit)
    return made


def ids(*rows):
    return {str(row.id) for row in rows}


def test_the_roles_of_a_person_are_those_of_the_very_place(make_user, web, project, roles):
    sara, other = make_user("sara@example.com"), project("APP")
    give(sara, roles["A"], {"project": web.id})
    give(sara, roles["reader"], {"project": web.id})
    give(sara, roles["B"], {"project": other.id})
    assert access.roles_at(sara.id, {"project": web.id}) == {roles["A"].id, roles["reader"].id}
    assert access.roles_at(sara.id, {"project": other.id}) == {roles["B"].id}
    assert access.roles_at(sara.id, ORG) == set()


@pytest.mark.parametrize(
    "view, edit, sees, changes",
    [
        ("", "", "A B reader", "A B"),
        ("A", "", "A", "A"),
        ("", "A", "A B reader", "A"),
        ("B", "A", "A B", "A"),
        ("A", "A", "A", "A"),
        ("reader", "", "reader", ""),
    ],
)
def test_limits(make_user, web, project, roles, view, edit, sees, changes):
    """Which of three people see a field and change its values, by the roles it is limited to."""
    limited = field([roles[name] for name in view.split()], [roles[name] for name in edit.split()], project=web)
    place = {"project": web.id}
    for name, role in roles.items():
        person = make_user(f"{name}@example.com")
        give(person, role, place)
        # The right role in the wrong place.
        give(person, roles["A"], {"project": project(f"P{name}".upper()).id})
        seen = ids(limited) if name in sees.split() else set()
        assert field_access.visible_fields(person.id, place).keys() == seen, name
        assert field_access.visible_everywhere(person.id).keys() == seen, name
        assert field_access.editable_ids(person.id, place) == (ids(limited) if name in changes.split() else set()), name


def test_someone_without_a_role_sees_what_is_open_and_changes_nothing(make_user, web, roles):
    """Emergency access lets a person into one item. Whether they may open it is asked before."""
    everyones, limited, visitor = field(project=web), field([roles["A"]], project=web), make_user("v@example.com")
    place = {"project": web.id}
    assert field_access.visible_fields(visitor.id, place).keys() == ids(everyones) - ids(limited)
    assert field_access.editable_ids(visitor.id, place) == set()
    assert not field_access.may_list(visitor.id, place)


def test_what_applies_in_a_place(web, project, desk):  # noqa: F811
    everywhere, here, there = field(), field(project=web), field(project=project("APP"))
    of_it = field(department=desk.it)
    field(project=web, hidden_at=timezone.now())
    field(hidden_at=timezone.now())
    questions = Field.objects.filter(item_type=desk.laptop.item_type)
    assert ids(*field_access.fields_at({"project": web.id})) == ids(everywhere, here)
    assert ids(*field_access.fields_at({"project": there.project_id})) == ids(everywhere, there)
    assert ids(*field_access.fields_at({"department": desk.it.id})) == ids(everywhere, of_it, *questions)
    assert ids(*field_access.fields_at(ORG)) == ids(everywhere)


def test_a_department(workspace, make_user, desk):  # noqa: F811
    """Those who work on its requests know its fields. The questions are named as in the draft, so only who writes the
    draft knows them here. A member and a requester know of neither."""
    everywhere, of_it, place = field(), field(department=desk.it), {"department": desk.it.id}
    reader, member = make_user("reader@example.com"), make_user("member@example.com")
    give(reader, ["dept.requests.read_all"], place)
    with changes.change(workspace.owner) as ch:
        departments.add_member(ch, desk.it, member)
    questions = Field.objects.filter(item_type=desk.laptop.item_type)
    assert questions.count() == 6
    for person, seen in {
        desk.mona: ids(everywhere, of_it, *questions),
        desk.omar: ids(everywhere, of_it),
        reader: ids(everywhere, of_it),
    }.items():
        assert field_access.may_list(person.id, place)
        assert field_access.visible_fields(person.id, place).keys() == seen
        assert field_access.visible_everywhere(person.id).keys() == seen
        assert field_access.editable_ids(person.id, place) == set()
    for person in (member, desk.sara):
        assert not field_access.may_list(person.id, place)
        assert field_access.visible_fields(person.id, place).keys() == ids(everywhere)
        assert field_access.visible_everywhere(person.id) == {}
        assert not field_access.may_list(person.id, ORG)


def test_a_department_field_with_a_limit(make_user, desk):  # noqa: F811
    with changes.automatic():
        lead = Role.objects.create(name_en="Lead", place_type="department", permissions=["dept.requests.resolve"])
    limited, place, huda = field([lead], department=desk.it), {"department": desk.it.id}, make_user("huda@example.com")
    give(huda, lead, place)
    assert field_access.visible_fields(huda.id, place).keys() == ids(limited)
    assert str(limited.id) not in field_access.visible_fields(desk.mona.id, place)


def test_a_question_knows_its_department(desk):  # noqa: F811
    question = Field.objects.filter(item_type=desk.laptop.item_type).first()
    assert question.place == {"department": desk.it.id}
