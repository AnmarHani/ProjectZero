# SPDX-License-Identifier: AGPL-3.0-only
# ruff: noqa: F811 (the fixtures of the connection tests are imported, and pytest passes them by name)

import json

import httpx
import pytest
from django.test import Client
from django.utils import timezone

from projectzero.core import i18n
from projectzero.core.audit_models import AuditEntry
from projectzero.items.calendly import connection
from projectzero.items.calendly_models import CalendlyLink
from projectzero.tests.contract.test_calendly_connection import (  # noqa: F401
    CALENDLY,
    HOST,
    JSON,
    ORGANIZATION,
    TOKEN,
    admin,
    calendly,
    call,
)
from projectzero.tests.give import ORG, give
from plane.db.models import Notification, Project

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("meetings")]

EVENT_TYPES = f"{CALENDLY}event-types/"
LINKS = f"{CALENDLY}links/"
INTRO, WORKSHOP, OLD = (f"{HOST}/event_types/{code}" for code in ("INTRO1", "WORKSHOP2", "OLD3"))


def event_type(address, name, owner="Omar in Calendly", **more):
    return {"uri": address, "name": name, "profile": {"name": owner}, "kind": "solo", "active": True, **more}


ROWS = [
    event_type(WORKSHOP, "Workshop", kind="group", active=False),
    event_type(INTRO, "Intro call"),
    event_type(OLD, "Old demo", deleted_at="2026-11-01T10:00:00Z"),
    # Not one of Calendly's addresses, so left out.
    event_type("https://calendly.example/event_types/X", "Elsewhere"),
]


def listing(rows, token=None):
    return httpx.Response(200, json={"collection": rows, "pagination": {"next_page_token": token}})


@pytest.fixture
def connected(call, calendly):
    assert call("PUT", CALENDLY, {"token": TOKEN}).status_code == 200
    calendly.answers["/event_types"] = listing(ROWS)
    calendly.requests.clear()
    return calendly


@pytest.fixture
def projects(workspace):
    def make(name, code, **columns):
        return Project.objects.create(name=name, identifier=code, workspace=workspace, network=0, **columns)

    return {
        "sales": make("Sales", "SAL"),
        "support": make("Support", "SUP"),
        "old": make("Old office", "OLD", archived_at=timezone.now()),
    }


@pytest.fixture
def managers(make_user, projects):
    """Lina manages Sales and Omar manages Support. Lina reads Arabic."""
    lina = make_user("lina@example.com", first_name="Lina", display_name="Lina", language="ar")
    omar = make_user("omar@example.com", first_name="Omar", display_name="Omar")
    give(lina, "manager", {"project": projects["sales"].id})
    give(omar, "manager", {"project": projects["support"].id})
    return {"lina": lina, "omar": omar}


def notices(person):
    return [row.data["pz"] for row in Notification.objects.filter(receiver=person).order_by("created_at")]


def project(made):
    return {"id": str(made.id), "label": made.name, "archived": made.archived_at is not None}


def test_only_who_manages_meetings_lists_and_links(workspace, make_user, connected, projects):
    browser = Client()
    browser.force_login(make_user("sara@example.com"))
    assert browser.get(EVENT_TYPES).status_code == 403
    body = json.dumps({"event_type": INTRO, "project": str(projects["sales"].id)})
    assert browser.put(LINKS, body, **JSON).status_code == 403
    assert connected.requests == [] and not CalendlyLink.objects.exists()


