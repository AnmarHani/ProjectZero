# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


"""One directory of the same top-level documents the reader can open in projects and lists."""

import json
from datetime import timedelta
from types import SimpleNamespace
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from django.db.models import F
from django.test import Client
from django.utils import timezone

from projectzero.org import changes, departments, teams
from projectzero.org.models import DocShare, ProjectPlace
from projectzero.tests import service_accounts
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import give, take
from projectzero.tests.tokens import program
from plane.bgtasks.page_version_task import track_page_version
from plane.db.models import FileAsset, Issue, Page, PageVersion, Project, ProjectPage, UserFavorite

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("places", "personal_tasks")]


@pytest.fixture
def directory(workspace, make_user):
    work = Project.objects.create(name="Support", identifier="SUP", workspace=workspace, network=0)
    other = Project.objects.create(name="Schedule", identifier="SCH", workspace=workspace, network=0)
    with changes.automatic():
        ProjectPlace.objects.create(project=other, kind=ProjectPlace.Kind.LIST)
    owner, editor, reader = [make_user(f"{name}@example.com", display_name=name) for name in ("Sara", "Omar", "Noor")]
    give(owner, "manager", {"project": work.id})
    give(owner, "manager", {"project": other.id})
    grant = give(editor, "editor", {"project": work.id})
    give(reader, "reader", {"project": work.id})

    def add(title, project=work, author=owner, **options):
        page = Page.objects.create(workspace=workspace, name=title, owned_by=author, **options)
        ProjectPage.objects.create(workspace=workspace, project=project, page=page)
        return page

    def star(page, user=editor):
        return UserFavorite.objects.create(
            workspace=workspace, entity_type="page", entity_identifier=page.id, user=user
        )

    return SimpleNamespace(
        work=work, other=other, owner=owner, editor=editor, reader=reader, grant=grant, add=add, star=star
    )


def listing(user, **params):
    response = caller(user)("GET", "docs/?" + urlencode(params))
    assert response.status_code == 200, response.content
    return response.json()


def test_privacy_is_checked_before_favorites_search_counts_and_pagination(directory):
    d = directory
    public = d.add("Handover", description_html="<p>Private contents</p>")
    hidden = [d.add("Private", access=Page.PRIVATE_ACCESS), d.add("Other", d.other)]
    d.add("Subpage", parent=public)
    d.add("Old", archived_at=timezone.now().date())
    removed = d.add("Removed")
    ProjectPage.objects.filter(page=removed).delete()
    Page.objects.filter(id=d.add("Deleted").id).delete()
    for page in hidden:
        d.star(page)
    d.star(public, d.owner)
    data = listing(d.editor)
    assert (data["total"], data["next_page"]) == (1, None)
    [row] = data["results"]
    assert row.pop("updated_at")
    assert row == {
        "id": str(public.id),
        "name": "Handover",
        "owner_label": "Sara",
        "is_private": False,
        "has_audience": False,
        "is_mine": False,
        "is_favorite": False,
        "project": {"id": str(d.work.id), "identifier": "SUP", "label": "Support"},
    }
    assert listing(d.editor, tab="favorites")["total"] == 0
    assert listing(d.editor, q="private")["total"] == 0
    assert listing(d.owner, tab="favorites")["total"] == 1
    take(d.grant)
    assert listing(d.editor) == {"results": [], "total": 0, "next_page": None}


def test_guests_own_pages_and_per_project_feature_settings(directory, workspace):
    d = directory
    own = d.add("Notes", author=d.reader, access=Page.PRIVATE_ACCESS)
    public = d.add("Shared")
    d.add("Private", access=Page.PRIVATE_ACCESS)
    [row] = listing(d.reader)["results"]
    assert row["id"] == str(own.id) and row["is_mine"] and row["is_private"]
    Project.objects.filter(pk=d.work.id).update(guest_view_all_features=True)
    assert [row["id"] for row in listing(d.reader, tab="shared")["results"]] == [str(public.id)]
    ProjectPage.objects.create(workspace=workspace, project=d.other, page=public)
    assert listing(d.owner)["total"] == 2
    assert listing(d.owner, project=d.other.id)["results"][0]["project"]["id"] == str(d.other.id)
    Project.objects.filter(pk=d.work.id).update(page_view=False)
    assert listing(d.reader)["total"] == 0
    assert listing(d.owner)["results"][0]["project"]["id"] == str(d.other.id)
    Project.objects.filter(pk=d.other.id).update(archived_at=timezone.now())
    assert listing(d.owner)["total"] == 0


