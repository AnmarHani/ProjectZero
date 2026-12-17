# SPDX-License-Identifier: AGPL-3.0-only

"""Each line of the rule on its own: who it lets in and who it does not."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from orgdesk.org import access, changes, departments, groups
from orgdesk.org.models import ItemAccess
from orgdesk.req import service, types, visibility
from orgdesk.req.models import Request
from orgdesk.tests.desk import as_if, desk, person, send, write  # noqa: F401
from orgdesk.tests.give import EVERYONE, ORG, give, take
from plane.db.models import Issue

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-04.6")]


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
    return found


def lend(request, user, until=timedelta(hours=1)):
    with changes.automatic():
        ItemAccess.objects.create(issue_id=request.pk, user=user, reason="x", expires_at=timezone.now() + until)


def put_on(desk, **lists):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        types.set_people(ch, desk.laptop, **lists)


def test_requester(desk, sent, lina):  # noqa: F811
    assert lines(desk.sara, sent) == {"requester"}
    assert lines(lina, sent) == set()


@pytest.mark.fr("FR-11.5")
def test_who_sent_it_for_somebody(desk, sent, lina):  # noqa: F811
    for_lina = as_if(sent, requester=lina)
    assert lines(desk.sara, for_lina) == lines(lina, for_lina) == {"requester"}


@pytest.mark.fr("FR-13.3")
class TestResolver:
    def test_once_it_is_open(self, desk, sent):  # noqa: F811
        assert lines(desk.omar, sent) == {"resolver"}
        assert lines(desk.omar, as_if(sent, opened_at=None)) == set(), "it waits, or it was rejected on the way"

    def test_needs_the_role_and_the_list(self, desk, sent, lina):  # noqa: F811
        put_on(desk, resolvers=[person(desk.omar), person(lina)])
        assert lines(lina, sent) == set(), "on the list without the role"
        role = give(lina, "resolver", {"department": desk.it.id})
        assert lines(lina, sent) == {"resolver"}
        put_on(desk, resolvers=[person(desk.omar)])
        assert lines(lina, sent) == set(), "the role without the list"
        put_on(desk, resolvers=[person(desk.omar), person(lina)])
        take(role)
        assert lines(lina, sent) == set()

    def test_of_another_department(self, desk, sent, lina, workspace):  # noqa: F811
        with changes.change(workspace.owner) as ch:
            hr = departments.create(ch, code="HR", name_en="HR")
        give(lina, "resolver", {"department": hr.id})
        put_on(desk, resolvers=[person(desk.omar), person(lina)])
        assert lines(lina, sent) == set()


@pytest.mark.fr("FR-09.6")
def test_listed_viewer(desk, sent, lina):  # noqa: F811
    with changes.change(desk.mona, "test") as ch:
        group = groups.create(ch, name_en="Finance")
        groups.add_member(ch, group, lina)
    put_on(desk, viewers=[{"kind": "group", "id": group.id}])
    assert lines(lina, sent) == {"viewer"}
    assert lines(lina, as_if(sent, opened_at=None)) == {"viewer"}, "also while it waits for approval"
    with changes.change(desk.mona, "test") as ch:
        groups.remove_member(ch, group, lina)
    assert lines(lina, sent) == set()


def test_manager_of_the_department(desk, sent, lina, workspace):  # noqa: F811
    assert lines(desk.mona, sent) == {"manager"}
    assert lines(desk.mona, as_if(sent, opened_at=None)) == {"manager"}
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="HR")
        departments.add_member(ch, desk.it, lina)
    give(lina, "department_manager", {"department": hr.id})
    assert lines(lina, sent) == set(), "a member of this one and the manager of another"


@pytest.mark.fr("FR-04.9")
class TestOrgAdmins:
    @pytest.fixture
    def admin(self, lina):
        give(lina, "org_admin", ORG)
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

    @pytest.mark.fr("FR-04.10")
    def test_read_what_was_shared_with_them(self, sent, admin, make_user):
        shared = as_if(sent, shared_with_admins_at=timezone.now())
        assert lines(admin, shared) == {"shared_with_admins"}
        assert lines(make_user("huda@example.com"), shared) == set()


@pytest.mark.fr("FR-04.11")
def test_emergency_access(desk, sent, lina, make_user):  # noqa: F811
    huda = make_user("huda@example.com")
    lend(sent, lina)
    lend(sent, huda, until=timedelta(0))
    assert lines(lina, sent) == {"emergency"}
    assert lines(huda, sent) == set(), "it has expired"
    assert lines(lina, send(desk.sara, desk.laptop)) == set(), "another request"


def test_a_draft_is_for_its_requester_only(desk, workspace, make_user):  # noqa: F811
    """Nobody else, whatever they hold."""
    all_of_it = make_user("all@example.com")
    with changes.change(workspace.owner) as ch:
        departments.add_member(ch, desk.it, all_of_it)
    give(all_of_it, "department_manager", {"department": desk.it.id})
    give(all_of_it, "org_admin", ORG)
    put_on(desk, resolvers=[person(desk.omar), person(all_of_it)], viewers=[EVERYONE])
    with changes.change(desk.mona, "test") as ch:
        types.update(ch, desk.laptop, admins_can_read=True)
    request = write(desk.sara, desk.laptop)
    lend(request, all_of_it)
    for stage in (request, service.cancel(desk.sara, request.pk)):
        assert lines(desk.sara, stage) == {"requester"}
        assert [lines(user, stage) for user in (all_of_it, desk.mona, desk.omar)] == [set()] * 3

    sent = send(desk.sara, desk.laptop)
    lend(sent, all_of_it)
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
    with changes.automatic():
        ItemAccess.objects.create(
            issue=stray, user=desk.mona, reason="x", expires_at=timezone.now() + timedelta(hours=1)
        )
    assert not access.can_open(desk.mona.id, stray.id)


def test_of_a_mixed_list(desk, sent):  # noqa: F811
    draft = write(desk.mona, desk.laptop)
    asked = [sent.pk, draft.pk, uuid.uuid4()]
    assert access.visible_issue_ids(desk.mona.id, asked) == {sent.pk, draft.pk}
    assert access.visible_issue_ids(desk.sara.id, [str(id) for id in asked]) == {sent.pk}
