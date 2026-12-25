# SPDX-License-Identifier: AGPL-3.0-only

import json
from email import message_from_bytes, policy

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.test import Client
from django.test.client import MULTIPART_CONTENT, encode_multipart

from projectzero.core import branding, i18n
from projectzero.core.audit_models import AuditEntry
from projectzero.core.branding_models import Branding
from projectzero.core.errors import Invalid
from projectzero.core.mail.backend import EmailBackend
from projectzero.core.models import OrgSettings
from projectzero.tests.give import ORG, give
from plane.db.models import FileAsset

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("branding")]

OPEN = "/api/pz/branding/"
SETTINGS = "/api/pz/settings/branding/"
PREVIEW = "/api/pz/settings/branding/preview/"
SHORTCUTS = "/api/pz/home/shortcuts/"

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0h9"/></svg>'
WIKI = {"title_en": "Wiki", "title_ar": "ويكي", "url": "https://wiki.example.com/"}
HOURS = {"title_en": "", "title_ar": "ساعات العمل", "url": "https://example.com/hours"}


@pytest.fixture
def sara(make_user):
    return make_user("sara@example.com")


@pytest.fixture
def client(sara):
    client = Client()
    client.force_login(sara)
    return client


@pytest.fixture
def put(client):
    return lambda **values: client.put(SETTINGS, json.dumps(values), "application/json")


@pytest.fixture
def upload(client):
    """A form, as the page sends it when there are files."""

    def send(**values):
        files = {
            key: SimpleUploadedFile(f"{key}.svg", value, "image/svg+xml") if isinstance(value, bytes) else value
            for key, value in values.items()
        }
        return client.put(SETTINGS, encode_multipart("BoUnDaRyStRiNg", files), MULTIPART_CONTENT)

    return send


@pytest.fixture
def allowed(sara):
    give(sara, ["org.settings.manage"], ORG)


def test_before_anyone_has_changed_it():
    brand = branding.current()
    assert (brand.product_name, brand.primary_color, brand.logo_light, brand.version) == ("ProjectZero", None, None, 0)
    assert (brand.support_label, brand.support_target, brand.help_links, brand.home_shortcuts) == ("", "", [], [])
    assert not Branding.objects.exists()


def test_a_visitor_gets_the_look_and_nothing_else(put, allowed, workspace, sara, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "1.5.2")
    put(
        product_name="Northwind Desk",
        primary_color="#7a1f3d",
        support_label="IT help",
        support_target="help@example.com",
        help_links=[WIKI, HOURS],
        home_shortcuts=[WIKI],
    )
    answer = Client().get(OPEN)
    assert answer.status_code == 200
    body = answer.json()
    assert body.pop("tokens") == branding.current().tokens
    assert body == {
        "product_name": "Northwind Desk",
        "logo_light_url": None,
        "logo_dark_url": None,
        "favicon_url": None,
        "primary_color": "#7A1F3D",
        "support": {"label": "IT help", "target": "help@example.com"},
        "help_links": [
            {"title": {"en": "Wiki", "ar": "ويكي", "label": "Wiki"}, "url": "https://wiki.example.com/"},
            {"title": {"en": "", "ar": "ساعات العمل", "label": "ساعات العمل"}, "url": "https://example.com/hours"},
        ],
        "version": 1,
        "app_version": "1.5.2",
        "source_url": branding.SOURCE_URL,
    }
    for private in (str(workspace.id), workspace.slug, str(sara.id), sara.email, "id"):
        assert f'"{private}"' not in answer.content.decode()


