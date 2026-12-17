# SPDX-License-Identifier: AGPL-3.0-only

import copy

import pytest
from django.db import IntegrityError, transaction

from orgdesk.org import audience, changes, departments, groups
from orgdesk.req import types
from orgdesk.req.models import RequestType, TypeVersion
from orgdesk.tests.give import EVERYONE, give

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-09.5")]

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
        types.set_people(ch, laptop, requesters=[EVERYONE], resolvers=[person(omar)])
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
        with pytest.raises(IntegrityError, match="od_req_type_draft_until_published"), transaction.atomic():
            RequestType.objects.update(**values)
    with pytest.raises(IntegrityError, match="od_req_type_version_once"), transaction.atomic():
        TypeVersion.objects.create(type=laptop, number=1, definition={}, published_by=laptop.id)


@pytest.mark.fr("FR-11.1")
def test_who_can_send_it(laptop, manager, it, omar, make_user):
    sara, lina = make_user("sara@example.com"), make_user("lina@example.com")
    with changes.change(manager) as ch:
        group = groups.create(ch, name_en="Design")
        groups.add_member(ch, group, sara)
        departments.add_member(ch, it, lina)

    def can(person):
        return list(types.submittable_by(person.id)) == [laptop]

    assert [can(sara), can(lina), can(omar)] == [True, True, True]
    for entries, expected in {
        (("group", group.id),): [True, False, False],
        (("department", it.id),): [False, True, False],
        (("person", omar.id), ("group", group.id)): [True, False, True],
        (): [False, False, False],
    }.items():
        with changes.change(manager) as ch:
            types.set_people(ch, laptop, requesters=[{"kind": kind, "id": id} for kind, id in entries])
        assert [can(sara), can(lina), can(omar)] == expected

    with changes.change(manager) as ch:
        types.set_people(ch, laptop, requesters=[EVERYONE])
        types.retire(ch, laptop)
        types.create(ch, it, both("Draft"), ICON)
    assert not types.submittable_by(sara.id).exists()


@pytest.mark.fr("FR-09.6")
def test_resolvers_are_on_the_list_and_have_the_role(laptop, manager, it, omar, make_user):
    listed, gone = make_user("listed@example.com"), make_user("gone@example.com")
    for user in (gone, make_user("has.only.the.role@example.com")):
        give(user, "resolver", {"department": it.id})
    with changes.change(manager) as ch:
        types.set_people(ch, laptop, resolvers=[person(user) for user in (omar, listed, gone)])
    assert types.resolvers(laptop) == {omar.id, gone.id}
    gone.is_active = False
    gone.save()
    assert types.resolvers(laptop) == {omar.id}
    with changes.change(manager) as ch:
        types.set_people(ch, laptop, resolvers=[])
    assert (laptop.resolver_audience, types.resolvers(laptop)) == (None, set())


def test_two_types_may_share_an_audience(laptop, manager, it, omar):
    """So deleting one leaves the people of the other alone."""
    with changes.change(manager) as ch:
        other = types.create(ch, it, both("Other"), ICON)
        types.set_people(ch, other, resolvers=[person(omar)])
        assert other.resolver_audience == laptop.resolver_audience
        types.delete(ch, other)
    assert audience.members(RequestType.objects.get().resolver_audience) == {omar.id}