def test_the_list_joins_calendlys_event_types_with_the_links(call, connected, projects):
    CalendlyLink.objects.create(event_type=OLD, name="Old demo", project=projects["sales"])

    shown = call("GET", EVENT_TYPES).json()

    assert shown["problem"] is None
    assert shown["results"] == [
        {
            "uri": INTRO,
            "name": "Intro call",
            "owner": "Omar in Calendly",
            "kind": "solo",
            "active": True,
            "gone": False,
            "project": None,
        },
        # Deleted in Calendly: listed only because a link still points at it.
        {
            "uri": OLD,
            "name": "Old demo",
            "owner": "Omar in Calendly",
            "kind": "solo",
            "active": True,
            "gone": True,
            "project": project(projects["sales"]),
        },
        {
            "uri": WORKSHOP,
            "name": "Workshop",
            "owner": "Omar in Calendly",
            "kind": "group",
            "active": False,
            "gone": False,
            "project": None,
        },
    ]
    # The archived project is not offered.
    assert shown["projects"] == [
        {"id": str(projects["sales"].id), "label": "Sales"},
        {"id": str(projects["support"].id), "label": "Support"},
    ]
    [asked] = connected.requests
    assert (asked.url.path, asked.url.params["organization"]) == ("/event_types", ORGANIZATION)
    assert asked.headers["Authorization"] == f"Bearer {TOKEN}"


def test_a_link_that_calendly_no_longer_lists_is_shown_as_gone(call, connected, projects):
    CalendlyLink.objects.create(
        event_type=f"{HOST}/event_types/GONE4", name="Gone", owner="Huda", project=projects["old"]
    )

    [gone] = [row for row in call("GET", EVENT_TYPES).json()["results"] if row["gone"]]
    assert gone == {
        "uri": f"{HOST}/event_types/GONE4",
        "name": "Gone",
        "owner": "Huda",
        "kind": "",
        "active": None,
        "gone": True,
        "project": project(projects["old"]),
    }


def test_a_link_to_a_deleted_project_is_not_shown(call, connected, projects):
    CalendlyLink.objects.create(event_type=INTRO, name="Intro call", project=projects["support"])
    Project.objects.filter(id=projects["support"].id).update(deleted_at=timezone.now())

    [intro] = [row for row in call("GET", EVENT_TYPES).json()["results"] if row["uri"] == INTRO]
    assert intro["project"] is None


def test_every_page_is_read(call, connected):
    pages = {None: listing([ROWS[1]], token="next-PAGE_1="), "next-PAGE_1=": listing([ROWS[0]])}
    connected.answers["/event_types"] = lambda request: pages[request.url.params.get("page_token")]

    names = [row["name"] for row in call("GET", EVENT_TYPES).json()["results"]]
    assert names == ["Intro call", "Workshop"]
    assert [request.url.params.get("page_token") for request in connected.requests] == [None, "next-PAGE_1="]


@pytest.mark.parametrize(
    "answer",
    [
        listing(ROWS, token="../users/me"),
        listing("not a list"),
        httpx.Response(200, json={"collection": [], "pagination": "nothing"}),
    ],
)
def test_a_list_that_is_not_one_is_no_answer(call, connected, answer):
    connected.answers["/event_types"] = answer
    shown = call("GET", EVENT_TYPES).json()
    assert (shown["results"], shown["problem"]) == ([], "no_answer")


