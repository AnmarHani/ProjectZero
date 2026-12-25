# SPDX-License-Identifier: AGPL-3.0-only

"""Each line of the rule on its own: who it lets in and who it does not."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from projectzero.org import access, changes, departments, teams
from projectzero.req import audience, service, types, visibility
from projectzero.req.models import Request
from projectzero.tests.desk import as_if, desk, person, send, set_people, write  # noqa: F401
from projectzero.tests.give import EVERYONE, ORG, give, lend, take
from plane.db.models import Issue

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("access")]


@pytest.fixture
def lina(make_user):
    """Has an account and nothing else."""
    return make_user("lina@example.com", display_name="Lina")


@pytest.fixture
def sent(desk):  # noqa: F811
    return send(desk.sara, desk.laptop)


def lines(user, request):
    """Why the person may open it. Every other way to ask has to agree."""
    found = visibility.lines(user.id, request)
    is_visible = Request.objects.visible_to(user.id).filter(pk=request.pk).count() == 1
    assert access.can_open(user.id, request.pk) == is_visible == bool(found)
    if request.submitted_at:
        assert (user.id in audience.of(request)) == bool(found - {"emergency"}), "who can be mentioned"
    return found


def put_on(desk, **lists):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        set_people(ch, desk.laptop, **lists)


def test_requester(desk, sent, lina):  # noqa: F811
    assert lines(desk.sara, sent) == {"requester"}
    assert lines(lina, sent) == set()


@pytest.mark.feature("portal")
def test_who_sent_it_for_somebody(desk, sent, lina):  # noqa: F811
    for_lina = as_if(sent, requester=lina)
    assert lines(desk.sara, for_lina) == lines(lina, for_lina) == {"requester"}


@pytest.mark.feature("queue")
class TestResolver:
    def test_once_it_is_open(self, desk, sent):  # noqa: F811
        assert lines(desk.omar, sent) == {"resolver"}
        assert lines(desk.omar, as_if(sent, opened_at=None)) == set(), "it waits, or it was rejected on the way"

    @pytest.mark.feature("access")
    def test_holds_the_role_on_the_type_or_above(self, desk, sent, lina):  # noqa: F811
        put_on(desk, resolvers=[person(desk.omar), person(lina)])
        assert lines(lina, sent) == {"resolver"}, "the list of resolvers is the role on the type"
        put_on(desk, resolvers=[person(desk.omar)])
        assert lines(lina, sent) == set()
        role = give(lina, "resolver", {"department": desk.it.id})
        assert lines(lina, sent) == {"resolver"}, "the role on the department holds on its types"
        take(role)
        assert lines(lina, sent) == set()

    def test_of_another_department(self, desk, sent, lina, workspace):  # noqa: F811
        with changes.change(workspace.owner) as ch:
            hr = departments.create(ch, code="HR", name_en="HR")
        give(lina, "resolver", {"department": hr.id})
        assert lines(lina, sent) == set()


@pytest.mark.feature("request_types")
def test_listed_viewer(desk, sent, lina):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        team = teams.create(ch, name_en="Finance")
        teams.add_member(ch, team, lina)
    put_on(desk, viewers=[{"kind": "team", "id": team.id}])
    assert lines(lina, sent) == {"viewer"}
    assert lines(lina, as_if(sent, opened_at=None)) == {"viewer"}, "also while it waits for approval"
    with changes.change(desk.mona, "test") as ch:
        teams.remove_member(ch, team, lina)
    assert lines(lina, sent) == set()


def test_manager_of_the_department(desk, sent, lina, workspace):  # noqa: F811
    """The Manager role also resolves, so an open request is theirs to take too (the allowed gain)."""
    assert lines(desk.mona, sent) == {"manager", "resolver"}
    assert lines(desk.mona, as_if(sent, opened_at=None)) == {"manager"}
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="HR")
    with changes.change(desk.mona) as ch:
        departments.add_member(ch, desk.it, lina)
    assert lines(lina, sent) == set(), "a member of this one (its default reads no request), the manager of another"
    give(lina, "manager", {"department": hr.id})
    assert lines(lina, sent) == set(), "a member of this one and the manager of another"


@pytest.mark.feature("access")
class TestOrgAdmins:
    @pytest.fixture
    def admin(self, lina):
        give(lina, "admin", ORG)
        return lina

    def test_read_nothing_by_themselves(self, sent, admin):
        assert lines(admin, sent) == set()

    def test_read_what_was_sent_while_the_switch_was_on(self, desk, sent, admin, make_user):  # noqa: F811
        def switch(on):
            with changes.change(desk.mona, "test") as ch:
                types.update(ch, desk.laptop, admins_can_read=on)

        early = write(desk.sara, desk.laptop)
        switch(True)
        assert lines(admin, sent) == set(), "it was sent before"
        assert lines(admin, early) == set(), "a draft"
        service.submit(desk.sara, early.pk)
        switch(False)
        late = send(desk.sara, desk.laptop)
        assert (lines(admin, early), lines(admin, late)) == ({"admins_can_read"}, set())
        assert lines(make_user("huda@example.com"), early) == set(), "not for everybody"

    @pytest.mark.feature("access")
    def test_read_what_was_shared_with_them(self, sent, admin, make_user):
        shared = as_if(sent, shared_with_admins_at=timezone.now())
        assert lines(admin, shared) == {"shared_with_admins"}
        assert lines(make_user("huda@example.com"), shared) == set()


@pytest.mark.feature("access")
def test_emergency_access(desk, sent, lina, make_user):  # noqa: F811
    huda = make_user("huda@example.com")
    lend(lina, sent.pk)
    lend(huda, sent.pk, until=timedelta(0))
    assert lines(lina, sent) == {"emergency"}
    assert lines(huda, sent) == set(), "it has expired"
    assert lines(lina, send(desk.sara, desk.laptop)) == set(), "another request"


def test_a_draft_is_for_its_requester_only(desk, workspace, make_user):  # noqa: F811
    """Nobody else, whatever they hold."""
    all_of_it = make_user("all@example.com")
    with changes.change(desk.mona) as ch:
        departments.add_member(ch, desk.it, all_of_it)
    give(all_of_it, "manager", {"department": desk.it.id})
    give(all_of_it, "admin", ORG)
    put_on(desk, resolvers=[person(desk.omar), person(all_of_it)], viewers=[EVERYONE])
    with changes.change(desk.mona, "test") as ch:
        types.update(ch, desk.laptop, admins_can_read=True)
    request = write(desk.sara, desk.laptop)
    lend(all_of_it, request.pk)
    for stage in (request, service.cancel(desk.sara, request.pk)):
        assert lines(desk.sara, stage) == {"requester"}
        assert [lines(user, stage) for user in (all_of_it, desk.mona, desk.omar)] == [set()] * 3

    sent = send(desk.sara, desk.laptop)
    lend(all_of_it, sent.pk)
    sent = as_if(sent, shared_with_admins_at=timezone.now())
    everything = {"resolver", "viewer", "manager", "admins_can_read", "shared_with_admins", "emergency"}
    assert lines(all_of_it, sent) == everything


def test_who_is_deactivated_opens_nothing(desk, sent):  # noqa: F811
    for user in (desk.sara, desk.omar, desk.mona):
        user.is_active = False
        user.save()
        assert lines(user, sent) == set()
    assert not Request.objects.visible_to(None).exists()
    assert not Request.objects.visible_to(uuid.uuid4()).exists()


def test_what_lies_in_a_queue_without_being_a_request(desk):  # noqa: F811
    """Nobody reads it, not even with emergency access: no line of the rule speaks of it."""
    stray = Issue.objects.create(name="Stray", project=desk.it.queue_project)
    lend(desk.mona, stray.id)
    assert not access.can_open(desk.mona.id, stray.id)


def test_of_a_mixed_list(desk, sent):  # noqa: F811
    draft = write(desk.mona, desk.laptop)
    asked = [sent.pk, draft.pk, uuid.uuid4()]
    assert access.visible_issue_ids(desk.mona.id, asked) == {sent.pk, draft.pk}
    assert access.visible_issue_ids(desk.sara.id, [str(id) for id in asked]) == {sent.pk}
