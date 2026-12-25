# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from datetime import timedelta

import pytest
from django.test import Client, RequestFactory
from django.utils import timezone
from freezegun import freeze_time

from projectzero.core import jobs
from projectzero.core.errors import not_found_response
from projectzero.org import changes
from projectzero.req import service
from projectzero.req.content import files
from projectzero.req.jobs import delete_unused_files
from projectzero.req.models import Assignment, Step
from projectzero.req.service import comments
from projectzero.tests.desk import (  # noqa: F401
    again,
    both,
    caller,
    desk,
    draft,
    field_ids,
    person,
    publish,
    question,
    refusal,
    send,
    set_people,
    staff,
    step,
    write,
)
from projectzero.tests.give import give, lend
from projectzero.tests.storage import storage, upload  # noqa: F401
from plane.db.models import Description, FileAsset, IssueComment

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("portal")]


def is_unknown(response):
    return (response.status_code, response.content) == (404, not_found_response(RequestFactory().get("/")).content)


@pytest.fixture
def lina(make_user):
    return make_user("lina@example.com", display_name="Lina")


@pytest.fixture
def sent(desk):  # noqa: F811
    return send(desk.sara, desk.laptop)


def get(user, request, file_id):
    return caller(user)("GET", f"requests/{request.pk}/files/{file_id}/")


def opens(user, request, file_id):
    """Whoever may not is told exactly what they are told of a file that never was."""
    response = get(user, request, file_id)
    if response.status_code == 200:
        return True
    assert is_unknown(response)
    return False


def say(user, request, *file_ids, private=False, body="<p>See the file.</p>"):
    body = {"body": body, "private": private, "files": file_ids}
    response = caller(user)("POST", f"requests/{request.pk}/comments/", body)
    assert response.status_code == 201, response.content
    return response.json()


def page(user, request):
    return caller(user)("GET", f"requests/{request.pk}/").json()["pz"]


def activity(user, request):
    return caller(user)("GET", f"requests/{request.pk}/activity/").json()["results"]


def test_on_a_request(desk, sent, storage, lina):  # noqa: F811
    response = upload(caller(desk.sara), storage, sent, name="عرض السعر.pdf")
    assert response.status_code == 200, response.content
    file = response.json()
    assert file == {"id": file["id"], "name": "عرض السعر.pdf", "size": 14}
    for user in (desk.sara, desk.omar, desk.mona):
        [shown] = page(user, sent)["files"]
        assert (shown["id"], shown["by"]["display_name"]) == (file["id"], "Sara")
        assert bool(shown["removable_until"]) == (user == desk.sara)
        assert [line["file"]["name"] for line in activity(user, sent) if line["kind"] == "file_added"] == [file["name"]]

    answer = get(desk.omar, sent, file["id"])
    assert (answer.status_code, answer.content) == (200, b"%PDF-1.7 offer")
    assert answer["Content-Disposition"].startswith("attachment; filename*=utf-8''")
    assert answer["Content-Type"] == "application/octet-stream"
    assert answer["X-Content-Type-Options"] == "nosniff"
    assert answer["Cache-Control"] == "private, no-store"
    assert not opens(lina, sent, file["id"])
    other = send(desk.sara, desk.laptop)
    assert not opens(desk.sara, other, file["id"]), "through another request that they may open"


def test_asks_again_at_every_download(desk, sent, storage, lina):  # noqa: F811
    file = upload(caller(desk.sara), storage, sent).json()
    lend(lina, sent.pk, until=timedelta(hours=1))
    assert opens(lina, sent, file["id"])
    assert "add_file" not in page(lina, sent)["actions"], "emergency access is for reading"
    assert refusal(upload(caller(lina), storage, sent)) == (403, "forbidden")
    with changes.change(desk.mona, "test") as ch:
        set_people(ch, desk.laptop, resolvers=[person(lina)])
    assert not opens(desk.omar, sent, file["id"]), "they do not resolve these any more"


