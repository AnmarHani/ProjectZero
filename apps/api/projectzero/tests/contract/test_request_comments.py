# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid

import pytest
from django.db import connection
from django.test import Client, RequestFactory
from django.test.utils import CaptureQueriesContext

from projectzero.core.errors import not_found_response
from projectzero.req.service import comments
from projectzero.tests.desk import caller, desk, refusal, send, write  # noqa: F401
from plane.app.serializers.issue import IssueCommentSerializer
from plane.db.models import IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("portal")]


@pytest.fixture
def sent(desk):  # noqa: F811
    return send(desk.sara, desk.laptop)


def say(user, request, **body):
    return caller(user)("POST", f"requests/{getattr(request, 'pk', request)}/comments/", body)


def listed(user, request):
    response = caller(user)("GET", f"requests/{request.pk}/comments/")
    assert response.status_code == 200, response.content
    return response.json()["results"]


def is_unknown(response):
    return (response.status_code, response.content) == (404, not_found_response(RequestFactory().get("/")).content)


def test_write_and_read(desk, sent):  # noqa: F811
    response = say(desk.sara, sent, body="<p>Is there any news?</p>", private=False)
    assert response.status_code == 201, response.content
    first = response.json()
    print("\ncomment:", json.dumps(first))
    assert first == {
        "id": first["id"],
        "comment_html": "<p>Is there any news?</p>",
        "comment_stripped": "Is there any news?",
        "access": "EXTERNAL",
        "actor": str(desk.sara.id),
        "actor_detail": {"id": str(desk.sara.id), "display_name": "Sara", "avatar_url": None},
        "created_at": first["created_at"],
        "updated_at": first["updated_at"],
        "edited_at": None,
        "issue": str(sent.pk),
        "project": str(desk.it.queue_project_id),
        "pz": {"private": False, "files": [], "changeable_until": first["pz"]["changeable_until"]},
    }
    planes = IssueCommentSerializer(IssueComment.objects.get(id=first["id"])).data
    assert set(first) - set(planes) == {"pz"}, "Plane's components know the rest"

    second = say(desk.omar, sent, body="<p>Tomorrow.</p>", private=False).json()
    assert [each["id"] for each in listed(desk.mona, sent)] == [first["id"], second["id"]], "the oldest first"
    assert [bool(each["pz"]["changeable_until"]) for each in listed(desk.sara, sent)] == [True, False], "only one's own"


@pytest.mark.feature("queue")
def test_nothing_tells_the_requester_of_a_private_note(desk, sent):  # noqa: F811
    """Every answer is the same as before, to the byte."""
    say(desk.omar, sent, body="<p>Public</p>", private=False)
    call = caller(desk.sara)
    number = f"IT-{sent.issue.sequence_id}"
    addresses = [f"requests/{sent.pk}/comments/", f"requests/{number}/", "me/requests/", "me/work-tabs/"]
    before = [call("GET", address).content for address in addresses]
    note = say(desk.omar, sent, body="<p>The supplier is slow.</p>", private=True)
    assert (note.status_code, note.json()["access"], note.json()["pz"]["private"]) == (201, "INTERNAL", True)
    assert [call("GET", address).content for address in addresses] == before
    assert [comment["pz"]["private"] for comment in listed(desk.mona, sent)] == [False, True]

    response = say(desk.sara, sent, body="<p>x</p>", private=True)
    assert refusal(response) == (403, "no_private_notes")
    assert [call("GET", address).content for address in addresses] == before


@pytest.mark.feature("queue")
def test_the_choice_is_never_guessed(desk, sent):  # noqa: F811
    """Plane would make it private, and the framework takes what is missing in a form for "no"."""
    for body in ({}, {"private": None}, {"private": "maybe"}):
        assert refusal(say(desk.omar, sent, body="<p>x</p>", **body)) == (422, "invalid")
    client = Client()
    client.force_login(desk.omar)
    response = client.post(f"/api/pz/requests/{sent.pk}/comments/", {"body": "<p>x</p>"})
    assert refusal(response) == (422, "invalid")
    assert not IssueComment.objects.exists()


def test_what_is_not_understood(desk, sent):  # noqa: F811
    for body in ({}, {"body": ""}, {"body": None}, {"body": "a\x00b"}, {"body": ["x"]}):
        assert refusal(say(desk.sara, sent, private=False, **body)) == (422, "invalid")
    response = say(desk.sara, sent, body='<p><img src="x"></p>', private=False)
    assert refusal(response) == (422, "empty")
    assert response.json()["message"] == "There is nothing to send yet. Write a comment first."


@pytest.mark.feature("access")
def test_a_closed_request_is_unknown(desk, sent, make_user):  # noqa: F811
    """Whatever is sent, and the same as for no request at all."""
    lina = make_user("lina@example.com")
    writing = write(desk.sara, desk.laptop)
    for user, request in ((lina, sent), (lina, uuid.uuid4()), (desk.sara, uuid.uuid4()), (desk.omar, writing)):
        address = f"requests/{getattr(request, 'pk', request)}/comments/"
        assert is_unknown(caller(user)("GET", address))
        for body in ({}, {"body": "<p>x</p>", "private": False}, {"body": "<p>x</p>", "private": True}):
            assert is_unknown(say(user, request, **body)), (user.email, body)


def test_costs_the_same_for_any_number(desk, sent, django_assert_num_queries):  # noqa: F811
    def write_as(*users):
        for user in users:
            comments.add(user, sent.pk, "<p>x</p>", private=False)

    call, address = caller(desk.sara), f"requests/{sent.pk}/comments/"
    write_as(desk.omar)
    call("GET", address)
    with CaptureQueriesContext(connection) as few:
        call("GET", address)
    write_as(desk.sara, desk.mona, desk.omar)
    with django_assert_num_queries(len(few)):
        assert len(call("GET", address).json()["results"]) == 4