@pytest.mark.feature("meetings")
def test_linking_moving_and_removing_tell_the_managers_and_record_ids_only(call, admin, connected, projects, managers):
    sales, support = str(projects["sales"].id), str(projects["support"].id)
    lina, omar = managers["lina"], managers["omar"]
    # The person who links is told nothing, even as a manager.
    give(admin, "manager", {"project": projects["sales"].id})

    linked = call("PUT", LINKS, {"event_type": INTRO, "project": sales})
    assert linked.status_code == 200
    assert linked.json() == {
        "uri": INTRO,
        "name": "Intro call",
        "owner": "Omar in Calendly",
        "kind": "solo",
        "active": True,
        "gone": False,
        "project": project(projects["sales"]),
    }
    assert notices(admin) == [] and notices(omar) == []
    [told] = notices(lina)
    arabic = {"project": "Sales", "admin": admin.display_name, "type": "Intro call"}
    assert told["kind"] == "meetings.linked"
    assert told["title"] == i18n.t("calendly.linked_title", "ar", **arabic)
    assert told["text"] == i18n.t("calendly.linked_text", "ar", **arabic)

    # The same project again changes nothing.
    call("PUT", LINKS, {"event_type": INTRO, "project": sales})
    assert len(notices(lina)) == 1

    moved = call("PUT", LINKS, {"event_type": INTRO, "project": support}).json()
    assert moved["project"]["id"] == support
    assert [each["kind"] for each in notices(lina)] == ["meetings.linked", "meetings.unlinked"]
    [told] = notices(omar)
    assert (told["kind"], told["title"]) == ("meetings.linked", "Calendly meetings now arrive in Support.")

    removed = call("PUT", LINKS, {"event_type": INTRO, "project": None})
    assert removed.json()["project"] is None and removed.json()["name"] == "Intro call"
    assert [each["kind"] for each in notices(omar)] == ["meetings.linked", "meetings.unlinked"]
    assert notices(omar)[1]["text"] == (
        f'{admin.display_name} removed the link of the event type "Intro call". '
        "Meetings already here stay and can be changed here."
    )
    assert not CalendlyLink.objects.exists()

    entries = AuditEntry.objects.filter(action="calendly.link_changed").order_by("at")
    assert [(entry.before, entry.after) for entry in entries] == [
        ({"event_type": INTRO, "project": None}, {"event_type": INTRO, "project": sales}),
        ({"event_type": INTRO, "project": sales}, {"event_type": INTRO, "project": support}),
        ({"event_type": INTRO, "project": support}, {"event_type": INTRO, "project": None}),
    ]
    assert all(entry.actor_id == admin.id for entry in entries)
    assert "Intro call" not in json.dumps([[entry.before, entry.after] for entry in entries])


def test_removing_a_link_that_is_not_there_changes_nothing(call, connected):
    removed = call("PUT", LINKS, {"event_type": INTRO, "project": None})
    assert removed.status_code == 200 and removed.json()["project"] is None
    assert not AuditEntry.objects.filter(action="calendly.link_changed").exists()
    assert connected.requests == []


def test_an_archived_project_keeps_its_link(call, connected, projects):
    sales = projects["sales"]
    assert call("PUT", LINKS, {"event_type": INTRO, "project": str(sales.id)}).status_code == 200
    sales.archived_at = timezone.now()
    sales.save(update_fields=["archived_at"])
    [intro] = [row for row in call("GET", EVENT_TYPES).json()["results"] if row["uri"] == INTRO]
    assert intro["project"] == project(sales)
    assert call("PUT", LINKS, {"event_type": INTRO, "project": None}).status_code == 200


def test_an_archived_project_is_not_a_new_destination(call, connected, projects):
    connected.requests.clear()
    response = call("PUT", LINKS, {"event_type": INTRO, "project": str(projects["old"].id)})
    assert response.status_code == 404 and not connected.requests
    assert not CalendlyLink.objects.exists()


@pytest.mark.parametrize(
    "address", [OLD, f"{HOST}/event_types/NOTTHERE", "https://calendly.example/event_types/X", "x"]
)
def test_an_event_type_that_calendly_does_not_have_is_refused(call, connected, projects, address):
    answer = call("PUT", LINKS, {"event_type": address, "project": str(projects["sales"].id)})
    assert answer.status_code == 422
    assert answer.json()["code"] == "unknown_event_type"
    assert not CalendlyLink.objects.exists()


def test_a_project_the_person_may_not_name_is_not_found(workspace, make_user, connected, projects):
    """Without `org.access.manage`, the projects one can read. Calendly is not asked about one that cannot be named."""
    noor = make_user("noor@example.com", first_name="Noor")
    give(noor, ["org.meetings.manage"], ORG)
    give(noor, "editor", {"project": projects["sales"].id})
    browser = Client()
    browser.force_login(noor)

    shown = browser.get(EVENT_TYPES).json()
    assert shown["projects"] == [{"id": str(projects["sales"].id), "label": "Sales"}]

    connected.requests.clear()
    for target in (projects["support"].id, "6f1d1e2a-0000-4000-8000-000000000000"):
        body = json.dumps({"event_type": INTRO, "project": str(target)})
        assert browser.put(LINKS, body, **JSON).status_code == 404
    assert connected.requests == [] and not CalendlyLink.objects.exists()

    body = json.dumps({"event_type": INTRO, "project": str(projects["sales"].id)})
    assert browser.put(LINKS, body, **JSON).status_code == 200


