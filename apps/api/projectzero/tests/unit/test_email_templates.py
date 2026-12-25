# SPDX-License-Identifier: AGPL-3.0-only

import re
from html import unescape
from pathlib import Path

import pytest
from django.conf import settings
from django.template.loader import get_template, render_to_string

from projectzero.core import branding
from projectzero.core.models import OrgSettings
from projectzero.items import second_names
from plane.bgtasks.email_notification_task import create_payload
from plane.db.models import Label, Project, State
from plane.utils.email import generate_plain_text_from_html

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("branding"), pytest.mark.feature("privacy")]

PLANE = Path(settings.BASE_DIR).parent / "templates" / "emails"
OURS = Path(settings.BASE_DIR).parent / "projectzero" / "templates" / "emails"
READER = "reader@example.com"
LINK = "https://desk.example.com/open/?a=1&b=2"


def activity(field, old, new):
    return {
        "issue_activity": {
            "field": str(field),
            "old_value": str(old),
            "new_value": str(new),
            "activity_time": "2026-12-17T09:00:00Z",
        }
    }


def updates(*activities, comments=()):
    """The context that Plane's `send_email_notification` builds."""
    person = {"avatar_url": "https://files.example.com/a.png", "first_name": "Sara", "last_name": "Ali"}
    data = []
    for changes in create_payload({"sara": list(activities)}).values():
        changes.pop("activity_time")
        data.append({"actor_detail": person, "changes": changes, "activity_time": "09:00 AM"})
    return {
        "data": data,
        "comments": [{"actor_comments": {"new_value": list(comments)}, "actor_detail": person}] if comments else [],
        "summary": "Updates were made to the issue by",
        "actors_involved": 1,
        "issue": {"issue_identifier": "IT-142", "name": "New laptop", "issue_url": LINK},
        "receiver": {"email": READER},
        "issue_url": LINK,
        "project_url": "https://desk.example.com/northwind/projects/1/issues/",
        "workspace": "northwind",
        "project": "IT",
        "user_preference": "https://desk.example.com/northwind/settings/account/notifications/",
        "entity_type": "issue",
    }


# What each Plane task passes to its template.
CONTEXTS = {
    "auth/forgot_password.html": {"first_name": "Sara", "forgot_password_url": LINK, "email": READER},
    "exports/analytics.html": {},
    "invitations/project_invitation.html": {
        "email": READER,
        "first_name": "Sara",
        "project_name": "Website",
        "invitation_url": LINK,
        "current_site": "https://desk.example.com",
    },
    "invitations/workspace_invitation.html": {
        "email": READER,
        "first_name": "Sara",
        "workspace_name": "Northwind",
        "abs_url": LINK,
    },
    "notifications/issue-updates.html": updates(
        activity("state", "Todo", "Done"),
        activity("link", "", "https://elsewhere.example.org/page"),
        comments=["<p>Ready <b>now</b></p>"],
    ),
    "notifications/project_addition.html": {
        "project_name": "Website",
        "workspace_name": "Northwind",
        "email": READER,
        "inviter_first_name": "Sara",
        "project_url": LINK,
    },
    "test_email.html": {},
    "user/email_updated.html": {"email": READER},
    "user/user_activation.html": {"email": READER, "profile_url": LINK},
    "user/user_deactivation.html": {"email": READER, "login_url": "https://desk.example.com/login"},
}


def test_every_plane_template_is_replaced_or_never_sent():
    never_sent = set(re.findall(r"^- `([^`]+)`", (OURS / "NEVER_SENT.md").read_text(), re.M))
    plane = {str(path.relative_to(PLANE)) for path in PLANE.rglob("*.html")}
    assert plane == CONTEXTS.keys() | never_sent
    assert not CONTEXTS.keys() & never_sent
    for name in CONTEXTS:
        assert Path(get_template(f"emails/{name}").origin.name) == OURS / name


