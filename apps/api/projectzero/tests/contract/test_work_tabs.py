# SPDX-License-Identifier: AGPL-3.0-only

import json

import pytest

from projectzero.core import worktabs
from projectzero.org import changes
from projectzero.req import queues, types
from projectzero.tests.desk import as_if, caller, desk, person, send, write  # noqa: F401

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("personal_tasks")]


def tabs(user):
    response = caller(user)("GET", "me/work-tabs/")
    assert response.status_code == 200, response.content
    return response.json()


def test_requests(desk, make_user):  # noqa: F811
    """For who has asked for something or may. The sidebar counts what waits for them."""
    lina = make_user("lina@example.com")
    request = send(desk.sara, desk.laptop)
    nothing_waits = {"tabs": [{"key": "requests", "count": None}], "sidebar_count": 0}
    assert tabs(desk.sara) == tabs(lina) == nothing_waits

    with changes.change(desk.mona, "test") as ch:
        types.retire(ch, desk.laptop)
    assert tabs(desk.sara) == nothing_waits
    assert tabs(lina) == {"tabs": [], "sidebar_count": 0}
    # Retirement stops submissions. The department manager can still resolve the existing request.
    assert tabs(desk.mona) == {"tabs": [{"key": "to-resolve", "count": 1}], "sidebar_count": 1}

    for standard in ("waiting_for_requester", "resolved"):
        as_if(request, status=queues.status(desk.it.id, standard))
        answer = tabs(desk.sara)
        assert answer == {**nothing_waits, "sidebar_count": 1}, standard
    print("\nwork tabs:", json.dumps(answer))
    assert tabs(desk.mona)["sidebar_count"] == 0, "it does not wait for her, though she may open it"


def test_a_draft_does_not_wait(desk):  # noqa: F811
    write(desk.sara, desk.laptop)
    assert tabs(desk.sara)["sidebar_count"] == 0


def test_the_order_and_the_sum(desk, monkeypatch):  # noqa: F811
    monkeypatch.setattr(worktabs, "_tabs", {})
    worktabs.register("approvals", lambda user_id: {"count": 2, "sidebar": 2})
    worktabs.register("to-resolve", lambda user_id: None)
    worktabs.register("requests", lambda user_id: {"count": None, "sidebar": 3})
    expected = [{"key": "requests", "count": None}, {"key": "approvals", "count": 2}]
    assert tabs(desk.sara) == {"tabs": expected, "sidebar_count": 5}
    for key in ("requests", "tasks"):
        with pytest.raises(ValueError, match=key):
            worktabs.register(key, lambda user_id: None)