def test_when_calendly_cannot_be_read_the_saved_links_are_shown(call, connected, projects):
    call("PUT", LINKS, {"event_type": INTRO, "project": str(projects["sales"].id)})
    connected.answers["/event_types"] = httpx.Response(401, json={"title": "Unauthenticated"})

    shown = call("GET", EVENT_TYPES).json()
    assert shown["problem"] == "token_refused"
    assert shown["results"] == [
        {
            "uri": INTRO,
            "name": "Intro call",
            "owner": "Omar in Calendly",
            "kind": "",
            "active": None,
            "gone": False,
            "project": project(projects["sales"]),
        }
    ]

    refused = call("PUT", LINKS, {"event_type": WORKSHOP, "project": str(projects["sales"].id)})
    assert refused.status_code == 422
    assert (refused.json()["code"], refused.json()["details"]) == ("calendly_unreadable", {"problem": "token_refused"})

    # A link can still be removed.
    assert call("PUT", LINKS, {"event_type": INTRO, "project": None}).json()["project"] is None


def test_the_saved_names_follow_calendly(call, connected, projects):
    call("PUT", LINKS, {"event_type": INTRO, "project": str(projects["sales"].id)})
    connected.answers["/event_types"] = listing([event_type(INTRO, "First call", owner="Huda")])

    call("GET", EVENT_TYPES)
    link = CalendlyLink.objects.get()
    assert (link.name, link.owner) == ("First call", "Huda")


@pytest.mark.parametrize("action", ["read", "link"])
def test_delayed_event_type_metadata_is_discarded_after_replacement(call, connected, projects, admin, action):
    original = CalendlyLink.objects.create(event_type=INTRO, name="Original", project=projects["sales"])

    def replace(request):
        del connected.answers["/event_types"]
        connection.connect(admin, "new-credential")
        return listing([event_type(INTRO, "Outdated")])

    connected.answers["/event_types"] = replace
    if action == "read":
        answer = call("GET", EVENT_TYPES).json()
        assert answer["problem"] == "no_answer"
        assert [row["name"] for row in answer["results"]] == ["Original"]
    else:
        answer = call("PUT", LINKS, {"event_type": INTRO, "project": str(projects["support"].id)})
        assert answer.status_code == 409
    original.refresh_from_db()
    assert original.project_id == projects["sales"].id and original.name == "Original"


def test_nothing_is_listed_or_linked_before_calendly_is_connected(call, calendly, projects):
    shown = call("GET", EVENT_TYPES).json()
    assert (shown["results"], shown["problem"]) == ([], "not_connected")
    answer = call("PUT", LINKS, {"event_type": INTRO, "project": str(projects["sales"].id)})
    assert (answer.status_code, answer.json()["code"]) == (409, "calendly_not_connected")
    assert calendly.requests == []


@pytest.mark.feature("meetings")
def test_disconnecting_removes_every_link_and_tells_the_managers(call, connected, projects, managers):
    call("PUT", LINKS, {"event_type": INTRO, "project": str(projects["sales"].id)})
    call("PUT", LINKS, {"event_type": WORKSHOP, "project": str(projects["support"].id)})

    assert call("DELETE", CALENDLY).status_code == 204

    assert not CalendlyLink.objects.exists()
    assert [each["kind"] for each in notices(managers["lina"])] == ["meetings.linked", "meetings.unlinked"]
    assert [each["kind"] for each in notices(managers["omar"])] == ["meetings.linked", "meetings.unlinked"]
    removed = AuditEntry.objects.filter(action="calendly.link_changed", after__project=None)
    assert {entry.before["event_type"] for entry in removed} == {INTRO, WORKSHOP}
    assert AuditEntry.objects.filter(action="calendly.disconnected").count() == 1