@pytest.mark.parametrize("name", CONTEXTS)
@pytest.mark.parametrize(("language", "direction"), [("en", "ltr"), ("ar", "rtl")])
def test_renders_in_the_readers_language_without_outside_addresses(name, language, direction, make_user):
    make_user(READER, language=language)
    if not CONTEXTS[name]:  # Plane does not say who these are for, so the organization's language is used
        OrgSettings.objects.update_or_create(pk=OrgSettings.get().pk, defaults={"default_locale": language})

    html = render_to_string(f"emails/{name}", CONTEXTS[name])

    assert f'<html lang="{language}" dir="{direction}">' in html
    assert "Plane" not in html
    # The logo travels inside the email. A picture on a server would tell that server when the email is opened.
    assert set(re.findall(r'<img[^>]*src="([^"]*)"', html)) <= {f"cid:{branding.LOGO_CID}"}
    addresses = {unescape(address) for address in re.findall(r"https?://[^\s\"'<]+", html)}
    assert addresses <= {LINK}
    if LINK in CONTEXTS[name].values():
        assert LINK in generate_plain_text_from_html(html)


def test_what_people_typed_is_shown_as_text():
    html = render_to_string(
        "emails/notifications/project_addition.html",
        CONTEXTS["notifications/project_addition.html"]
        | {"inviter_first_name": "<b>Sara</b>", "project_name": "{product} & <i>co</i>"},
    )
    assert "<bdi>&lt;b&gt;Sara&lt;/b&gt;</bdi>" in html
    assert "<bdi>{product} &amp; &lt;i&gt;co&lt;/i&gt;</bdi>" in html


@pytest.mark.parametrize(
    ("activities", "expected"),
    [
        ([activity("state", "Todo", "Doing"), activity("state", "Doing", "Done")], ["Status: Done (was Todo)"]),
        ([activity("priority", "none", "urgent")], ["Priority: Urgent (was None)"]),
        ([activity("target_date", None, "2026-12-20")], ["Due date: 2026-12-20"]),
        ([activity("target_date", "2026-12-20", None)], ["Due date: empty (was 2026-12-20)"]),
        (
            [activity("assignees", "", "Omar"), activity("assignees", "", "Lina"), activity("assignees", "Huda", "")],
            ["Assignees: added Omar, Lina", "Assignees: removed Huda"],
        ),
        ([activity("description", "<p>a</p>", "<p>b</p>")], ["The description"]),
        ([activity("a_field_of_next_year", "a", "b")], ["Another detail"]),
        ([activity(None, None, None)], ["Created it"]),
    ],
)
def test_changes_are_told_in_words(activities, expected):
    html = render_to_string("emails/notifications/issue-updates.html", updates(*activities))
    text = [line.strip() for line in generate_plain_text_from_html(html).splitlines() if line.strip()]
    start = text.index("Sara changed:") + 1
    assert text[start : start + len(expected)] == expected
    assert text[start + len(expected)] == "Open IT-142"


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (("state", "Todo", "Done"), "الحالة: مكتمل (القيمة السابقة: للتنفيذ)"),
        # A person typed these two, in one language.
        (("state", "DONE", "Waiting for legal"), "الحالة: Waiting for legal (القيمة السابقة: DONE)"),
        (("state", "Todo", "Shipped"), "الحالة: تم الشحن (القيمة السابقة: للتنفيذ)"),
        (("labels", "", "Urgent purchase"), "شراء عاجل"),
        (("labels", "", "Renamed since"), "Renamed since"),
    ],
)
def test_states_and_labels_are_in_the_readers_language(change, expected, make_user, workspace):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    second_names.put(State.objects.create(name="Shipped", project=project, color="#000"), "تم الشحن")
    second_names.put(Label.objects.create(name="Urgent purchase", project=project), "شراء عاجل")
    make_user(READER, language="ar")
    context = updates(activity(*change)) | {"project_id": project.id}
    html = render_to_string("emails/notifications/issue-updates.html", context)
    assert expected in generate_plain_text_from_html(html)
