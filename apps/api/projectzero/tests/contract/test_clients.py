# SPDX-License-Identifier: AGPL-3.0-only

import json
import uuid
from types import SimpleNamespace

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client as WebClient
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart

from projectzero.core.audit_models import AuditEntry
from projectzero.core.errors import Invalid
from projectzero.ins import cards
from projectzero.ins import spec as card_spec
from projectzero.items import query
from projectzero.org.access import scoped
from projectzero.proj.client_models import Client, ClientProject, Contact
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import ORG, give
from projectzero.tests.office import make_project
from plane.db.models import FileAsset, Issue

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("clients")]

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
HANA = {
    "name": "Hana Saleh",
    "role": "Buyer",
    "email": "hana@northwind.example",
    "phone": "+966 11 555 0101",
    "note": "",
}
OMAR = {"name": "Omar Ali", "role": "", "email": "", "phone": "", "note": "Mornings only"}


@pytest.fixture
def office(workspace, make_user):
    """Huda manages clients. Mona manages the website project and Sara edits it. Kamal manages the app, and Lina edits
    it and nothing else."""
    web, app = make_project(workspace, "Website", "WEB"), make_project(workspace, "App", "APP")
    huda, mona, sara, kamal, lina = (
        make_user(f"{name.lower()}@office.example", display_name=name)
        for name in ("Huda", "Mona", "Sara", "Kamal", "Lina")
    )
    give(huda, "admin", ORG)
    give(mona, "manager", {"project": web.id})
    give(sara, "editor", {"project": web.id})
    give(kamal, "manager", {"project": app.id})
    give(lina, "editor", {"project": app.id})
    return SimpleNamespace(web=web, app=app, huda=huda, mona=mona, sara=sara, kamal=kamal, lina=lina)


def made(office, name="Northwind", **more):
    answer = caller(office.huda)("POST", "clients/", {"name": name, **more})
    assert answer.status_code == 201, answer.content
    return answer.json()


def link(office, client, *projects):
    """By the manager of each project. Whoever manages clients but cannot open a project does not find it."""
    for project in projects:
        by = office.mona if project == office.web else office.kamal
        answer = caller(by)("PUT", f"projects/{project.id}/clients/", {"clients": [client["id"]]})
        assert answer.status_code == 200, answer.content


def test_a_client_from_first_to_last(office):
    call = caller(office.huda)
    assert call("GET", "clients/").json() == {"results": [], "can": ["manage"]}
    client = made(office, notes="Pays on the 1st.", contacts=[HANA, OMAR])
    assert client == {
        "id": client["id"],
        "name": "Northwind",
        "logo_url": None,
        "archived_at": None,
        "notes": "Pays on the 1st.",
        "contacts": [HANA, OMAR],
        "projects": [],
        "has_projects": False,
        "reports": [],
        "can": ["manage"],
    }
    address = f"clients/{client['id']}/"
    assert call("GET", address).json() == client
    row = {"id": client["id"], "name": "Northwind", "logo_url": None, "archived_at": None, "projects": 0, "contacts": 2}
    assert call("GET", "clients/").json()["results"] == [row]

    changed = call("PATCH", address, {"name": "Northwind Trading", "contacts": [OMAR]}).json()
    assert (changed["name"], changed["notes"], changed["contacts"]) == ("Northwind Trading", "Pays on the 1st.", [OMAR])
    assert call("DELETE", address).status_code == 204
    assert not Client.objects.exists() and not Contact.objects.exists()
    assert call("GET", address).status_code == 404


def test_takes_only_what_it_understands(office):
    call = caller(office.huda)
    for wrong in (
        {},
        {"name": ""},
        {"name": "x" * 121},
        {"name": "N", "notes": "x" * 5001},
        {"name": "N", "contacts": [{"name": ""}]},
        {"name": "N", "contacts": [{"name": "Hana", "email": "not an address"}]},
        {"name": "N", "contacts": [{"name": "Hana", "phone": "call me"}]},
        {"name": "N", "contacts": [HANA] * 51},
    ):
        assert refusal(call("POST", "clients/", wrong)) == (422, "invalid"), wrong
    assert not Client.objects.exists()


