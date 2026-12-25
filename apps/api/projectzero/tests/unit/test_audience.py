# SPDX-License-Identifier: AGPL-3.0-only

import pytest
from crum import set_current_request
from django.db import IntegrityError, transaction
from django.test import RequestFactory

from projectzero.org import audience, changes, departments, teams
from projectzero.org.models import Audience, AudienceEntry, Department, Grant, Team

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("departments")]

EVERYONE = {"kind": "everyone"}


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com")


@pytest.fixture
def omar(make_user):
    return make_user("omar@example.com")


@pytest.fixture
def approvers(sara):
    """A team with Sara in it."""
    with changes.change(sara, "test") as ch:
        team = teams.create(ch, name_en="Approvers")
        teams.add_member(ch, team, sara)
    return team


@pytest.fixture
def it(sara):
    """A department with Sara in it."""
    with changes.change(sara, "test") as ch:
        department = departments.create(ch, code="IT", name_en="IT")
        departments.join(ch, department, sara)  # she holds nothing that its default gives
    return department


def entry(thing):
    return {"kind": {Team: "team", Department: "department"}.get(type(thing), "person"), "id": thing.id}


def make(*things):
    with changes.automatic():
        return audience.make([thing if thing == EVERYONE else entry(thing) for thing in things])


def test_the_audiences_of_a_person(sara, omar, approvers, it):
    default = Grant.objects.get(department=it, revoked_at=None).audience_id  # of every department
    assert audience.audiences_of(sara.id) == {default}, "and not that of a team that is in no audience"
    direct, by_team, by_department, everyone = make(sara), make(approvers), make(it, omar), make(EVERYONE)
    assert audience.audiences_of(sara.id) == {default, direct.id, by_team.id, by_department.id, everyone.id}
    assert audience.audiences_of(omar.id) == {by_department.id, everyone.id}


def test_the_members_of_an_audience(sara, omar, make_user, approvers, it):
    make_user("bot@example.com", is_bot=True)
    for things, people in [((approvers,), {sara}), ((it, omar), {sara, omar}), ((omar,), {omar}), ((), set())]:
        assert audience.members(make(*things)) == {person.id for person in people}
    assert audience.members(make(EVERYONE)) == {sara.id, omar.id}


def test_a_deactivated_person_is_in_no_audience(sara, approvers, it):
    made = [make(sara), make(approvers), make(it), make(EVERYONE)]
    sara.is_active = False
    sara.save()
    assert audience.audiences_of(sara.id) == set()
    assert [audience.members(each) for each in made] == [set()] * 4


def test_the_same_entries_are_the_same_audience(sara, omar, approvers, it):
    both = make(sara, approvers)
    assert make(approvers, sara, sara) == both
    assert make() == make()
    others = [make(sara), make(approvers), make(sara, approvers, it), make(omar, approvers), make(EVERYONE), make()]
    assert len({both, *others}) == 7
    with pytest.raises(KeyError), changes.automatic():
        audience.make([{"kind": "team"}])


def test_what_the_database_refuses(sara, approvers):
    one = make(sara)
    for row in [
        {"kind": "person", "user": sara},
        {"kind": "person"},
        {"kind": "person", "team": approvers},
        {"kind": "team", "team": approvers, "user": sara},
        {"kind": "everyone", "user": sara},
        {"kind": "nobody"},
    ]:
        with pytest.raises(IntegrityError), changes.automatic(), transaction.atomic():
            AudienceEntry.objects.create(audience=one, **row)
    with pytest.raises(IntegrityError), changes.automatic(), transaction.atomic():
        everyone = Audience.objects.create()
        AudienceEntry.objects.bulk_create([AudienceEntry(audience=everyone, kind="everyone") for _ in range(2)])


class TestOneRequest:
    @pytest.fixture(autouse=True)
    def request_under_way(self):
        set_current_request(RequestFactory().get("/"))
        yield
        set_current_request(None)

    def test_reads_them_once(self, sara, django_assert_num_queries):
        mine = make(sara)
        assert audience.audiences_of(sara.id) == {mine.id}
        with django_assert_num_queries(0):
            assert audience.audiences_of(sara.id) == {mine.id}

    def test_sees_its_own_change(self, sara, omar, approvers):
        by_team = make(approvers)
        assert audience.audiences_of(omar.id) == set()
        with changes.change(sara) as ch:
            teams.add_member(ch, approvers, omar)
            assert audience.audiences_of(omar.id) == {by_team.id}
        assert audience.audiences_of(omar.id) == {by_team.id}

    @pytest.mark.feature("departments")
    def test_keeps_nothing_for_the_next_one(self, sara):
        assert audience.audiences_of(sara.id) == set()
        mine = make(sara)
        set_current_request(RequestFactory().get("/"))
        assert audience.audiences_of(sara.id) == {mine.id}
