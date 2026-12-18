# SPDX-License-Identifier: AGPL-3.0-only

"""A department's home page: who reads it, which pins each reader sees, and who changes it (FR-39)."""

from types import SimpleNamespace

import pytest
from django.utils import timezone

from orgdesk.core.audit_models import AuditEntry
from orgdesk.org import changes, departments
from orgdesk.org.models import DepartmentPin, ProjectPlace
from orgdesk.tests.desk import caller, desk, person, publish, refusal  # noqa: F401
from orgdesk.tests.give import give
from plane.db.models import Page, Project, ProjectPage

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-39")]

NOT_FOUND, FORBIDDEN, INVALID = (404, "not_found"), (403, "forbidden"), (422, "invalid")
LINK = {"title_en": "Service desk", "title_ar": "مكتب الخدمة", "url": "https://desk.example.com"}


@pytest.fixture
def it(desk, workspace, make_user):  # noqa: F811
    """IT with the project Intranet. Mona manages both; Adam is a member of the project and Vera its viewer. Nour works
    here and has no role. Hana is a second manager of IT and a member of Intranet."""
    adam, vera, nour, hana = (
        make_user(f"{name.lower()}@example.com", display_name=name) for name in ("Adam", "Vera", "Nour", "Hana")
    )
    intranet = _project(workspace, "Intranet", desk.it)
    outside = _project(workspace, "Elsewhere", None)
    give(desk.mona, "project_manager", {"project": intranet.id})
    give(desk.mona, "project_manager", {"project": outside.id})
    give(adam, "member", {"project": intranet.id})
    give(vera, "viewer", {"project": intranet.id})
    give(hana, "department_manager", {"department": desk.it.id})
    give(hana, "member", {"project": intranet.id})

    def page(name, owner=desk.mona, project=intranet, **kw):
        made = Page.objects.create(name=name, owned_by=owner, workspace=workspace, **kw)
        ProjectPage.objects.create(project=project, page=made, workspace=workspace)
        return str(made.id)

    return SimpleNamespace(
        id=desk.it.id,
        intranet=intranet,
        outside=outside,
        mona=caller(desk.mona),
        adam=caller(adam),
        vera=caller(vera),
        nour=caller(nour),
        hana=caller(hana),
        handbook=page("Handbook"),
        draft=page("Mona's draft", access=Page.PRIVATE_ACCESS),
        hanas=page("Hana's notes", owner=hana, access=Page.PRIVATE_ACCESS),
        old=page("Old rules", archived_at=timezone.now().date()),
        elsewhere=page("Elsewhere", project=outside),
    )


def _project(workspace, name, department):
    made = Project.objects.create(name=name, identifier=name[:5].upper(), workspace=workspace, network=0)
    if department:
        with changes.automatic():
            ProjectPlace.objects.create(project=made, department=department)
    return made


def home(call, department_id):
    return call("GET", f"departments/{department_id}/home/")


def save(call, department_id, about=None, links=(), pins=()):
    body = {"about": about or {"en": "", "ar": ""}, "links": list(links), "pins": [str(pin) for pin in pins]}
    return call("PUT", f"departments/{department_id}/home/", body)


def pinned(answer):
    return [pin["page"]["name"] for pin in answer.json()["pins"]]


class TestReading:
    def test_a_member_of_a_project_there_reads_it(self, it):
        answer = home(it.adam, it.id)
        assert answer.status_code == 200, answer.content
        body = answer.json()
        assert body["department"] == {"id": str(it.id), "code": "IT", "label": "IT"}
        assert body["about"] == {"en": "", "ar": "", "label": ""}
        assert (body["links"], body["pins"], body["can"]) == ([], [], [])
        assert [place["label"] for place in body["places"]] == ["Intranet"]

    def test_what_they_may_ask_for(self, it, desk):  # noqa: F811
        only_omar = {"en": "Only for Omar", "ar": ""}
        publish(desk.mona, desk.it, only_omar, requesters=[person(desk.omar)], resolvers=[person(desk.omar)])
        asked = [row["name"]["label"] for row in home(it.adam, it.id).json()["ask"]]
        assert asked == ["New laptop"]

    def test_someone_without_the_department_in_their_tree_finds_nothing(self, it):
        assert refusal(home(it.nour, it.id)) == NOT_FOUND
        assert refusal(home(it.adam, it.intranet.id)) == NOT_FOUND

    def test_a_manager_may_edit_and_sees_their_places(self, it):
        body = home(it.mona, it.id).json()
        assert body["can"] == ["edit"]
        assert sorted(place["label"] for place in body["places"]) == ["Intranet", "New laptop"]

    def test_in_arabic(self, it, desk, make_user):  # noqa: F811
        layla = make_user("layla@example.com", language="ar")
        give(layla, "member", {"project": it.intranet.id})
        assert (
            save(it.mona, it.id, {"en": "We run the computers.", "ar": ""}, [{**LINK, "title_ar": ""}]).status_code
            == 200
        )
        body = home(caller(layla), it.id).json()
        assert body["department"]["label"] == "تقنية المعلومات"
        assert body["about"]["label"] == "We run the computers."
        assert body["links"][0]["title"]["label"] == "Service desk"


