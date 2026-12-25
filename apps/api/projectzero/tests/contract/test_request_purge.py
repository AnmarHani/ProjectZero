# SPDX-License-Identifier: AGPL-3.0-only

"""A request is deleted for good: an org admin asks with a reason, and a manager of its department agrees. The closed
requests of a department go together: a manager asks, and another manager or an org admin agrees."""

from datetime import date, datetime, time, timedelta
from io import StringIO
from zoneinfo import ZoneInfo

import pytest
from django.core.management import CommandError, call_command

from projectzero.auto.flow_models import FlowRun, Step
from projectzero.core import jobs
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import DEPT_ACCESS_GRANT
from projectzero.req import queues, service
from projectzero.req.models import Assignment, Decision, Purge, Request, Status
from projectzero.req.service import comments
from projectzero.tests.desk import (  # noqa: F401
    ask_approval,
    caller,
    desk,
    person,
    refusal,
    send,
    staff,
    step,
    as_if,
    write,
)
from projectzero.tests.flows import flow, node, settle
from projectzero.tests.give import ORG, give
from plane.db.models import Description, FileAsset, Issue, IssueActivity, IssueComment, Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("security")]

REASON = {"reason": "It holds health data that was sent by mistake"}


@pytest.fixture
def ada(make_user):
    user = make_user("ada@example.com", display_name="Ada")
    give(user, "admin", ORG)
    return user


def number(request):
    return queues.number(request.issue)


def ask(user, request, body=REASON):
    return caller(user)("POST", f"requests/{number(request)}/ask-to-delete/", body)


def decide(user, request, method="POST"):
    return caller(user)(method, f"requests/{request.pk}/deletion/")


def shown(user, request):
    return caller(user)("GET", f"requests/{request.pk}/").json()["pz"]


def told(user):
    return [row.data["pz"]["title"] for row in Notification.objects.filter(receiver=user).order_by("created_at")]


def log():
    return list(AuditEntry.objects.filter(action__in=("request.deletion_asked", "request.kept", "request.purged")))


def test_nothing_of_it_is_left_but_the_line_in_the_log(desk, staff, ada):  # noqa: F811
    huda = staff["Huda"]
    request = ask_approval(desk, step("budget", person(huda)))
    other = send(desk.sara, desk.laptop)
    service.decide.decide(huda, Assignment.objects.of(request).get().pk, Decision.Kind.APPROVE, "Fine")
    comments.add(desk.sara, request.pk, "<p>My diagnosis</p>", False, [])
    FileAsset.objects.create(
        issue=request.issue,
        workspace=request.issue.workspace,
        project=request.issue.project,
        asset="northwind/diagnosis.pdf",
        attributes={"name": "diagnosis.pdf"},
        size=3,
        entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
        is_uploaded=True,
    )
    pk, name = request.pk, number(request)
    assert ask(ada, request).status_code == 204
    assert Request.objects.visible_to(desk.mona.id).filter(pk=pk).exists(), "nothing goes before a manager agrees"
    Job.objects.all().delete()
    assert decide(desk.mona, request).status_code == 204

    assert not Request.objects.system("test").filter(pk=pk).exists()
    assert not Issue.all_objects.filter(pk=pk).exists()
    assert not Decision.objects.system("test").filter(request_id=pk).exists()
    assert not IssueComment.all_objects.filter(issue=pk).exists()
    assert not IssueActivity.all_objects.filter(issue=pk).exists()
    assert not FileAsset.all_objects.filter(asset="northwind/diagnosis.pdf").exists()
    assert not Description.all_objects.exists(), "nor the copies that Plane keeps of comments"
    assert Job.objects.get(kind="req.delete_files").payload == {"names": ["northwind/diagnosis.pdf"]}
    assert Request.objects.visible_to(desk.mona.id).filter(pk=other.pk).exists()

    [asked, purged] = sorted(log(), key=lambda entry: entry.at)
    assert (purged.action, purged.target_ref, purged.reason) == ("request.purged", name, REASON["reason"])
    assert (purged.actor_id, purged.after) == (desk.mona.id, {"asked_by": str(ada.id)})
    gone = f"{name} was deleted for good"
    assert told(desk.sara) == told(ada) == [gone], "and nothing older about it"
    assert told(huda) == []
    assert told(desk.mona) == [f"{number(other)} is open and can be taken"], "what is about another one stays"

    rows = caller(ada)("GET", "audit/").json()["results"]
    by_action = {row["action"]: row for row in rows if row["target_ref"] == name}
    assert by_action["request.purged"]["redacted"] is False
    assert by_action["request.purged"]["reason"] == REASON["reason"]
    assert by_action["request.deletion_asked"]["redacted"] is True


