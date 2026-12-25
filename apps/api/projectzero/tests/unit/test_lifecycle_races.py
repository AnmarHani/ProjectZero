# SPDX-License-Identifier: AGPL-3.0-only

"""Two people press at the same moment, each in a connection of their own."""

from threading import Thread

import pytest
from django.db import connection

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import PzError
from projectzero.org import changes
from projectzero.org.models import Team
from projectzero.req import service, team_commands
from projectzero.req.content import assignee
from projectzero.req.models import Request
from projectzero.req.service import lifecycle
from projectzero.tests.desk import desk, person, send, set_people  # noqa: F401
from projectzero.tests.give import give
from plane.db.models import IssueAssignee

pytestmark = [pytest.mark.unit, pytest.mark.django_db(transaction=True), pytest.mark.feature("queue")]


@pytest.fixture
def nour(desk, make_user):  # noqa: F811
    nour = make_user("nour@example.com", display_name="Nour")
    give(nour, "resolver", {"department": desk.it.id})
    with changes.change(desk.mona, "test") as ch:
        set_people(ch, desk.laptop, resolvers=[person(desk.omar), person(nour)])
    return nour


def at_once(request, *presses):
    """What each got, by the name of the person. All wait for the same request before one of them begins."""
    outcome = {}

    def press(command, user, *args):
        try:
            command(user, request.pk, *args)
            outcome[user.display_name] = "done"
        except PzError as error:
            outcome[user.display_name] = (error.code, error.details)
        finally:
            connection.close()

    threads = [Thread(target=press, args=args) for args in presses]
    with service.locked(request.pk, request.requester_id):
        for thread in threads:
            thread.start()
            thread.join(0.5)
            assert thread.is_alive(), "it did not wait"
    for thread in threads:
        thread.join(20)
    assert len(outcome) == len(presses)
    return outcome


@pytest.mark.parametrize("on_team", [False, True])
def test_two_resolvers_take_it(desk, nour, on_team):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    if on_team:
        with changes.automatic():
            team = Team.objects.create(name_en="Support")
            team.members.create(user=desk.omar)
            team.members.create(user=nour)
        give([{"kind": "team", "id": team.pk}], "resolver", {"type": desk.laptop.pk})
        team_commands.give_to_team(desk.mona, request.pk, team.pk)
    outcome = at_once(request, (lifecycle.take, desk.omar), (lifecycle.take, nour))
    has_it = assignee.of(request)
    [other] = {desk.omar, nour} - {has_it}
    by = {"id": has_it.id, "display_name": has_it.display_name} if on_team else has_it.display_name
    assert outcome == {has_it.display_name: "done", other.display_name: ("already_taken", {"by": by})}
    assert IssueAssignee.all_objects.filter(issue=request.pk).count() == 1, "the other one never had it"
    assert AuditEntry.objects.filter(action="request.taken").count() == 1
    assert Request.objects.system("test").get(pk=request.pk).status.standard == "in_progress"


def test_the_manager_gives_it_away_while_somebody_takes_it(desk, nour):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    outcome = at_once(request, (lifecycle.assign, desk.mona, nour.id), (lifecycle.take, desk.omar))
    assert outcome["Mona"] == "done", "a manager may give it away again"
    assert assignee.of(request) == nour
    assert outcome["Omar"] in ("done", ("already_taken", {"by": "Nour"}))


@pytest.mark.feature("queue")
def test_cancelled_while_it_is_taken(desk):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    outcome = at_once(request, (service.cancel, desk.sara), (lifecycle.take, desk.omar))
    assert outcome["Sara"] == "done"
    assert outcome["Omar"] in ("done", ("not_open", {}))
    assert Request.objects.system("test").get(pk=request.pk).status.standard == "cancelled"
