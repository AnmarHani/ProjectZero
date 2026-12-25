# SPDX-License-Identifier: AGPL-3.0-only

"""The file of a File field that is limited to some roles is hidden from everybody else, wherever Plane shows
the attachments of an item."""

import csv
import io
import uuid
from types import SimpleNamespace

import pytest
from django.test import Client

from projectzero.items import definitions, values
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import roles
from projectzero.tests.desk import caller
from projectzero.tests.give import give, lend
from plane.db.models import FileAsset, Issue, IssueActivity, Notification, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("custom_fields")]

W = "/api/workspaces/northwind/"
ASSETS = "/api/assets/v2/workspaces/northwind/"


@pytest.fixture
def web(workspace, make_user):
    """The project Website with one item and two attachments, a photo and a contract. Huda manages the project and Sara
    works in it. The contract is the value of the File field Contract, which only managers may see."""
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#000")
    people = {name: make_user(f"{name}@web.example.com", display_name=name) for name in ("huda", "sara")}
    give(people["huda"], "manager", {"project": project.id})
    give(people["sara"], "editor", {"project": project.id})
    item = Issue.objects.create(name="Laptop", project=project)
    web = SimpleNamespace(project=project, item=item, **people)
    web.photo, web.contract = attach(web, "photo.png"), attach(web, "contract.pdf")
    web.field = file_field(web, view="manager")
    fill(web, web.field, web.contract)
    return web


def attach(web, name, item=None):
    item = item or web.item
    return FileAsset.objects.create(
        issue=item,
        project=item.project,
        workspace=item.workspace,
        asset=f"{item.workspace_id}/{name}",
        is_uploaded=True,
        entity_type="ISSUE_ATTACHMENT",
        attributes={"name": name, "type": "application/octet-stream", "size": 10},
    )


def file_field(web, view=None, name="Contract"):
    field = Field.objects.create(scope_type="project", project=web.project, type="file", name_en=name)
    if view:
        FieldRole.objects.create(field=field, role=roles.builtin(view), can_view=True)
    return field


def fill(web, field, file, item=None):
    question = {"field_id": str(field.id), "type": "file", "required": False}
    values.set((item or web.item).id, {str(field.id): file and str(file.id)}, [question], check_required=False)


def client(user):
    signed_in = Client(raise_request_exception=False)
    signed_in.force_login(user)
    return signed_in


def item_path(web):
    return f"projects/{web.project.id}/issues/{web.item.id}/"


def attachments(user, web):
    response = client(user).get(f"{ASSETS}{item_path(web)}attachments/")
    assert response.status_code == 200, response.content
    return {row["attributes"]["name"] for row in response.json()}


def history(user, web):
    response = client(user).get(f"{W}{item_path(web)}history/")
    assert response.status_code == 200, response.content
    return [entry["new_value"] for entry in response.json() if entry["field"] == "attachment"]


def added(web, file):
    """The entry that Plane writes into the history of the item when a file is attached."""
    return IssueActivity.objects.create(
        issue=web.item,
        project=web.project,
        workspace=web.project.workspace,
        actor=web.huda,
        verb="created",
        field="attachment",
        new_value=file.attributes["name"],
        new_identifier=file.id,
        epoch=1,
    )


def told(web, file, receiver):
    """The notice that Plane sends about it."""
    activity = {"field": "attachment", "new_value": file.attributes["name"], "new_identifier": str(file.id)}
    return Notification.objects.create(
        workspace=web.project.workspace,
        project=web.project,
        receiver=receiver,
        triggered_by=web.huda,
        entity_identifier=web.item.id,
        entity_name="issue",
        title="x",
        data={"issue": {"id": str(web.item.id)}, "issue_activity": activity},
    )


