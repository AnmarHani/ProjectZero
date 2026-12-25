# SPDX-License-Identifier: AGPL-3.0-only

"""What a person writes to the people behind the app."""

import smtplib

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from projectzero.core import branding, support
from projectzero.core.mail.settings import failures
from projectzero.core.mail_models import Email
from projectzero.core.views_support import SupportThrottle
from projectzero.tests.unit.test_mail import relay  # noqa: F401

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("email")]

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100


@pytest.fixture(autouse=True)
def nobody_has_written():
    cache.clear()


@pytest.fixture
def sara(workspace, make_user):
    return make_user("sara@example.com", display_name="Sara")


@pytest.fixture
def desk(workspace):
    brand = branding.current()
    brand.support_target = "desk@example.com"
    brand.save()


def write(user, **body):
    client = Client()
    if user:
        client.force_login(user)
    answer = client.post("/api/pz/support/", {"text": "The printer list is empty.", **body})
    return answer.status_code, answer.json() if answer.content else None


def test_a_message_reaches_the_address_of_the_organization(sara, desk, relay):  # noqa: F811
    picture = SimpleUploadedFile("holiday.exe", PNG, "application/x-msdownload")
    assert write(sara, page="/northwind/projects/", picture=picture) == (204, None)
    (_, recipients, email) = relay.sent[0]
    assert recipients == ["desk@example.com"]
    assert email["Reply-To"] == "sara@example.com" and "Sara" in email["Subject"]
    text = email.get_body(("plain",)).get_content()
    assert "The printer list is empty." in text and "sara@example.com" in text
    assert "/northwind/projects/" in email.get_body(("html",)).get_content()
    attached = next(part for part in email.walk() if part.get_content_disposition() == "attachment")
    assert (attached.get_filename(), attached.get_content_type()) == ("picture.png", "image/png")
    assert attached.get_content() == PNG
    kept = Email.objects.get()
    assert (kept.kind, kept.message) == (support.KIND, ""), "nothing of the message stays here"


def test_what_was_written_is_shown_as_text(sara, desk, relay):  # noqa: F811
    write(sara, text="<img src=x onerror=alert(1)>")
    assert "<img src=x" not in relay.sent[0][2].get_body(("html",)).get_content()


@pytest.mark.parametrize("target", ["", "https://example.com/help"])
def test_without_an_address_nothing_is_sent(sara, relay, target):  # noqa: F811
    brand = branding.current()
    brand.support_target = target
    brand.save()
    assert write(sara)[1]["code"] == "no_support_address"
    assert not relay.sent


def test_a_relay_that_refuses_is_said_at_once(sara, desk, relay):  # noqa: F811
    relay.refuse["sendmail"] = smtplib.SMTPException("no")
    status, answer = write(sara)
    assert (status, answer["code"]) == (409, "support_not_sent")
    assert not failures().exists(), "nobody could send it again"


@pytest.mark.parametrize(
    "body",
    [
        {"text": " "},
        {"text": "x" * 5001},
        {"page": "https://example.com/"},
        {"page": "//example.com/"},
        {"page": "/\\example.com/"},
        {"page": "/a\nb"},
        {"picture": SimpleUploadedFile("a.png", b"<svg xmlns='http://www.w3.org/2000/svg'/>", "image/png")},
        {"picture": SimpleUploadedFile("a.png", PNG + b"0" * support.MOST_BYTES, "image/png")},
    ],
)
def test_what_does_not_fit(sara, desk, relay, body):  # noqa: F811
    assert write(sara, **body)[0] in (400, 422)
    assert not relay.sent


def test_only_people_write_and_not_too_often(sara, desk, relay, monkeypatch):  # noqa: F811
    assert write(None)[0] == 401
    monkeypatch.setattr(SupportThrottle, "rate", "2/hour")
    assert [write(sara)[0] for _ in range(3)] == [204, 204, 429]
