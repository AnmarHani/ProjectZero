# SPDX-License-Identifier: AGPL-3.0-only

"""Which notices go by email: what an admin decides for everybody, and what is left to each person."""

import json

import pytest
from django.test import Client

from projectzero.core import email_rules, i18n, notify
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.notify_models import EmailRule, NotifyPref
from projectzero.tests.give import ORG, give
from plane.bgtasks.project_add_user_email_task import project_add_user_email
from plane.db.models import Notification, Project, ProjectMember, UserNotificationPreference

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("notifications")]

KINDS = "/api/pz/settings/email/kinds/"
MINE = "/api/pz/me/notification-preferences/"
NEWS = "request.approved"
ACT = "org.owner_transferred"


def caller(user):
    client = Client()
    client.force_login(user)

    def call(method, url, body=None):
        return client.generic(method, url, json.dumps(body or {}), content_type="application/json")

    return call


@pytest.fixture
def huda(workspace, make_user):
    person = make_user("huda@example.com", first_name="Huda")
    give(person, "admin", ORG)
    return person


@pytest.fixture
def sara(workspace, make_user):
    person = make_user("sara@example.com", first_name="Sara")
    UserNotificationPreference.objects.get_or_create(user=person)
    return person


def decide(huda, **states):
    rows = [{"kind": kind.replace("__", "."), "state": state} for kind, state in states.items()]
    return caller(huda)("PUT", KINDS, {"results": rows})


def tell(kind, person):
    text = {"title_key": "emails.added_title", "text_key": "emails.added_body"}
    notify.send(kind, [person.id], **text, params={"name": "Omar", "project": "Website"})


def emails():
    return Job.objects.filter(kind="core.email", state="queued").count()


def test_every_kind_has_a_group_and_a_name_in_both_languages():
    listed = [kind for kinds in email_rules.kinds().values() for kind in kinds]
    assert sorted(listed) == sorted(
        [*email_rules.ITEM_FIELDS, email_rules.PROJECT_ADDED, *notify.KINDS, *email_rules.ALWAYS]
    )
    for locale in i18n.LOCALES:
        names = [email_rules.label(kind, locale) for kind in listed]
        assert all(names) and len(set(names)) == len(names)


def test_an_admin_sees_every_kind_and_changes_some(huda, sara):
    assert caller(sara)("GET", KINDS).status_code == 403
    assert caller(sara)("PUT", KINDS, {"results": []}).status_code == 403
    groups = caller(huda)("GET", KINDS).json()["groups"]
    states = {row["kind"]: row["state"] for group in groups for row in group["kinds"]}
    assert (states["item.comment"], states["request.approval_needed"]) == ("optional", "required")
    assert states["account.password"] is None

    assert decide(huda, request__approved="off", item__comment="required").status_code == 200
    assert email_rules.states()["request.approved"] == "off" and EmailRule.objects.count() == 2
    entry = AuditEntry.objects.get(action="email.kinds_changed")
    assert entry.after == {"emails": ["request.approved: off", "item.comment: required"]}
    decide(huda, request__approved="off")
    assert AuditEntry.objects.filter(action="email.kinds_changed").count() == 1

    for wrong, code in ({"account__password": "off"}, "unknown_kind"), ({"request__approved": "never"}, "invalid"):
        refused = decide(huda, **wrong)
        assert (refused.status_code, refused.json()["code"]) == (422, code)


def test_a_person_chooses_only_what_is_optional(huda, sara, monkeypatch):
    # Not about one request, so that nobody has to be able to open it here.
    monkeypatch.setitem(notify.KINDS, NEWS, notify.KINDS[NEWS]._replace(about_item=False))
    mine = caller(sara)
    assert mine("PUT", MINE, {"results": [{"kind": NEWS, "email": False}]}).status_code == 200
    tell(NEWS, sara)
    assert emails() == 0 and Notification.objects.filter(receiver=sara).count() == 1

    decide(huda, request__approved="required")
    tell(NEWS, sara)
    assert emails() == 1
    refused = mine("PUT", MINE, {"results": [{"kind": NEWS, "email": False}]})
    assert (refused.status_code, refused.json()["code"]) == (422, "email_required")

    # Her own choice is still there when the organization leaves it to her again.
    decide(huda, request__approved="optional")
    assert {row["kind"]: row["email"] for row in mine("GET", MINE).json()["results"]}[NEWS] is False


def test_a_kind_that_is_off_reaches_nobody_by_email_and_everybody_in_the_app(huda, sara):
    tell(ACT, sara)
    assert emails() == 1
    decide(huda, org__owner_transferred="off")
    tell(ACT, sara)
    assert emails() == 1 and Notification.objects.filter(receiver=sara).count() == 2


def test_emails_about_work_items_follow_the_same_rules(huda, sara):
    UserNotificationPreference.objects.filter(user=sara).update(comment=True, mention=False, state_change=False)
    decide(huda, item__comment="off", item__mention="required")
    chosen = email_rules.item_choices(sara.id)
    assert (chosen.comment, chosen.mention, chosen.state_change, chosen.property_change) == (False, True, False, True)
    kept = UserNotificationPreference.objects.get(user=sara)
    assert (kept.comment, kept.mention) == (True, False)


def test_the_email_about_a_new_project(huda, sara, workspace, monkeypatch):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    member = ProjectMember.objects.create(project=project, workspace=workspace, member=sara)
    sent = []
    monkeypatch.setattr("plane.bgtasks.project_add_user_email_task.get_connection", lambda **kw: sent.append(1))
    project_add_user_email("https://desk.example.com", member.id, huda.id)
    assert len(sent) == 1
    NotifyPref.objects.create(user=sara, kind=email_rules.PROJECT_ADDED, email=False)
    project_add_user_email("https://desk.example.com", member.id, huda.id)
    assert len(sent) == 1
    decide(huda, project__added="required")
    project_add_user_email("https://desk.example.com", member.id, huda.id)
    assert len(sent) == 2