def test_a_kept_copy_is_good_until_something_changes(put, allowed):
    def tag():
        answer = Client().get(OPEN)
        assert answer["Cache-Control"] == "public, max-age=60"
        # A shared cache must keep the answer in one person's language apart from the next person's.
        assert "Cookie" in answer["Vary"]
        return answer["ETag"]

    tags = [tag()]
    assert Client().get(OPEN, headers={"If-None-Match": tags[0]}).status_code == 304
    for version, name in enumerate(("One", "Two"), 1):
        assert put(product_name=name).json()["version"] == version
        assert Client().get(OPEN, headers={"If-None-Match": tags[-1]}).status_code == 200
        tags.append(tag())
    OrgSettings.objects.filter(id=OrgSettings.get().id).update(source_url="https://code.example.com/")
    tags.append(tag())
    assert len(set(tags)) == 4
    put(product_name="Two")
    assert Branding.objects.get().version == 2


def test_a_whole_office_behind_one_address_can_open_the_sign_in_page():
    assert {Client().get(OPEN).status_code for _ in range(40)} == {200}


def test_saving_answers_with_the_row(put, client, allowed):
    answer = put(
        product_name="Desk", help_links=[WIKI], home_shortcuts=[HOURS], support_target="https://help.example.com"
    )
    body = {**answer.json()}
    assert body.pop("tokens")["light"]["--bg-accent-primary"] == "#0B6B6B"
    assert body == {
        "product_name": "Desk",
        "logo_light_url": None,
        "logo_dark_url": None,
        "favicon_url": None,
        "primary_color": "#0B6B6B",
        "support_label": "",
        "support_target": "https://help.example.com",
        "help_links": [WIKI],
        "home_shortcuts": [HOURS],
        "version": 1,
        "warning": None,
        "suggested_color": None,
    }
    assert client.get(SETTINGS).json() == answer.json()


@pytest.mark.feature("branding")
def test_a_pale_colour_is_saved_with_a_warning(put, client, allowed):
    body = put(primary_color="#F5B400").json()
    assert (body["primary_color"], body["warning"], body["suggested_color"]) == ("#F5B400", "low_contrast", "#906800")
    assert branding.current().primary_color == "#F5B400"
    assert put(primary_color=None).json()["primary_color"] == "#0B6B6B"


@pytest.mark.feature("branding")
def test_a_preview_calculates_the_same_and_saves_nothing(put, client, allowed):
    preview = client.post(PREVIEW, {"primary_color": "#F5B400"}, "application/json")
    assert preview.status_code == 200
    assert not Branding.objects.exists()
    saved = put(primary_color="#F5B400").json()
    assert preview.json() == {key: saved[key] for key in ("tokens", "warning", "suggested_color")}
    assert client.post(PREVIEW, {"primary_color": "red"}, "application/json").status_code == 422
    assert client.post(PREVIEW, {}, "application/json").status_code == 422


@pytest.mark.parametrize(
    "wrong",
    [
        {"product_name": ""},
        {"product_name": "Desk\r\nBcc: all@example.com"},
        {"product_name": "x" * 65},
        {"primary_color": "teal"},
        {"primary_color": "#0B6B6B;x"},
        {"support_target": "javascript:alert(1)"},
        {"support_target": "http://help.example.com"},
        {"support_target": "ask Sara"},
        {"help_links": [{**WIKI, "url": "http://wiki.example.com"}]},
        {"help_links": [{**WIKI, "url": "javascript:alert(1)"}]},
        {"help_links": [{**WIKI, "title_en": "", "title_ar": " "}]},
        {"help_links": [WIKI] * 9},
        {"help_links": "wiki"},
        {"home_shortcuts": [{**WIKI, "url": "//example.com"}]},
        {"logo_light": "https://example.com/logo.png"},
    ],
)
def test_what_is_refused(put, upload, allowed, wrong):
    answer = put(**wrong)
    assert answer.status_code == 422
    assert list(answer.json()["details"]["fields"]) == list(wrong)
    assert not Branding.objects.exists()


def test_only_those_who_manage_the_settings_change_it(put, client, upload):
    assert put(product_name="Mine").status_code == 403
    assert upload(logo_light=PNG).status_code == 403
    assert client.get(SETTINGS).status_code == 403
    assert client.post(PREVIEW, {"primary_color": "#F5B400"}, "application/json").status_code == 403
    for address in (SETTINGS, SHORTCUTS):
        assert Client().get(address).status_code == 401
    assert client.get(OPEN).status_code == 200