@pytest.mark.feature("access")
def test_a_manager_may_keep_it(desk, ada):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    Notification.objects.all().delete()
    ask(ada, request)
    assert told(desk.mona) == [f"Ada asks to delete {number(request)} for good"]
    seen = shown(desk.mona, request)
    assert (seen["deletion"]["reason"], seen["deletion"]["by"]["display_name"]) == (REASON["reason"], "Ada")
    assert "agree_to_delete" in seen["actions"]
    for user in (desk.sara, desk.omar):
        assert told(user) == []
        assert shown(user, request)["deletion"] is None and "agree_to_delete" not in shown(user, request)["actions"]
        assert refusal(decide(user, request)) == refusal(decide(user, request, "DELETE")) == (403, "forbidden")
    assert decide(ada, request).status_code == 404, "whoever asks may still not open it"
    assert refusal(ask(ada, request)) == (409, "deletion_asked")

    assert decide(desk.mona, request, "DELETE").status_code == 204
    assert told(ada) == [f"{number(request)} is kept"]
    assert shown(desk.mona, request)["deletion"] is None
    assert refusal(decide(desk.mona, request)) == (409, "deletion_not_asked")
    assert ask(ada, request).status_code == 204, "they may ask again"


@pytest.mark.feature("access")
def test_it_takes_two_people(desk, ada):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    give(desk.mona, "admin", ORG)
    assert refusal(ask(desk.mona, request)) == (409, "nobody_agrees")
    give(ada, "manager", {"department": desk.it.id})
    assert ask(desk.mona, request).status_code == 204
    assert "agree_to_delete" not in shown(desk.mona, request)["actions"]
    assert refusal(decide(desk.mona, request)) == (403, "forbidden")
    assert decide(ada, request).status_code == 204


@pytest.mark.feature("access")
def test_who_may_ask_and_what_the_answer_tells(desk, ada):  # noqa: F811
    request, draft = send(desk.sara, desk.laptop), write(desk.sara, desk.laptop)
    for user in (desk.sara, desk.omar, desk.mona):
        assert refusal(ask(user, request)) == (403, "forbidden")
    unknown = caller(ada)("POST", "requests/IT-999/ask-to-delete/", REASON)
    assert unknown.status_code == 404
    refused = ask(ada, draft)
    assert (refused.status_code, refused.json()) == (404, unknown.json())
    for one in (request, draft):
        assert refusal(ask(ada, one, {"reason": " "})) == (422, "reason_required")
    assert log() == []


@pytest.mark.feature("automations")
def test_no_automation_keeps_what_it_said(desk, ada):  # noqa: F811
    """The run that it started, and one that has only read it."""
    words = node("n2", "set_values", rows=[{"name": "said", "value": "{{ trigger.request.title }}"}])
    flow(desk.mona, desk.it, node("n1", "request_submitted"), words)
    request, other = send(desk.sara, desk.laptop, "My diagnosis"), send(desk.sara, desk.laptop, "A screen")
    settle()
    about, others = (FlowRun.objects.get(issue_id=each.pk) for each in (request, other))
    reader = FlowRun.objects.create(rule=about.rule, version=about.version, author=desk.mona, source="schedule")
    row = {"id": str(request.pk), "title": "My diagnosis"}
    Step.objects.create(run=reader, node="n2", output={"items": [row]})
    ask(ada, request)
    assert decide(desk.mona, request).status_code == 204
    assert list(FlowRun.objects.all()) == [others]
    assert Step.objects.exists() and not any(
        "diagnosis" in str((step.input, step.output)) for step in Step.objects.all()
    )