class TestInAPrivateNote:
    @pytest.fixture
    def note(self, desk, sent, storage):  # noqa: F811
        file = upload(caller(desk.omar), storage, sent, name="Supplier.pdf", comment=True).json()
        assert say(desk.omar, sent, file["id"], private=True)["pz"]["files"] == [file]
        return file

    def test_only_for_those_who_read_the_note(self, desk, sent, note, staff):  # noqa: F811
        assert opens(desk.omar, sent, note["id"]) and opens(desk.mona, sent, note["id"])
        assert not opens(desk.sara, sent, note["id"])
        lend(staff["Lina"], sent.pk)
        assert not opens(staff["Lina"], sent, note["id"])

    def test_nothing_else_tells_of_it(self, desk, sent, note):  # noqa: F811
        for user in (desk.sara, desk.omar):
            assert page(user, sent)["files"] == []
            assert "file_added" not in {line["kind"] for line in activity(user, sent)}
        assert b"Supplier" not in caller(desk.sara)("GET", f"requests/{sent.pk}/comments/").content

    def test_also_not_through_the_limit(self, desk, sent, note, storage, monkeypatch):  # noqa: F811
        """With room for one file, whoever reads no notes still has it."""
        monkeypatch.setattr(files, "MOST_FILES", 1)
        assert refusal(upload(caller(desk.omar), storage, sent)) == (422, "too_many")
        assert upload(caller(desk.sara), storage, sent).status_code == 200
        assert refusal(upload(caller(desk.sara), storage, sent)) == (422, "too_many")

    def test_not_by_putting_it_somewhere_else(self, desk, sent, note, storage):  # noqa: F811
        """Naming the ID of a file one may not see is the same as naming none that exists."""
        for id in (note["id"], str(uuid.uuid4())):
            body = {"body": "<p>x</p>", "private": False, "files": [id]}
            assert refusal(caller(desk.sara)("POST", f"requests/{sent.pk}/comments/", body)) == (422, "unknown_file")
            assert refusal(caller(desk.sara)("DELETE", f"requests/{sent.pk}/files/{id}/")) == (404, "not_found")
            assert refusal(caller(desk.sara)("POST", f"requests/{sent.pk}/files/{id}/")) == (404, "not_found")
        assert not opens(desk.sara, sent, note["id"])

    def test_whoever_becomes_an_approver_loses_it(self, desk, sent, note):  # noqa: F811
        """Also the one who sent it."""
        assert opens(desk.omar, sent, note["id"])
        begun = Step(request=sent, cycle=1, number=1, name_en="x", rule="all", activated_at=timezone.now())
        begun.save(force_insert=True)
        Assignment(request=sent, step=begun, approver=desk.omar, state="waiting").save(force_insert=True)
        assert not opens(desk.omar, sent, note["id"])


def test_a_file_that_was_not_used_yet_is_its_senders(desk, sent, storage):  # noqa: F811
    file = upload(caller(desk.sara), storage, sent, comment=True).json()
    assert opens(desk.sara, sent, file["id"])
    assert not opens(desk.mona, sent, file["id"])
    say(desk.sara, sent, file["id"])
    assert opens(desk.mona, sent, file["id"])


