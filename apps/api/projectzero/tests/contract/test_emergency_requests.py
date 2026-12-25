# SPDX-License-Identifier: AGPL-3.0-only

"""An org admin opens one request with a reason. The managers of its department hear of it."""

from datetime import timedelta

import pytest
from django.utils import timezone
from freezegun import freeze_time

from projectzero.core.audit_models import AuditEntry
from projectzero.req import queues
from projectzero.req.service import comments
from projectzero.tests.desk import caller, desk, refusal, send, write  # noqa: F401
from projectzero.tests.give import ORG, give
from plane.db.models import Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

REASON = {"reason": "Sara is ill and the supplier waits"}


@pytest.fixture
def ada(make_user):
    user = make_user("ada@example.com", display_name="Ada")
    give(user, "admin", ORG)
    return user


def address(request):
    return f"items/{queues.number(request.issue)}/emergency-access/"


def log():
    return list(AuditEntry.objects.filter(action__startswith="emergency_access.").order_by("at"))


def test_one_request_for_a_day(desk, ada):  # noqa: F811
    request, other = send(desk.sara, desk.laptop, title="Broken screen"), send(desk.sara, desk.laptop)
    comments.add(desk.mona, request.pk, "<p>The supplier is slow.</p>", True, [])
    Notification.objects.all().delete()
    ask, path = caller(ada), f"requests/{queues.number(request.issue)}/"
    assert ask("GET", path).status_code == 404
    opened = ask("POST", address(request), REASON)
    assert (opened.status_code, opened.json()["kind"]) == (201, "request"), opened.content

    seen = ask("GET", path).json()
    assert (seen["name"], seen["pz"]["actions"]) == ("Broken screen", [])
    assert seen["pz"]["emergency"] == {"reason": REASON["reason"], "expires_at": opened.json()["expires_at"]}
    assert "supplier is slow" not in str(ask("GET", f"requests/{request.pk}/comments/").json())
    assert ask("GET", f"requests/{other.pk}/").status_code == 404
    [notice] = Notification.objects.all()
    assert (notice.receiver, notice.data["pz"]["open"]["type"]) == (desk.mona, "request")
    assert "Broken screen" not in str(notice.data) + notice.title
    assert [(entry.action.partition(".")[2], entry.department_id) for entry in log()] == [
        ("granted", desk.it.id),
        ("item_opened", desk.it.id),
    ]
    # The comments belong to that opening. Asked for later, without the page, they are one of their own.
    ask("GET", f"requests/{request.pk}/activity/")
    assert len(log()) == 2
    for part in ("comments", "activity"):
        with freeze_time(timezone.now() + timedelta(minutes=6 if part == "comments" else 12)):
            assert ask("GET", f"requests/{request.pk}/{part}/").status_code == 200
    assert [entry.action for entry in log()][2:] == ["emergency_access.item_opened"] * 2
    # Whoever can open it anyway reads it without a line in the log.
    assert caller(desk.sara)("GET", path).json()["pz"]["emergency"] is None
    assert caller(desk.sara)("GET", f"requests/{request.pk}/comments/").status_code == 200
    assert len(log()) == 4

    assert refusal(ask("POST", address(request), REASON)) == (409, "already_open")
    assert ask("DELETE", address(request)).status_code == 204
    assert ask("GET", path).status_code == 404


@pytest.mark.feature("security")
def test_a_draft_is_as_unknown_as_no_request(desk, ada):  # noqa: F811
    draft = write(desk.sara, desk.laptop)
    refused, unknown = (caller(ada)("POST", at, REASON) for at in (address(draft), "items/IT-999/emergency-access/"))
    assert (refused.status_code, refused.json()) == (404, unknown.json())
    assert log() == []


def test_only_who_may_use_it(desk):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    assert refusal(caller(desk.omar)("POST", address(request), REASON)) == (403, "forbidden")