class TestTheList:
    def test_who_may_not_see_the_field_does_not_see_its_file(self, web):
        assert attachments(web.huda, web) == {"photo.png", "contract.pdf"}
        assert attachments(web.sara, web) == {"photo.png"}

    def test_nor_in_the_item(self, web):
        for user, expected in ((web.huda, {"photo.png", "contract.pdf"}), (web.sara, {"photo.png"})):
            response = client(user).get(f"{W}{item_path(web)}?expand=issue_attachments")
            assert response.status_code == 200, response.content
            assert {row["attributes"]["name"] for row in response.json()["issue_attachments"]} == expected

    def test_a_field_limited_later_hides_its_file_from_then_on(self, web):
        later = file_field(web, name="Invoice")
        invoice = attach(web, "invoice.pdf")
        fill(web, later, invoice)
        assert "invoice.pdf" in attachments(web.sara, web)
        FieldRole.objects.create(field=later, role=roles.builtin("manager"), can_view=True)
        assert "invoice.pdf" not in attachments(web.sara, web)

    def test_a_file_that_a_field_they_may_see_holds_too_stays(self, web):
        fill(web, file_field(web, name="Papers"), web.contract)
        assert attachments(web.sara, web) == {"photo.png", "contract.pdf"}

    def test_saving_a_selection_after_access_changed_keeps_the_file_private(self, web):
        source = file_field(web, name="Pictures")
        target = str(file_field(web, name="Papers").id)
        fill(web, source, web.photo)
        fill(web, file_field(web, view="manager", name="Archive"), web.photo)
        assert attachments(web.sara, web) == {"photo.png"}
        FieldRole.objects.create(field=source, role=roles.builtin("manager"), can_view=True)
        assert attachments(web.sara, web) == set()

        path = f"items/{web.item.id}/values/"
        selected = {target: str(web.photo.id)}
        stale = caller(web.sara)("PUT", path, selected)
        missing = caller(web.sara)("PUT", path, {target: str(uuid.uuid4())})
        assert stale.status_code == missing.status_code == 422
        assert stale.json() == missing.json()
        assert stale.json()["details"]["fields"] == {target: "unknown_file"}
        assert attachments(web.sara, web) == set()

        assert caller(web.huda)("PUT", path, selected).status_code == 200
        assert attachments(web.sara, web) == {"photo.png"}

    def test_it_is_only_read_and_added_to_here(self, web):
        for method in ("patch", "delete"):
            response = getattr(client(web.huda), method)(f"{ASSETS}{item_path(web)}attachments/")
            assert response.status_code == 404

    def test_a_hidden_field_hides_nothing_more(self, web):
        Field.objects.filter(id=web.field.id).update(hidden_at=web.item.created_at)
        assert attachments(web.huda, web) == {"photo.png", "contract.pdf"}
        assert attachments(web.sara, web) == {"photo.png"}


class TestTheFile:
    def test_each_address_of_the_file_answers_as_for_none(self, web):
        addresses = (
            f"{ASSETS}{item_path(web)}attachments/{{}}/",
            f"{ASSETS}projects/{web.project.id}/{{}}/",
            f"{ASSETS}projects/{web.project.id}/download/{{}}/",
            f"{ASSETS}download/{{}}/",
            f"{ASSETS}{{}}/",
            f"{ASSETS}check/{{}}/",
        )
        sara = client(web.sara)
        for address in addresses:
            for method in ("get", "patch", "delete"):
                hidden = getattr(sara, method)(address.format(web.contract.id), content_type="application/json")
                none = getattr(sara, method)(address.format(uuid.uuid4()), content_type="application/json")
                assert (hidden.status_code, hidden.content) == (none.status_code, none.content), (method, address)
                assert b"contract" not in hidden.content
        assert FileAsset.objects.filter(id=web.contract.id, deleted_at=None).exists()

    def test_who_may_see_it_gets_it(self, web):
        response = client(web.huda).get(f"{ASSETS}{item_path(web)}attachments/{web.contract.id}/")
        assert response.status_code == 302
        assert client(web.sara).get(f"{ASSETS}{item_path(web)}attachments/{web.photo.id}/").status_code == 302


class TestTheHistory:
    def test_the_entry_that_adds_it_is_left_out(self, web):
        added(web, web.photo), added(web, web.contract)
        assert history(web.huda, web) == ["photo.png", "contract.pdf"]
        assert history(web.sara, web) == ["photo.png"]

    def test_and_from_what_the_person_did(self, web):
        added(web, web.photo), added(web, web.contract)
        for user, expected in ((web.huda, {"photo.png", "contract.pdf"}), (web.sara, {"photo.png"})):
            response = client(user).get(f"{W}user-activity/{web.huda.id}/")
            assert response.status_code == 200, response.content
            found = {entry["new_value"] for entry in response.json()["results"] if entry["field"] == "attachment"}
            assert found == expected

    def test_notices_keep_no_name(self, web):
        told(web, web.photo, web.sara), told(web, web.contract, web.sara)
        response = client(web.sara).get(f"{W}users/notifications/")
        assert response.status_code == 200, response.content
        rows = response.json()
        rows = rows["results"] if isinstance(rows, dict) else rows
        names = {row["data"]["issue_activity"]["new_value"] for row in rows}
        assert names == {"photo.png", ""}
        assert b"contract.pdf" not in response.content
        assert str(web.contract.id).encode() not in response.content