class TestWhatIsTaken:
    @pytest.mark.parametrize(
        "name",
        ["page.html", "logo.SVG", "a.js", "setup.exe", "photo.png.scr", "x.exe. ", "x.bat", "\u202egnp.exe", "..", "/"],
    )
    def test_by_name(self, desk, sent, storage, name):  # noqa: F811
        assert refusal(upload(caller(desk.sara), storage, sent, name=name)) == (422, "not_taken")

    @pytest.mark.parametrize(
        "content",
        [
            b"MZ\x90\x00",
            b"\x7fELF\x02",
            b"#!/bin/sh\nrm x",
            b"<!DOCTYPE html><p>x",
            b"  \n<html><body>x",
            b"\xef\xbb\xbf<!-- x --><SVG onload=x()>",
            b'<?xml version="1.0"?><svg xmlns="x"/>',
            "<script>x()</script>".encode("utf-16"),
        ],
    )
    def test_by_what_is_in_it(self, desk, sent, storage, content):  # noqa: F811
        response = upload(caller(desk.sara), storage, sent, name="Offer.pdf", content=content)
        assert refusal(response) == (422, "not_taken")
        jobs.run_due()
        assert not storage.objects and not FileAsset.objects.exists(), "it does not stay"

    @pytest.mark.parametrize(
        "name, content",
        [
            ("notes.txt", b"Write <script> in the page."),
            ("invoice.xml", b'<?xml version="1.0"?><Invoice/>'),
            ("photo.jpg", b"\xff\xd8\xff"),
            ("README", b"x"),
        ],
    )
    def test_other_files(self, desk, sent, storage, name, content):  # noqa: F811
        response = upload(caller(desk.sara), storage, sent, name=name, content=content)
        assert (response.status_code, response.json()["name"]) == (200, name)

    def test_size(self, desk, sent, storage, settings):  # noqa: F811
        settings.FILE_SIZE_LIMIT = 100 * 1024 * 1024
        address, call = f"requests/{sent.pk}/files/", caller(desk.sara)
        begun = call("POST", address, {"name": "a.pdf", "size": 25 * 1024 * 1024})
        assert begun.json()["upload"]["fields"]["most"] == 25 * 1024 * 1024, "the storage takes no more"
        assert refusal(call("POST", address, {"name": "a.pdf", "size": 25 * 1024 * 1024 + 1})) == (422, "too_big")
        settings.FILE_SIZE_LIMIT = 5 * 1024 * 1024
        refused = call("POST", address, {"name": "a.pdf", "size": 6 * 1024 * 1024})
        assert refused.json()["message"] == "This file is too big. A file can have 5 MB."
        limits = page(desk.sara, sent)["file_limits"]
        assert (limits["most"], limits["bytes"]) == (20, 5 * 1024 * 1024) and "html" in limits["refused"]

    def test_nothing_arrived(self, desk, sent, storage):  # noqa: F811
        call = caller(desk.sara)
        begun = call("POST", f"requests/{sent.pk}/files/", {"name": "a.pdf", "size": 3}).json()["file"]["id"]
        assert not opens(desk.sara, sent, begun)
        assert refusal(call("POST", f"requests/{sent.pk}/files/{begun}/")) == (422, "not_arrived")

    def test_nobody_exchanges_it_after_it_was_looked_at(self, desk, sent, storage):  # noqa: F811
        """The address for sending it stays good for a while."""
        call, address = caller(desk.sara), f"requests/{sent.pk}/files/"
        begun = call("POST", address, {"name": "Offer.pdf", "size": 9}).json()
        key, file = begun["upload"]["fields"]["key"], begun["file"]["id"]
        storage.objects[key] = b"900 USD"
        assert call("POST", f"{address}{file}/").status_code == 200
        storage.objects[key] = b"9,000 USD"
        assert call("POST", f"{address}{file}/").status_code == 200, "the browser may ask again"
        assert get(desk.omar, sent, file).content == b"900 USD"
        with freeze_time(timezone.now() + files.SENDING + timedelta(minutes=6)):
            jobs.run_due()
        assert list(storage.objects.values()) == [b"900 USD"], "and nothing that came later stays"

    def test_the_address_in_the_storage_does_not_name_it(self, desk, sent, storage):  # noqa: F811
        upload(caller(desk.sara), storage, sent, name="Dismissal of Omar.pdf")
        assert not any("Dismissal" in key for key in storage.objects)


class TestInTheForm:
    @pytest.fixture
    def travel(self, desk):  # noqa: F811
        form = draft(question("file", both("Offer"), required=True), question("files", both("More")))
        return publish(desk.mona, desk.it, form=form, resolvers=[person(desk.omar)])

    @pytest.fixture
    def writing(self, desk, travel, storage):  # noqa: F811
        request, ids = service.create_draft(desk.sara, travel.id, "Trip"), field_ids(travel)
        one = upload(caller(desk.sara), storage, request, field_id=ids["file"]).json()
        two = [
            upload(caller(desk.sara), storage, request, name=f"{n}.pdf", field_id=ids["files"]).json()["id"]
            for n in (1, 2)
        ]
        change = {"answers": {ids["file"]: one["id"], ids["files"]: two}}
        saved = caller(desk.sara)("PATCH", f"requests/{request.pk}/", change)
        assert saved.status_code == 200, saved.content
        return request, one["id"], two

    def test_is_for_its_writer_until_it_is_sent(self, desk, writing):  # noqa: F811
        request, one, two = writing
        assert all(opens(desk.sara, request, id) for id in (one, *two))
        assert not any(opens(user, request, one) for user in (desk.omar, desk.mona))
        assert caller(desk.sara)("POST", f"requests/{request.pk}/submit/").status_code == 200
        assert opens(desk.omar, request, one) and opens(desk.mona, request, two[0])
        items = page(desk.omar, request)["answers"][0]["items"]
        assert [[file["name"] for file in each["files"]] for each in items] == [["Offer.pdf"], ["1.pdf", "2.pdf"]]
        assert page(desk.omar, request)["files"] == [], "it stands at its question"

    def test_goes_with_the_draft(self, desk, writing, storage):  # noqa: F811
        request, *_ = writing
        jobs.run_due()
        assert len(storage.objects) == 3
        assert caller(desk.sara)("POST", f"requests/{request.pk}/cancel/").status_code == 200
        jobs.run_due()
        assert not storage.objects and not FileAsset.objects.exists()

    def test_goes_with_the_answer(self, desk, writing, travel, storage):  # noqa: F811
        request, one, two = writing
        change = {"answers": {field_ids(travel)["files"]: two[1:]}}
        assert caller(desk.sara)("PATCH", f"requests/{request.pk}/", change).status_code == 200
        jobs.run_due()
        assert len(storage.objects) == 2 and not opens(desk.sara, request, two[0])

    def test_only_a_question_for_files_takes_one(self, desk, storage, sent):  # noqa: F811
        writing, call = write(desk.sara, desk.laptop), caller(desk.sara)
        for id in (field_ids(desk.laptop)["text"], str(uuid.uuid4())):
            assert refusal(upload(call, storage, writing, field_id=id)) == (422, "unsupported_type")
        assert refusal(upload(call, storage, writing)) == (409, "not_sent")
        assert refusal(upload(call, storage, sent, field_id=str(uuid.uuid4()))) == (409, "not_editable")