def test_title_search_in_every_tab_and_removed_favorites(directory):
    d = directory
    first = d.add("Alpha Review", author=d.editor, access=Page.PRIVATE_ACCESS)
    second = d.add("Beta REVIEW")
    d.add("Beta", author=d.editor)
    d.star(d.add("Unrelated"))
    favorite = d.star(second)
    for tab, expected in (("all", [first, second]), ("mine", [first]), ("shared", [second]), ("favorites", [second])):
        data = listing(d.editor, tab=tab, q="review", project=d.work.id)
        assert {row["id"] for row in data["results"]} == {str(page.id) for page in expected}
        assert data["total"] == len(expected)
    UserFavorite.objects.filter(pk=favorite.pk).delete()
    assert listing(d.editor, tab="favorites", q="review")["total"] == 0
    d.add("دليل التسليم")
    assert listing(d.editor, tab="shared", q="التسليم")["total"] == 1


def test_order_and_paging_with_equal_update_times(directory):
    d = directory
    pages = [d.add(str(i)) for i in range(51)]
    Page.objects.filter(pk__in=[page.pk for page in pages]).update(updated_at=timezone.now())
    newest = d.add("Newest")
    Page.objects.filter(pk=newest.id).update(updated_at=timezone.now() + timedelta(days=1))
    first = listing(d.editor)
    second = listing(d.editor, page=2)
    assert (len(first["results"]), first["total"], first["next_page"]) == (50, 52, 2)
    assert (len(second["results"]), second["total"], second["next_page"]) == (2, 52, None)
    assert [row["id"] for row in first["results"] + second["results"]] == [
        str(newest.id),
        *sorted(str(page.id) for page in pages),
    ]
    assert listing(d.editor, page=3) == {"results": [], "total": 52, "next_page": None}


def test_project_filter_and_invalid_queries(directory):
    d = directory
    call = caller(d.editor)
    for project in (d.other.id, uuid4()):
        assert refusal(call("GET", f"docs/?project={project}")) == (404, "not_found")
    for query in ("page=0", "tab=unknown", "project=typo", "q=" + "a" * 501):
        assert refusal(call("GET", "docs/?" + query)) == (422, "invalid")