@pytest.mark.feature("access")
def test_whoever_agrees_can_see_what_goes(desk, staff):  # noqa: F811
    """A role of the organization's own can let somebody give access and not open requests."""
    request = send(desk.sara, desk.laptop)
    give(staff["Lina"], [DEPT_ACCESS_GRANT], {"department": desk.it.id})
    give(desk.mona, "admin", ORG)
    assert refusal(ask(desk.mona, request)) == (409, "nobody_agrees")


DAY = date(2025, 3, 1)
PURGE = "departments/{}/purge/"


def day_begins():
    return datetime.combine(DAY, time.min, ZoneInfo(OrgSettings.get().timezone))


def ended(request, standard, at):
    return as_if(request, status=queues.status(request.department_id, standard), updated_at=at)


def purge_of(user, department, method="GET", body=None, end=""):
    return caller(user)(method, PURGE.format(department.id) + end, body)


@pytest.fixture
def old(desk):  # noqa: F811
    """What ended long ago, at the very edge of the day, and what did not end."""
    begins = day_begins()
    withdrawn = send(desk.sara, desk.laptop, "Withdrawn")
    service.cancel(desk.sara, withdrawn.pk)
    draft = write(desk.sara, desk.laptop, "A draft")
    service.cancel(desk.sara, draft.pk)
    return {
        "closed": ended(send(desk.sara, desk.laptop, "Closed"), Status.Standard.CLOSED, begins - timedelta(seconds=1)),
        "resolved": ended(
            send(desk.sara, desk.laptop, "Resolved"), Status.Standard.RESOLVED, begins - timedelta(days=9)
        ),
        "withdrawn": as_if(withdrawn, updated_at=begins - timedelta(days=30)),
        "on_the_day": ended(send(desk.sara, desk.laptop, "Rejected"), Status.Standard.REJECTED, begins),
        "open": as_if(send(desk.sara, desk.laptop, "Open"), updated_at=begins - timedelta(days=30)),
        "draft": as_if(draft, updated_at=begins - timedelta(days=30)),
    }


def left():
    return set(Request.objects.system("test").values_list("issue__name", flat=True))


@pytest.mark.feature("access")
def test_closed_requests_that_ended_before_the_day_go_when_another_agrees(desk, ada, old):  # noqa: F811
    comments.add(desk.sara, old["closed"].pk, "<p>My diagnosis</p>", False, [])
    gone = number(old["closed"])
    assert purge_of(desk.mona, desk.it).json() == {"count": None, "asked": None, "may": ["ask"]}
    assert purge_of(desk.mona, desk.it, end=f"?before={DAY}").json()["count"] == 3
    assert purge_of(desk.mona, desk.it, end=f"?before={DAY + timedelta(days=1)}").json()["count"] == 4

    Notification.objects.all().delete()
    assert purge_of(desk.mona, desk.it, "POST", {"before": str(DAY)}).status_code == 200
    assert told(ada) == ["Mona asks to delete closed requests of IT for good"] and told(desk.mona) == []
    seen = purge_of(ada, desk.it).json()
    assert seen["asked"] == {
        "before": str(DAY),
        "count": 3,
        "by": {"id": str(desk.mona.id), "display_name": "Mona"},
        "agreed": False,
    }
    assert seen["may"] == ["agree", "keep"]
    assert purge_of(desk.mona, desk.it).json()["may"] == ["keep"]
    assert refusal(purge_of(desk.mona, desk.it, "POST", end="agree/")) == (403, "forbidden")
    assert refusal(purge_of(desk.mona, desk.it, "POST", {"before": str(DAY)})) == (409, "purge_asked")

    Job.objects.all().delete()
    assert purge_of(ada, desk.it, "POST", end="agree/").status_code == 204
    assert purge_of(ada, desk.it).json()["asked"]["agreed"] is True
    assert refusal(purge_of(ada, desk.it, "DELETE")) == (409, "purge_not_asked"), "it is too late to keep them"
    assert left() >= {"Closed", "Resolved", "Withdrawn"}, "nothing goes before the job"
    assert jobs.run_job(Job.objects.get(kind="req.purge").id)
    assert Job.objects.get(kind="req.purge").state == Job.State.DONE

    assert left() == {"Rejected", "Open", "A draft"}
    assert not IssueComment.all_objects.filter(issue=old["closed"].pk).exists()
    assert not Purge.objects.exists()
    [entry] = AuditEntry.objects.filter(action="department.purged")
    assert (entry.actor_id, entry.department_id, entry.target_id) == (ada.id, desk.it.id, str(desk.it.id))
    assert entry.after == {"ended_before": str(DAY), "requests": 3, "asked_by": str(desk.mona.id)}
    assert not AuditEntry.objects.filter(action="request.purged").exists()
    assert gone not in str(told(desk.sara)), "nobody is told of each request"
    assert purge_of(desk.mona, desk.it).json() == {"count": None, "asked": None, "may": ["ask"]}