class TestRemove:
    def remove(self, user, request, id):
        response = caller(user)("DELETE", f"requests/{request.pk}/files/{id}/")
        return response.status_code

    def test_ones_own_for_a_while(self, desk, sent, storage, lina):  # noqa: F811
        first, second = (upload(caller(desk.sara), storage, sent).json()["id"] for _ in range(2))
        assert (self.remove(lina, sent, first), self.remove(desk.mona, sent, first)) == (404, 403)
        assert self.remove(desk.sara, sent, first) == 204
        assert not opens(desk.omar, sent, first)
        early = timezone.now() - comments.CHANGEABLE
        FileAsset.objects.filter(id=second).update(created_at=early)
        assert self.remove(desk.sara, sent, second) == 409
        assert opens(desk.omar, sent, second)

    def test_with_its_comment(self, desk, sent, storage):  # noqa: F811
        file = upload(caller(desk.sara), storage, sent, comment=True).json()["id"]
        made = say(desk.sara, sent, file)
        assert self.remove(desk.sara, sent, file) == 403
        assert caller(desk.sara)("DELETE", f"requests/{sent.pk}/comments/{made['id']}/").status_code == 204
        jobs.run_due()
        assert not storage.objects and not IssueComment.all_objects.filter(id=made["id"]).exists()
        assert not Description.all_objects.exists(), "nor the copy that Plane keeps of its text"


def test_what_nobody_used_does_not_stay(desk, sent, storage):  # noqa: F811
    call = caller(desk.sara)
    used, unused = (upload(call, storage, sent, name=f"{n}.pdf", comment=True).json()["id"] for n in (1, 2))
    say(desk.sara, sent, used)
    on_it = upload(call, storage, sent).json()["id"]
    writing = write(desk.sara, desk.laptop)
    begun = call("POST", f"requests/{sent.pk}/files/", {"name": "3.pdf", "size": 3}).json()["file"]["id"]
    delete_unused_files()
    assert FileAsset.objects.count() == 4, "somebody may still be writing"
    # Plane marks what was not used after a week, and then nothing else finds it.
    FileAsset.all_objects.update(created_at=timezone.now() - timedelta(days=8))
    FileAsset.all_objects.filter(id=unused).update(is_deleted=True, deleted_at=timezone.now())
    delete_unused_files()
    jobs.run_due()
    assert {str(id) for id in FileAsset.all_objects.values_list("id", flat=True)} == {used, on_it} != {begun}
    assert len(storage.objects) == 2 and again(writing)


def test_a_closed_request_is_unknown(desk, sent, storage, lina):  # noqa: F811
    """Whatever is asked, and before anything is said about the body."""
    file = upload(caller(desk.sara), storage, sent).json()["id"]
    give(lina, "editor", {"department": desk.it.id})
    for body in ({}, {"name": "x.exe", "size": 1}, {"name": "a.pdf", "size": 1}):
        assert is_unknown(caller(lina)("POST", f"requests/{sent.pk}/files/", body))
    for method in ("GET", "POST", "DELETE"):
        assert is_unknown(caller(lina)(method, f"requests/{sent.pk}/files/{file}/"))


def test_plane_serves_none_of_them(desk, sent, storage):  # noqa: F811
    """Its own addresses ask for a member of the project, and a queue has none."""
    file = upload(caller(desk.sara), storage, sent).json()["id"]
    here = f"/api/assets/v2/workspaces/{sent.issue.workspace.slug}"
    project, client = sent.issue.project_id, Client()
    client.force_login(desk.sara)
    for address in (
        f"{here}/projects/{project}/issues/{sent.pk}/attachments/",
        f"{here}/projects/{project}/issues/{sent.pk}/attachments/{file}/",
        f"{here}/projects/{project}/{file}/",
        f"{here}/{file}/",
        f"{here}/download/{file}/",
        f"/api/assets/v2/static/{file}/",
    ):
        assert client.get(address).status_code in (400, 403, 404), address