@pytest.mark.feature("places")
@pytest.mark.parametrize("kind", ["person", "team", "department"])
def test_selected_doc_readers_keep_project_access_and_never_get_editing(directory, workspace, make_user, kind):
    d = directory
    outsider = make_user("outsider@example.org")
    doc = d.add("Quarterly checklist", access=Page.PRIVATE_ACCESS)
    if kind == "person":
        entries = [{"kind": kind, "id": str(person.id)} for person in (d.editor, outsider)]
    else:
        with changes.change(d.owner, "Test readers") as change:
            if kind == "team":
                group = teams.create(change, name_en="Checklist reviewers")
                for person in (d.editor, outsider):
                    teams.add_member(change, group, person)
            else:
                group = departments.create(change, code="REV", name_en="Checklist reviewers")
                for person in (d.editor, outsider):
                    departments.join(change, group, person)
        entries = [{"kind": kind, "id": str(group.id)}]

    sharing = f"docs/{doc.id}/sharing/?project={d.work.id}"
    owner, reader, outside = (caller(person) for person in (d.owner, d.editor, outsider))

    native = Client()
    native.force_login(d.editor)

    def plane(method, suffix, body=None):
        return native.generic(
            method, f"/api/workspaces/{workspace.slug}/{suffix}", json.dumps(body), "application/json"
        )

    detail = f"projects/{d.work.id}/pages/{doc.id}/"
    live = f"pages/{doc.id}/live-access/"

    def assert_search(visible):
        for project in ("", f"&project_id={d.work.id}"):
            workspace_search = "false" if project else "true"
            search = plane(
                "GET", f"search/?search=Quarterly&entities=page&workspace_search={workspace_search}{project}"
            )
            assert search.status_code == 200
            rows = search.json()["results"]["page"]
            assert [row["id"] for row in rows] == ([str(doc.id)] if visible else [])
            if visible:
                assert rows[0]["project_ids"] == [str(d.work.id)]

            entity = plane("GET", f"entity-search/?query=Quarterly&query_type=page{project}")
            assert entity.status_code == 200
            rows = entity.json()["page"]
            assert [row["id"] for row in rows] == ([str(doc.id)] if visible else [])
            if visible:
                assert rows[0]["projects__id"] == str(d.work.id)

    assert reader("GET", sharing).status_code == 404
    assert listing(d.editor, q="Quarterly")["total"] == 0
    selected = {"sharing": "audience", "audience": entries}
    assert owner("PUT", sharing, selected).status_code == 200
    assert reader("GET", sharing).json() == {"sharing": "audience", "audience": [], "can_share": False}
    assert outside("GET", sharing).status_code == 404
    [row] = listing(d.editor, q="Quarterly")["results"]
    assert row["id"] == str(doc.id) and row["has_audience"] and not row["is_private"]
    assert plane("GET", detail).status_code == 200
    assert plane("PATCH", detail, {"name": "Changed by a reader"}).status_code == 403
    assert reader("PUT", sharing, {"sharing": "project"}).status_code == 403
    assert plane("GET", live + "?action=view").json() == {"project_id": str(d.work.id), "read_only": True}
    assert plane("GET", live + "?action=edit").status_code == 404
    assert_search(visible=True)

    favorite = UserFavorite.objects.create(
        workspace=workspace,
        project=d.work,
        entity_type="page",
        entity_identifier=doc.id,
        user=d.editor,
    )
    assert listing(d.editor, tab="favorites")["total"] == 1
    if kind == "person":
        assert owner("PUT", sharing, {"sharing": "audience", "audience": entries[1:]}).status_code == 200
    else:
        remove_member = teams.remove_member if kind == "team" else departments.remove_member
        with changes.change(d.owner, "Revoke document audience membership") as change:
            remove_member(change, group, d.editor)
    assert reader("GET", sharing).status_code == 404
    assert not listing(d.editor, tab="favorites")["total"]
    assert owner("PUT", sharing, {"sharing": "private"}).status_code == 200
    assert reader("GET", sharing).status_code == 404
    assert listing(d.editor, tab="favorites")["total"] == 0
    assert plane("GET", detail).status_code in (403, 404)
    assert plane("GET", live + "?action=view").status_code == 404
    assert_search(visible=False)
    assert str(favorite.id) not in plane("GET", "favorites/").content.decode()
    assert not DocShare.objects.filter(page=doc).exists()

    if kind != "person":
        add_member = teams.add_member if kind == "team" else departments.join
        with changes.change(d.owner, "Restore document audience membership") as change:
            add_member(change, group, d.editor)
    assert owner("PUT", sharing, selected).status_code == 200
    assert reader("GET", sharing).status_code == 200
    take(d.grant)
    assert reader("GET", sharing).status_code == 404
    assert owner("PUT", sharing, {"sharing": "project"}).status_code == 200
    assert not DocShare.objects.filter(page=doc).exists()


def test_a_document_keeps_its_older_versions(directory):
    """Plane's task logs what goes wrong instead of raising it, so the rows are what tells."""
    page, author = directory.add("Handover"), directory.owner
    for text in ("First", "Second"):
        before = json.dumps({"description_html": page.description_html})
        page.description_html, page.description_json = f"<p>{text}</p>", {"type": "doc", "text": text}
        page.save()
        track_page_version(page.id, before, author.id)
        # Ten minutes later the same person starts a new version.
        PageVersion.objects.filter(page=page).update(last_saved_at=F("last_saved_at") - timedelta(minutes=11))

    kept = PageVersion.objects.filter(page=page).order_by("last_saved_at", "created_at")
    assert [(each.description_html, each.description_json["text"]) for each in kept] == [
        ("<p>First</p>", "First"),
        ("<p>Second</p>", "Second"),
    ]

    PageVersion.objects.filter(page=page).update(last_saved_at=timezone.now())
    before = json.dumps({"description_html": page.description_html})
    page.description_html, page.description_json = "<p>Third</p>", {"type": "doc", "text": "Third"}
    page.save()
    track_page_version(page.id, before, author.id)
    assert kept.count() == 2
    assert kept.filter(description_html="<p>Third</p>", description_json__text="Third").count() == 1


def picture_in(page, directory):
    return FileAsset.objects.create(
        page=page,
        project=directory.work,
        workspace=page.workspace,
        asset="plan.png",
        is_uploaded=True,
        entity_type="PAGE_DESCRIPTION",
        attributes={"name": "plan.png", "type": "image/png", "size": 10},
        created_by=directory.owner,
    )


