# SPDX-License-Identifier: AGPL-3.0-only

"""One request that its requester or a manager opens to the org admins."""

import pytest

from projectzero.core.audit_models import AuditEntry
from projectzero.req.service import comments
from projectzero.tests.desk import (  # noqa: F401
    again,
    caller,
    desk,
    person,
    publish,
    refusal,
    send,
    staff,
    step,
    with_steps,
    write,
)
from projectzero.tests.give import ORG, give
from plane.db.models import Notification

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

UNKNOWN = "11111111-1111-4111-8111-111111111111"


@pytest.fixture
def admin(make_user):
    user = make_user("ada@example.com", display_name="Ada")
    give(user, "admin", ORG)
    return user


def press(user, request, name="share", reason="The auditors asked for it."):
    return caller(user)("POST", f"requests/{request.pk}/{name}/", {"reason": reason} if name == "share" else None)


def shown(user, request):
    return caller(user)("GET", f"requests/{request.pk}/")


def told(user):
    return Notification.objects.filter(receiver=user, data__pz__kind="request.shared")


@pytest.mark.parametrize("who", ["sara", "mona"])
def test_the_org_admins_read_it_until_it_is_taken_back(desk, admin, who):  # noqa: F811
    request, other = send(desk.sara, desk.laptop, title="Secret model"), send(desk.sara, desk.laptop)
    comments.add(desk.mona, request.pk, "<p>The supplier is slow.</p>", True, [])
    user, missing = getattr(desk, who), caller(admin)("GET", f"requests/{UNKNOWN}/")
    assert shown(admin, request).json() == missing.json()
    assert "share" in shown(user, request).json()["pz"]["actions"]

    assert press(user, request).status_code == 200
    seen = shown(admin, request)
    assert seen.status_code == 200 and seen.json()["name"] == "Secret model"
    assert seen.json()["pz"]["readers"]["admins_can_read"] is True
    # They read it, and nothing more: not the private note, and they do not decide who else may.
    assert "supplier" not in str(caller(admin)("GET", f"requests/{request.pk}/comments/").json())
    assert not {"share", "unshare", "assign", "decide"} & set(seen.json()["pz"]["actions"])
    assert refusal(press(admin, request, "unshare"))[0] == 403
    assert shown(admin, other).status_code == 404, "only this one"
    [notice] = told(admin)
    assert "Secret model" not in str(notice.data) + notice.title

    assert "unshare" in shown(user, request).json()["pz"]["actions"]
    assert press(user, request, "unshare").status_code == 200
    assert shown(admin, request).json() == missing.json()
    assert not told(admin).exists(), "nor does the bell remember it"
    assert again(request).shared_by is None


def test_its_history_and_the_log_say_who_did_it(desk, admin):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    for name in ("share", "share", "unshare", "unshare"):
        assert press(desk.sara, request, name).status_code == 200
    lines = caller(desk.omar)("GET", f"requests/{request.pk}/activity/").json()["results"]
    assert [
        (line["kind"], line["by"]["display_name"], line.get("reason")) for line in lines if "shared" in line["kind"]
    ] == [("shared", "Sara", "The auditors asked for it."), ("unshared", "Sara", None)]
    found = AuditEntry.objects.filter(action__in=("request.shared", "request.unshared")).order_by("at")
    assert [(entry.action, entry.actor_id, entry.reason) for entry in found] == [
        ("request.shared", desk.sara.id, "The auditors asked for it."),
        ("request.unshared", desk.sara.id, ""),
    ]


def test_it_is_not_shared_without_a_reason(desk, admin):  # noqa: F811
    request = send(desk.sara, desk.laptop)
    for reason in ("", "   "):
        refused = press(desk.sara, request, reason=reason)
        assert refusal(refused) == (422, "reason_required")
        assert "audit log" in refused.json()["message"]
    assert refusal(caller(desk.sara)("POST", f"requests/{request.pk}/share/")) == (422, "reason_required")
    assert again(request).shared_with_admins_at is None
    assert shown(admin, request).status_code == 404
    assert not AuditEntry.objects.filter(action="request.shared").exists()


@pytest.mark.feature("security")
def test_nobody_else_can(desk, staff, admin):  # noqa: F811
    type = publish(desk.mona, desk.it, form=with_steps(step("budget", person(staff["Huda"]))))
    request = send(desk.sara, type)
    assert "share" not in shown(staff["Huda"], request).json()["pz"]["actions"]
    assert press(staff["Huda"], request).status_code == 403, "an approver only reads it"
    missing = caller(staff["Adam"])("POST", f"requests/{UNKNOWN}/share/")
    for user in (staff["Adam"], admin):
        assert (press(user, request).status_code, press(user, request).json()) == (404, missing.json())
    assert shown(admin, request).status_code == 404


def test_a_draft_stays_with_whoever_writes_it(desk, admin):  # noqa: F811
    draft = write(desk.sara, desk.laptop)
    assert "share" not in shown(desk.sara, draft).json()["pz"]["actions"]
    assert press(desk.sara, draft).status_code == 403
    assert shown(admin, draft).status_code == 404


def test_where_the_type_is_open_to_them_there_is_nothing_to_share(desk):  # noqa: F811
    type = publish(desk.mona, desk.it, admins_can_read=True)
    actions = shown(desk.sara, send(desk.sara, type)).json()["pz"]["actions"]
    assert not {"share", "unshare"} & set(actions)
