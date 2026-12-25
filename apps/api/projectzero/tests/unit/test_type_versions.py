# SPDX-License-Identifier: AGPL-3.0-only

import copy

import pytest
from django.db import IntegrityError, transaction

from projectzero.core.audit_models import AuditEntry
from projectzero.org import changes, departments, teams
from projectzero.org.models import Grant
from projectzero.req import types
from projectzero.req.models import RequestType, TypeVersion
from projectzero.tests.give import EVERYONE, give
from projectzero.tests.desk import set_people

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("request_types")]

ICON = {"in_use": "emoji", "emoji": {"value": "128187"}}


def both(en, ar=""):
    return {"en": en, "ar": ar}


DRAFT = {
    "form": {
        "sections": [
            {
                "key": "s",
                "title": both("Laptop", "حاسوب"),
                "questions": [
                    {
                        "key": "q",
                        "field_id": None,
                        "type": "dropdown",
                        "label": both("Screen", "الشاشة"),
                        "help": both(""),
                        "required": True,
                        "options": [
                            {"key": "o1", "id": None, "label": both("13 inch")},
                            {"key": "o2", "id": None, "label": both("15 inch")},
                        ],
                    }
                ],
            }
        ]
    },
    "chain": {"steps": []},
}


@pytest.fixture
def manager(workspace):
    return workspace.owner


@pytest.fixture
def it(manager):
    with changes.change(manager) as ch:
        return departments.create(ch, code="IT", name_en="IT")


@pytest.fixture
def omar(make_user, it):
    omar = make_user("omar@example.com")
    give(omar, "resolver", {"department": it.id})
    return omar


def person(user):
    return {"kind": "person", "id": user.id}


@pytest.fixture
def laptop(manager, it, omar):
    """Published once."""
    with changes.change(manager) as ch:
        laptop = types.create(ch, it, both("New laptop"), ICON)
        types.save_draft(ch, laptop, DRAFT)
        set_people(ch, laptop, requesters=[EVERYONE], resolvers=[person(omar)])
        types.publish(ch, laptop)
    return RequestType.objects.get()


def test_a_published_version_stays_as_it_was(laptop, manager):
    first = copy.deepcopy(types.definition(laptop))
    assert first == {**laptop.draft, "targets": None}
    question = first["form"]["sections"][0]["questions"][0]
    assert question["label"] == both("Screen", "الشاشة")
    assert question["field_id"] and all(option["id"] for option in question["options"])

    draft = copy.deepcopy(laptop.draft)
    asked = draft["form"]["sections"][0]["questions"][0]
    asked["label"], asked["options"] = both("Size"), asked["options"][1:]
    with changes.change(manager) as ch:
        types.save_draft(ch, laptop, draft)
    laptop.refresh_from_db()
    assert types.definition(laptop) == first
    assert types.has_unpublished_changes(laptop)

    with changes.change(manager) as ch:
        types.publish(ch, laptop)
    assert [(version.number, version.published_by) for version in laptop.versions.order_by("number")] == [
        (1, manager.id),
        (2, manager.id),
    ]
    assert laptop.versions.get(number=1).definition == first
    assert RequestType.objects.get().current_version.definition == {**draft, "targets": None}


def test_g5_and_the_database_keeps_it(laptop):
    version = TypeVersion.objects.filter(type=laptop)
    for write in (lambda: version.update(number=5), lambda: version._raw_delete("default")):
        with pytest.raises(IntegrityError, match="Guard G5"), transaction.atomic():
            write()
    for values in ({"state": "draft"}, {"current_version": None}):
        with pytest.raises(IntegrityError, match="pz_req_type_draft_until_published"), transaction.atomic():
            RequestType.objects.update(**values)
    with pytest.raises(IntegrityError, match="pz_req_type_version_once"), transaction.atomic():
        TypeVersion.objects.create(type=laptop, number=1, definition={}, published_by=laptop.id)


@pytest.mark.feature("portal")
def test_who_can_send_it(laptop, manager, it, omar, make_user):
    sara, lina = make_user("sara@example.com"), make_user("lina@example.com")
    with changes.change(manager) as ch:
        team = teams.create(ch, name_en="Design")
        teams.add_member(ch, team, sara)
        departments.join(ch, it, lina)  # the system holds nothing, so it may not give what membership gives

    def can(person):
        return list(types.submittable_by(person.id)) == [laptop]

    assert [can(sara), can(lina), can(omar)] == [True, True, True]
    for entries, expected in {
        (("team", team.id),): [True, False, False],
        (("department", it.id),): [False, True, False],
        (("person", omar.id), ("team", team.id)): [True, False, True],
        (): [False, False, False],
    }.items():
        with changes.change(manager) as ch:
            set_people(ch, laptop, requesters=[{"kind": kind, "id": id} for kind, id in entries])
        assert [can(sara), can(lina), can(omar)] == expected

    with changes.change(manager, "test") as ch:  # it is one of everyone, so it gives itself the role
        set_people(ch, laptop, requesters=[EVERYONE])
        types.retire(ch, laptop)
        types.create(ch, it, both("Draft"), ICON)
    assert not types.submittable_by(sara.id).exists()


@pytest.mark.feature("request_types")
def test_resolvers_hold_the_role_on_the_type_or_above(laptop, manager, it, omar, make_user):
    """Omar resolves for the whole department. A role on one type is enough for that type, and nothing on the next."""
    on_the_type, gone, elsewhere = (make_user(f"{name}@example.com") for name in ("on.the.type", "gone", "elsewhere"))
    give(on_the_type, "resolver", {"type": laptop.id})
    give(gone, "resolver", {"type": laptop.id})
    with changes.change(manager) as ch:
        other = types.create(ch, it, both("Other"), ICON)
    give(elsewhere, "resolver", {"type": other.id})
    assert types.resolvers(laptop) == {omar.id, on_the_type.id, gone.id}
    assert types.resolvers(other) == {omar.id, elsewhere.id}
    gone.is_active = False
    gone.save()
    assert types.resolvers(laptop) == {omar.id, on_the_type.id}


def test_deleting_one_takes_back_its_own_roles_and_no_others(laptop, manager, it, omar):
    with changes.change(manager) as ch:
        other = types.create(ch, it, both("Other"), ICON)
        set_people(ch, other, resolvers=[person(omar)])
        place = {"type": str(other.id)}
        types.delete(ch, other)
    revoked = AuditEntry.objects.filter(action="grant.revoked").values_list("after", "before")
    assert [before["place"] for after, before in revoked] == [place]
    assert {grant.role.key for grant in Grant.objects.filter(type=laptop.id, revoked_at=None)} == {
        "requester",
        "resolver",
    }