def test_the_three_images(upload, allowed):
    body = upload(
        logo_light=PNG, favicon=SVG, product_name="Desk", help_links=json.dumps([WIKI]), home_shortcuts="[]"
    ).json()
    assert (body["product_name"], body["help_links"]) == ("Desk", [WIKI])
    assert body["logo_light_url"] == "/api/pz/branding/files/logo_light?v=1"
    assert (body["logo_dark_url"], body["favicon_url"]) == (None, "/api/pz/branding/files/favicon?v=1")

    # It came with the name and the type of an SVG.
    png = Client().get(body["logo_light_url"])
    assert (png.status_code, png.content, png["Content-Type"]) == (200, PNG, "image/png")
    svg = Client().get(body["favicon_url"])
    assert (svg.content, svg["Content-Type"]) == (SVG, "image/svg+xml; charset=utf-8")
    for answer in (png, svg):
        assert answer["Content-Security-Policy"] == "sandbox"
        assert answer["X-Content-Type-Options"] == "nosniff"
        assert answer["Cache-Control"] == "public, max-age=60"
    assert Client().get(body["favicon_url"], headers={"If-None-Match": svg["ETag"]}).status_code == 304

    body = upload(logo_light=SVG).json()
    assert body["logo_light_url"] == "/api/pz/branding/files/logo_light?v=2"
    assert Client().get(body["logo_light_url"]).content == SVG
    assert upload(logo_light="").json()["logo_light_url"] is None
    assert Client().get("/api/pz/branding/files/logo_light").status_code == 404
    assert FileAsset.objects.count() == 1  # the favicon


def test_the_address_of_the_files_serves_nothing_else(upload, allowed):
    upload(logo_light=PNG)
    file = FileAsset.objects.get()
    for end in (file.id, file.asset.name, "version", "logo_light/..", "..%2Flogo_light", "primary_color", ""):
        assert Client().get(f"/api/pz/branding/files/{end}").status_code == 404
    assert Client().get(f"/api/assets/v2/static/{file.id}/").status_code == 400


def test_plane_has_no_way_to_the_files(upload, allowed, client, workspace, sara):
    """Plane lets whoever uploaded a file change what it says about its type."""
    upload(logo_light=PNG)
    file = FileAsset.objects.get()
    for address in (f"/api/assets/v2/workspaces/{workspace.slug}/{file.id}/", f"/api/assets/v2/user-assets/{file.id}/"):
        for method in ("patch", "delete"):
            answer = getattr(client, method)(address, {"attributes": {"type": "text/html"}}, "application/json")
            assert answer.status_code >= 400
    file.refresh_from_db()
    assert (file.attributes, file.deleted_at) == ({"type": "image/png"}, None)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (PNG + b"\x00" * 2 * 1024 * 1024, "logo_too_large"),
        (b"GIF89a" + b"\x00" * 100, "logo_wrong_type"),
        (b"<html><script>alert(1)</script></html>", "logo_wrong_type"),
        (SVG.replace(b"<path", b"<script/><path"), "logo_unsafe"),
    ],
)
def test_files_that_are_refused(upload, allowed, data, code):
    answer = upload(logo_dark=data, product_name="Desk")
    assert answer.status_code == 422
    body = answer.json()
    assert (body["code"], body["details"]["field"]) == (code, "logo_dark")
    assert body["message"] == i18n.t(f"branding.{code}", "en", **body["details"])
    assert not Branding.objects.exists() and not FileAsset.objects.exists()


def test_a_file_that_is_too_large_is_not_read():
    class Upload:
        size = branding.MB + 1

        def read(self):
            raise AssertionError("read")

    with pytest.raises(Invalid) as refusal:
        branding.read_upload(Upload())
    assert refusal.value.details == {"size": 1.1, "limit": 1}