def test_others_read_a_client_through_its_projects_only(office):
    client = made(office, contacts=[HANA])
    address = f"clients/{client['id']}/"
    for someone in (office.mona, office.sara, office.lina):
        assert caller(someone)("GET", address).status_code == 404, "no project of it yet"
        assert caller(someone)("GET", "clients/").json() == {"results": [], "can": []}
    link(office, client, office.web, office.app)
    Issue.objects.create(project=office.web, name="Home page", state=office.web.states["completed"])
    Issue.objects.create(project=office.web, name="Contact form", state=office.web.states["started"])
    Issue.objects.create(project=office.web, name="Old idea", state=office.web.states["cancelled"])

    seen = caller(office.sara)("GET", address).json()
    assert [(each["identifier"], each["progress"]) for each in seen["projects"]] == [("WEB", {"done": 1, "total": 2})]
    assert (seen["contacts"], seen["can"]) == ([HANA], [])
    assert [each["identifier"] for each in caller(office.lina)("GET", address).json()["projects"]] == ["APP"]
    huda = caller(office.huda)("GET", address).json()
    assert (huda["projects"], huda["has_projects"], huda["contacts"]) == ([], True, [HANA]), "she opens no project"
    assert caller(office.sara)("GET", "clients/").json()["results"][0]["projects"] == 1


def test_only_its_managers_change_a_client(office):
    client = made(office)
    link(office, client, office.web)
    address = f"clients/{client['id']}/"
    call = caller(office.mona)
    for method, path, body in (
        ("POST", "clients/", {"name": "Mine"}),
        ("PATCH", address, {"name": "Mine"}),
        ("DELETE", address, None),
        ("POST", f"{address}archive/", None),
        ("POST", f"{address}restore/", None),
        ("DELETE", f"{address}logo/", None),
    ):
        assert call(method, path, body).status_code == 403, (method, path)
    assert Client.objects.get().name == "Northwind"
    for path in (address, f"{address}archive/", f"clients/{uuid.uuid4()}/"):
        assert caller(office.lina)("POST" if "archive" in path else "PATCH", path, {}).status_code == 404


def test_a_project_has_several_clients_and_a_client_several_projects(office):
    north, south = made(office), made(office, "Southwind")
    put = caller(office.mona)
    path = f"projects/{office.web.id}/clients/"
    assert put("GET", path).json() == {"clients": [], "can": ["set"]}
    assert [each["name"] for each in put("GET", "clients/choices/").json()["results"]] == ["Northwind", "Southwind"]
    answer = put("PUT", path, {"clients": [north["id"], south["id"]]})
    assert [each["name"] for each in answer.json()["clients"]] == ["Northwind", "Southwind"]
    link(office, north, office.app)
    assert ClientProject.objects.count() == 3
    assert caller(office.sara)("GET", path).json()["can"] == [], "an editor sees them and cannot change them"
    assert caller(office.sara)("PUT", path, {"clients": []}).status_code == 403
    assert caller(office.sara)("GET", "clients/choices/").status_code == 403
    assert caller(office.lina)("GET", path).status_code == 404
    assert put("PUT", path, {"clients": [south["id"]]}).status_code == 200
    assert sorted(ClientProject.objects.values_list("client__name", "project__identifier")) == [
        ("Northwind", "APP"),
        ("Southwind", "WEB"),
    ]


def test_archive_never_delete_while_it_has_projects(office):
    client = made(office)
    link(office, client, office.web)
    call, address = caller(office.huda), f"clients/{client['id']}/"
    assert refusal(call("DELETE", address)) == (409, "client_has_projects")
    archived = call("POST", f"{address}archive/").json()
    assert archived["archived_at"] is not None
    assert call("GET", "clients/").json()["results"] == []
    assert [each["id"] for each in call("GET", "clients/?archived=1").json()["results"]] == [client["id"]]
    assert caller(office.sara)("GET", address).status_code == 200, "it stays on its projects"
    assert call("GET", "clients/choices/").json()["results"] == []
    assert call("PUT", f"projects/{office.web.id}/clients/", {"clients": []}).status_code == 404, "not hers to open"
    other = f"projects/{office.app.id}/clients/"
    assert refusal(caller(office.kamal)("PUT", other, {"clients": [client["id"]]})) == (409, "client_not_available")
    mona, path = caller(office.mona), f"projects/{office.web.id}/clients/"
    assert mona("PUT", path, {"clients": [client["id"]]}).status_code == 200, "it may stay where it is"
    assert call("POST", f"{address}restore/").json()["archived_at"] is None
    assert mona("PUT", path, {"clients": []}).status_code == 200
    assert call("DELETE", address).status_code == 204


def form(upload):
    """Django's test client sends the body of a PUT as it is given, so it is made the way a browser makes it."""
    return encode_multipart(BOUNDARY, {"logo": upload})