def test_the_files_of_a_doc_follow_the_access_to_it_at_every_address(directory):
    d = directory
    page = d.add("Plan", access=Page.PRIVATE_ACCESS)
    file = picture_in(page, d)
    base = "/api/assets/v2/workspaces/northwind/"
    project = f"{base}projects/{d.work.id}/"
    addresses = [
        ("get", f"{project}{{}}/"),
        ("patch", f"{project}{{}}/"),
        ("delete", f"{project}{{}}/"),
        ("get", f"{project}download/{{}}/"),
        ("get", f"{base}download/{{}}/"),
        ("get", f"{base}check/{{}}/"),
        ("post", f"{base}duplicate-assets/{{}}/"),
        ("post", f"{base}restore/{{}}/"),
        ("get", "/api/assets/v2/static/{}/"),
    ]

    def ask(user, method, address, id):
        client = Client(raise_request_exception=False)
        if user:
            client.force_login(user)
        body = {"entity_type": "PAGE_DESCRIPTION", "entity_id": str(page.id), "project_id": str(d.work.id)}
        response = getattr(client, method)(address.format(id), *([] if method == "get" else [body, "application/json"]))
        return response.status_code, response.content

    for method, address in addresses:
        for user in (d.editor, None):
            assert ask(user, method, address, file.id) == ask(user, method, address, uuid4()), (method, address)
    assert FileAsset.objects.filter(id=file.id, is_deleted=False).exists()

    download = f"{project}download/{{}}/"
    assert ask(d.owner, "get", download, file.id)[0] == 302
    Page.objects.filter(id=page.id).update(access=Page.PUBLIC_ACCESS)
    assert ask(d.editor, "get", download, file.id)[0] == 302


@pytest.mark.feature("security")
def test_a_program_gets_the_files_of_a_doc_only_with_the_area_for_docs(directory):
    d = directory
    page, item = d.add("Plan", access=Page.PRIVATE_ACCESS), Issue.objects.create(project=d.work, name="Task")
    file, attached = picture_in(page, d), f"projects/{d.work.id}/work-items/{item.id}/attachments/"
    download = f"projects/{d.work.id}/files/download/"
    addresses = [download, f"projects/{d.work.id}/files/", "files/download/", "files/check/", "files/"]
    shop = service_accounts.make(d.owner)
    give(shop, "editor", {"project": d.work.id})
    others, everything = {"files": "read", "work": "read"}, {"files": "read", "work": "read", "docs": "read"}

    def ask(call, address, id):
        answer = call("GET", f"{address}{id}/")
        return answer.status_code, answer.content

    for user in (d.owner, shop):
        without = program(user, others)
        assert {refusal(without("GET", f"{address}{file.id}/")) for address in addresses} == {(403, "area_not_given")}
        assert ask(without, attached, file.id) == ask(without, attached, uuid4())
        assert ask(without, attached, file.id)[0] == 404
    for call, asked in (
        (program(shop, everything), addresses),
        (program(d.owner, everything, [{"project": d.other.id}]), [download]),
    ):
        for address in asked:
            assert ask(call, address, file.id) == ask(call, address, uuid4()), address
    assert program(d.owner, everything)("GET", f"{download}{file.id}/").status_code == 302
    Page.objects.filter(id=page.id).update(access=Page.PUBLIC_ACCESS)
    assert program(shop, everything)("GET", f"{download}{file.id}/").status_code == 302


def test_a_doc_lies_only_under_a_doc_of_its_own_project(directory):
    """The writer reads both projects, and still nothing connects them."""
    d = directory
    ours, theirs, moved = d.add("Ours"), d.add("Theirs", d.other), d.add("Moved away")
    ProjectPage.objects.filter(page=moved).delete()
    ProjectPage.objects.create(workspace=d.work.workspace, project=d.other, page=moved)
    doc = d.add("Doc")
    client = Client()
    client.force_login(d.owner)
    path = f"/api/workspaces/{d.work.workspace.slug}/projects/{d.work.id}/pages/"

    def put(method, address, parent):
        answer = client.generic(method, address, json.dumps({"name": "New", "parent": str(parent)}), "application/json")
        return answer.status_code, answer.content.decode().replace(str(parent), "ID")

    before = Page.objects.count()
    for method, address in (("POST", path), ("PATCH", f"{path}{doc.id}/")):
        unknown = put(method, address, uuid4())
        assert unknown[0] == 400
        assert [put(method, address, page.id) for page in (theirs, moved)] == [unknown, unknown]
    assert Page.objects.count() == before and Page.objects.get(id=doc.id).parent_id is None
    # The answer to the first is that of Plane, which looks for the new doc among those without a parent.
    put("POST", path, ours.id), put("PATCH", f"{path}{doc.id}/", ours.id)
    assert Page.objects.filter(parent=ours).count() == 2