class TestPins:
    def test_each_reader_sees_only_the_pages_they_may_open(self, it):
        assert save(it.mona, it.id, pins=[it.handbook, it.draft]).status_code == 200
        assert pinned(home(it.mona, it.id)) == ["Handbook", "Mona's draft"]
        assert pinned(home(it.adam, it.id)) == ["Handbook"]
        assert pinned(home(it.hana, it.id)) == ["Handbook"]

    def test_a_viewer_of_a_project_that_hides_its_features_sees_only_their_own(self, it):
        save(it.mona, it.id, pins=[it.handbook])
        assert pinned(home(it.vera, it.id)) == []
        Project.objects.filter(id=it.intranet.id).update(guest_view_all_features=True)
        assert pinned(home(it.vera, it.id)) == ["Handbook"]

    def test_a_page_that_is_archived_or_moved_away_is_gone_for_everyone(self, it, desk, workspace):  # noqa: F811
        save(it.mona, it.id, pins=[it.handbook, it.draft])
        Page.objects.filter(id=it.draft).update(archived_at=timezone.now().date())
        assert pinned(home(it.mona, it.id)) == ["Handbook"]
        with changes.change(workspace.owner) as ch:
            hr = departments.create(ch, code="HR", name_en="HR")
        with changes.automatic():
            ProjectPlace.objects.filter(project=it.intranet).update(department=hr)
        assert pinned(home(it.mona, it.id)) == []
        assert save(it.mona, it.id).status_code == 200
        assert not DepartmentPin.objects.filter(department=it.id).exists()

    def test_a_deleted_page_is_gone(self, it):
        save(it.mona, it.id, pins=[it.handbook])
        Page.objects.filter(id=it.handbook).update(deleted_at=timezone.now())
        assert pinned(home(it.mona, it.id)) == []

    @pytest.mark.parametrize("which", ["hanas", "old", "elsewhere"])
    def test_only_a_page_they_may_open_in_the_department_can_be_pinned(self, it, which):
        page = getattr(it, which)
        answer = save(it.mona, it.id, pins=[it.handbook, page])
        assert (answer.status_code, answer.json()["code"]) == (422, "invalid_pin")
        assert answer.json()["details"] == {"page": page}
        assert "pin a page that you can open" in answer.json()["message"].lower()
        assert not DepartmentPin.objects.exists()

    def test_a_pin_they_cannot_see_stays_when_another_manager_saves(self, it):
        assert save(it.hana, it.id, pins=[it.hanas]).status_code == 200
        assert save(it.mona, it.id, pins=[it.handbook]).status_code == 200
        assert pinned(home(it.mona, it.id)) == ["Handbook"]
        assert pinned(home(it.hana, it.id)) == ["Handbook", "Hana's notes"]

    def test_the_same_page_twice_is_one_pin(self, it):
        assert pinned(save(it.mona, it.id, pins=[it.handbook, it.handbook])) == ["Handbook"]

    def test_at_most_twelve(self, it):
        assert refusal(save(it.mona, it.id, pins=[it.handbook] * 13)) == INVALID


class TestChanging:
    def test_a_manager_saves_about_links_and_pins_in_one_go(self, it):
        about = {"en": "We run the computers.\nAsk us anything.", "ar": "نحن نشغّل الحواسيب."}
        answer = save(it.mona, it.id, about, [LINK, {"title_en": "Status", "url": "https://status.example.com"}])
        assert answer.status_code == 200, answer.content
        body = answer.json()
        assert body["about"] == {**about, "label": about["en"]}
        assert [(link["title"]["label"], link["url"]) for link in body["links"]] == [
            ("Service desk", "https://desk.example.com"),
            ("Status", "https://status.example.com"),
        ]
        again = save(it.mona, it.id, about, [LINK])
        assert [link["url"] for link in again.json()["links"]] == ["https://desk.example.com"]
        assert home(it.adam, it.id).json()["about"]["label"] == about["en"]

    def test_each_change_is_in_the_log_with_counts_and_no_text(self, it, desk):  # noqa: F811
        save(it.mona, it.id, {"en": "Secret plans", "ar": ""}, [LINK], [it.handbook, it.draft])
        [entry] = AuditEntry.objects.filter(action="department.home_changed")
        assert (entry.actor_id, entry.target_id, entry.after) == (desk.mona.id, str(it.id), {"links": 1, "pins": 2})
        assert "Secret" not in str(entry.before) + str(entry.after)

    def test_who_may_not_change_it(self, it):
        assert refusal(save(it.adam, it.id)) == FORBIDDEN
        assert refusal(save(it.nour, it.id)) == NOT_FOUND
        assert not AuditEntry.objects.filter(action="department.home_changed").exists()

    @pytest.mark.parametrize(
        "links",
        [
            [{**LINK, "url": "http://desk.example.com"}],
            [{**LINK, "url": "javascript:alert(1)"}],
            [{**LINK, "title_en": "", "title_ar": ""}],
            [LINK] * 13,
        ],
    )
    def test_links_are_https_with_a_title_and_at_most_twelve(self, it, links):
        assert refusal(save(it.mona, it.id, links=links)) == INVALID

    def test_about_is_at_most_a_thousand_characters(self, it):
        assert save(it.mona, it.id, {"en": "x" * 1000, "ar": "ب" * 1000}).status_code == 200
        assert refusal(save(it.mona, it.id, {"en": "x" * 1001, "ar": ""})) == INVALID