def test_a_logo_is_kept_as_a_file_and_served_to_readers_only(office):
    client = made(office)
    link(office, client, office.web)
    web = WebClient()
    web.force_login(office.huda)
    address = f"/api/pz/clients/{client['id']}/logo/"
    answer = web.put(address, form(SimpleUploadedFile("x.png", PNG)), content_type=MULTIPART_CONTENT)
    assert answer.status_code == 200, answer.content
    logo_url = answer.json()["logo_url"]
    assert logo_url.startswith(address)
    shown = WebClient()
    shown.force_login(office.sara)
    picture = shown.get(logo_url)
    assert (picture.status_code, picture["Content-Type"], picture.content) == (200, "image/png", PNG)
    assert picture["Content-Security-Policy"] == "sandbox"
    other = WebClient()
    other.force_login(office.lina)
    assert other.get(logo_url).status_code == 404
    first = FileAsset.objects.get().id
    web.put(address, form(SimpleUploadedFile("y.png", PNG + b"1")), content_type=MULTIPART_CONTENT)
    assert FileAsset.objects.get().id != first, "the old one is gone"
    assert web.delete(address).json()["logo_url"] is None
    assert not FileAsset.objects.exists()
    assert refusal(caller(office.huda)("DELETE", f"clients/{client['id']}/")) == (409, "client_has_projects")


def test_changes_are_recorded_without_what_the_client_said(office):
    client = made(office, notes="Secret plans", contacts=[HANA])
    address = f"clients/{client['id']}/"
    call = caller(office.huda)
    call("PATCH", address, {"notes": "Secret plans"})
    call("PATCH", address, {"notes": "More secret plans", "contacts": [HANA, OMAR]})
    link(office, client, office.web)
    call("POST", f"{address}archive/")
    call("POST", f"{address}archive/")
    entries = AuditEntry.objects.order_by("id")
    assert [(entry.action, entry.after) for entry in entries.filter(action__startswith="client.")] == [
        ("client.created", None),
        ("client.changed", {"parts": ["notes", "contacts"]}),
        ("client.archived", None),
    ]
    linked = entries.get(action="project.clients_changed")
    assert (linked.project_id, linked.actor_id, linked.after) == (
        office.web.id,
        office.mona.id,
        {"added": 1, "removed": 0},
    )
    written = json.dumps(list(entries.values()), default=str)
    assert "Secret" not in written and "hana" not in written.lower()


def test_a_contact_is_nobody_who_can_sign_in(office, django_user_model):
    made(office, contacts=[HANA])
    assert not django_user_model.objects.filter(email=HANA["email"]).exists()


def test_tasks_are_found_and_counted_by_client(office):
    north, south = made(office), made(office, "Southwind")
    give(office.mona, "manager", {"project": office.app.id})
    call = caller(office.mona)
    assert call("PUT", f"projects/{office.web.id}/clients/", {"clients": [north["id"], south["id"]]}).status_code == 200
    page = Issue.objects.create(project=office.web, name="Home page", state=office.web.states["started"])
    screen = Issue.objects.create(project=office.app, name="First screen", state=office.app.states["started"])

    def found(person, tree):
        rows, ignored = query.apply(scoped.work_items(person.id).queryset, tree, person.id)
        assert not ignored
        return sorted(rows.values_list("id", flat=True))

    assert found(office.mona, {"client__in": [north["id"], south["id"]]}) == [page.id], "once, though it matches twice"
    assert found(office.mona, {"client": south["id"]}) == [page.id]
    assert found(office.mona, {"client__isnull": True}) == [screen.id]
    assert found(office.mona, {"not": {"client__in": north["id"]}}) == [screen.id]
    assert found(office.lina, {"client": north["id"]}) == [], "a filter opens nothing"
    with pytest.raises(Invalid):
        found(office.mona, {"client": "north"})

    for source in ("work_items", "time_entries", "project_budgets"):
        spec = {"source": source, "measures": [{"fn": "count"}], "group_by": {"key": "client"}}
        spec["filters"] = {"client": north["id"]}
        if source == "project_budgets":
            spec["currency"] = "SAR"
        card = cards.compute("bar", card_spec.check("bar", spec), office.mona.id)
        assert card["error"] is None, source
        if source == "work_items":
            assert sorted((group["label"], group["values"]) for group in card["groups"]) == [
                ("Northwind", [1]),
                ("Southwind", [1]),
            ]


def test_who_may_make_a_project_chooses_its_clients(office, make_user):
    north = made(office)
    owner = make_user("noor@office.example", display_name="Noor")
    assert caller(owner)("GET", "clients/choices/").status_code == 403
    give(owner, ["org.project.create"], ORG)
    assert [each["id"] for each in caller(owner)("GET", "clients/choices/").json()["results"]] == [north["id"]]