@pytest.mark.feature("access")
def test_who_may_ask_agree_and_keep(desk, ada, old):  # noqa: F811
    for user in (desk.sara, desk.omar):
        assert refusal(purge_of(user, desk.it)) == (403, "forbidden")
        assert refusal(purge_of(user, desk.it, "POST", {"before": str(DAY)})) == (403, "forbidden")
    assert refusal(purge_of(ada, desk.it, "POST", {"before": str(DAY)})) == (403, "forbidden"), "only a manager asks"
    assert purge_of(ada, desk.it).json()["may"] == []
    assert refusal(purge_of(ada, desk.it, "POST", end="agree/")) == (409, "purge_not_asked")
    assert refusal(purge_of(desk.mona, desk.it, "POST", {"before": "soon"}))[0] == 422

    assert purge_of(desk.mona, desk.it, "POST", {"before": str(DAY)}).status_code == 200
    for user in (desk.sara, desk.omar):
        assert refusal(purge_of(user, desk.it, "POST", end="agree/")) == (403, "forbidden")
        assert refusal(purge_of(user, desk.it, "DELETE")) == (403, "forbidden")
    assert purge_of(ada, desk.it, "DELETE").status_code == 204
    assert not Purge.objects.exists() and not Job.objects.filter(kind="req.purge").exists()
    assert len(left()) == 6
    actions = list(AuditEntry.objects.filter(action__startswith="department.purge").values_list("action", "actor_id"))
    assert sorted(actions) == [("department.purge_asked", desk.mona.id), ("department.purge_kept", ada.id)]


@pytest.mark.feature("access")
def test_a_second_manager_may_agree(desk, staff, old):  # noqa: F811
    huda = staff["Huda"]
    give(huda, "manager", {"department": desk.it.id})
    purge_of(huda, desk.it, "POST", {"before": str(DAY)})
    assert purge_of(desk.mona, desk.it, "POST", end="agree/").status_code == 204
    jobs.run_job(Job.objects.get(kind="req.purge").id)
    assert left() == {"Rejected", "Open", "A draft"}


def test_the_command_deletes_them_once_it_is_confirmed(desk, old, monkeypatch):  # noqa: F811
    def run(*more, answer="no"):
        out = StringIO()
        monkeypatch.setattr("builtins.input", lambda question: answer)
        call_command("pz_purge", "--department", "it", "--before", str(DAY), *more, stdout=out)
        return out.getvalue()

    assert run() == "Nothing was deleted.\n"
    assert len(left()) == 6
    assert run(answer="yes") == "Deleted 3 request(s) for good. The audit log has the count.\n"
    assert left() == {"Rejected", "Open", "A draft"}
    [entry] = AuditEntry.objects.filter(action="department.purged")
    assert (entry.actor_id, entry.after) == (None, {"ended_before": str(DAY), "requests": 3})
    assert run("--yes") == "No closed request of IT ended before that day. Nothing was deleted.\n"
    with pytest.raises(CommandError, match="No department"):
        call_command("pz_purge", "--department", "XX", "--before", str(DAY), "--yes")


@pytest.mark.feature("access")
def test_a_change_after_the_end_does_not_move_it(desk, old):  # noqa: F811
    """Sharing a resolved request later changes it, and it still ended when it was resolved."""
    begins = day_begins()
    later = Request.objects.system("test").filter(pk=old["resolved"].pk)
    later.update(resolved_at=begins - timedelta(days=9), updated_at=begins + timedelta(days=3))
    assert purge_of(desk.mona, desk.it, end=f"?before={DAY}").json()["count"] == 3
    later.update(resolved_at=begins + timedelta(days=2), updated_at=begins - timedelta(days=9))
    assert purge_of(desk.mona, desk.it, end=f"?before={DAY}").json()["count"] == 2