def test_the_log_tells_what_changed(put, upload, allowed):
    put(product_name="Desk", support_target="sara@example.com", help_links=[WIKI])
    upload(logo_light=PNG)
    put(product_name="Desk")
    first, second = AuditEntry.objects.filter(action="branding.changed").order_by("at")
    assert (first.before, first.after) == (
        {"product_name": "ProjectZero", "support_target": False, "help_links": []},
        {"product_name": "Desk", "support_target": True, "help_links": [WIKI]},
    )
    assert (second.before, second.after) == ({"logo_light": False}, {"logo_light": True})


@pytest.mark.feature("branding")
def test_shortcuts_come_in_the_readers_language(put, allowed, make_user):
    put(home_shortcuts=[WIKI, HOURS])
    reader = Client()
    reader.force_login(make_user("huda@example.com", language="ar"))
    assert reader.get(SHORTCUTS).json() == {
        "results": [
            {"title": "ويكي", "url": "https://wiki.example.com/"},
            {"title": "ساعات العمل", "url": "https://example.com/hours"},
        ]
    }


@pytest.fixture
def sent(monkeypatch):
    """Send an email as Plane does, and get it as the mail server does."""
    raws = []
    monkeypatch.setattr(EmailBackend, "deliver", lambda self, email, raw, recipients: raws.append(raw))

    def send(only_text=False):
        html = render_to_string("emails/user/user_activation.html", {"email": "reader@example.com", "profile_url": "/"})
        message = EmailMultiAlternatives("Welcome to Plane", "Text", "desk@example.com", ["reader@example.com"])
        if not only_text:
            message.attach_alternative(html, "text/html")
            message.attach("numbers.csv", "a,b", "text/csv")
        EmailBackend("relay.example.com").send_messages([message])
        return message_from_bytes(raws.pop(), policy=policy.default)

    return send


@pytest.mark.feature("branding")
def test_emails_carry_the_logo(upload, allowed, sent):
    upload(logo_light=PNG, product_name="Northwind")
    message = sent()
    html = message.get_body(("html",)).get_content()
    assert '<img src="cid:projectzero-logo" alt="Northwind"' in html
    assert html.count("<img") == 1 and "url(" not in html and "http" not in html
    [image] = [part for part in message.walk() if part.get_content_maintype() == "image"]
    assert (image["Content-ID"], image.get_content_disposition()) == ("<projectzero-logo>", "inline")
    assert image.get_content() == PNG
    kinds = [part.get_content_type() for part in message.walk()]
    assert kinds == [
        "multipart/mixed",
        "multipart/alternative",
        "text/plain",
        "multipart/related",
        "text/html",
        "image/png",
        "text/csv",
    ]


def test_emails_carry_our_logo_until_there_is_another_or_another_name(put, allowed, sent):
    message = sent()
    [image] = [part for part in message.walk() if part.get_content_maintype() == "image"]
    assert image.get_content() == branding.OWN_LOGO.read_bytes()
    put(product_name="Northwind")
    html = sent().get_body(("html",)).get_content()
    assert "<img" not in html and "Northwind</p>" in html


def test_emails_show_the_name_when_mail_programs_cannot_show_the_logo(upload, allowed, sent):
    upload(logo_light=SVG, product_name="Northwind")
    message = sent()
    html = message.get_body(("html",)).get_content()
    assert "<img" not in html and "Northwind</p>" in html
    assert not [part for part in message.walk() if part.get_content_maintype() == "image"]


def test_an_email_is_sent_also_when_the_logo_cannot_be_read(upload, allowed, sent, monkeypatch):
    upload(logo_light=PNG)
    monkeypatch.setattr(branding, "read_file", lambda asset: 1 / 0)
    assert 'alt="ProjectZero"' in sent().get_body(("html",)).get_content()


def test_a_name_with_signs_does_not_stop_the_emails(put, allowed, sent):
    put(product_name=r"Desk \1 & Söhne")
    message = sent(only_text=True)
    assert message["From"].addresses[0].display_name == r"Desk \1 & Söhne"
    assert message["Subject"] == r"Welcome to Desk \1 & Söhne"