class TestElsewhere:
    def test_the_export_counts_only_what_they_see(self, web):
        def count(user):
            body = {"format": "csv", "project": str(web.project.id), "columns": ["attachment_count"]}
            response = caller(user)("POST", "exports/work-items/", body)
            assert response.status_code == 200, response.content
            return list(csv.reader(io.StringIO(response.content.decode("utf-8")[1:])))[1][-1]

        assert (count(web.huda), count(web.sara)) == ("2", "1")

    def test_emergency_access_does_not_show_it(self, web, make_user):
        omar = make_user("omar@web.example.com")
        lend(omar, web.item.id)
        added(web, web.contract)
        response = caller(omar)("GET", "items/WEB-1/")
        assert response.status_code == 200, response.content
        assert [row["attributes"]["name"] for row in response.json()["issue_attachments"]] == ["photo.png"]
        assert b"contract.pdf" not in response.content


class TestLettingGo:
    def test_clearing_the_value_deletes_the_file(self, web):
        entry, notice = added(web, web.contract), told(web, web.contract, web.sara)
        fill(web, web.field, None)
        assert not FileAsset.objects.filter(id=web.contract.id).exists()
        entry.refresh_from_db(), notice.refresh_from_db()
        # Its name would be everybody's to read again.
        activity = notice.data["issue_activity"]
        assert (
            (entry.new_value, entry.new_identifier) == (activity["new_value"], activity["new_identifier"]) == ("", None)
        )
        assert attachments(web.huda, web) == {"photo.png"}

    def test_a_deleted_attachment_does_not_come_back(self, web):
        """Only a picture in a text does, when its deletion is undone."""
        FileAsset.objects.filter(id=web.photo.id).update(created_by=web.sara)
        sara, path = client(web.sara), f"{ASSETS}restore/{{}}/"
        for shown in ("ISSUE_ATTACHMENT", "ISSUE_DESCRIPTION"):
            FileAsset.all_objects.filter(id=web.photo.id).update(entity_type=shown, is_deleted=False, deleted_at=None)
            assert sara.delete(f"{ASSETS}projects/{web.project.id}/{web.photo.id}/").status_code == 204
            assert not FileAsset.objects.filter(id=web.photo.id, is_deleted=False).exists()
            answer, none = sara.post(path.format(web.photo.id)), sara.post(path.format(uuid.uuid4()))
            if shown == "ISSUE_ATTACHMENT":
                assert (answer.status_code, answer.content) == (none.status_code, none.content)
                assert not FileAsset.objects.filter(id=web.photo.id, is_deleted=False).exists()
            else:
                assert answer.status_code == 204
                assert FileAsset.objects.filter(id=web.photo.id, is_deleted=False).exists()

    def test_unless_another_value_holds_it(self, web):
        fill(web, file_field(web, view="manager", name="Copy"), web.contract)
        fill(web, web.field, None)
        assert FileAsset.objects.filter(id=web.contract.id).exists()

    def test_another_file_lets_go_of_the_first(self, web):
        fill(web, web.field, web.photo)
        assert not FileAsset.objects.filter(id=web.contract.id).exists()
        assert attachments(web.sara, web) == set()

    def test_an_open_field_keeps_its_file_as_an_attachment(self, web):
        open_field = file_field(web, name="Picture")
        fill(web, open_field, web.photo)
        fill(web, open_field, None)
        assert attachments(web.sara, web) == {"photo.png"}

    def test_deleting_the_field_deletes_its_files(self, web, monkeypatch):
        monkeypatch.setattr(definitions, "_record", lambda *args: None)
        Field.objects.filter(id=web.field.id).update(hidden_at=web.item.created_at, purge_at=web.item.created_at)
        definitions.purge({"field_id": str(web.field.id)})
        assert not FileAsset.objects.filter(id=web.contract.id).exists()
        assert FileAsset.objects.filter(id=web.photo.id).exists()
