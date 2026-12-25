# SPDX-License-Identifier: AGPL-3.0-only

"""The help center: who finds which article, and how."""

import pytest
from django.test import Client

from projectzero.ai.assistant import help, help_center
from projectzero.core.permissions import DEPT_TYPES_MANAGE, ORG_AUDIT_READ, ORG_PEOPLE_MANAGE, ORG_SETTINGS_MANAGE
from projectzero.org import changes, departments
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("assistant")]

FOR_ADMINS = {key for key, entry in help_center.ENTRIES.items() if entry.is_for_admins}


@pytest.fixture
def sara(workspace, make_user):
    return make_user("sara@example.com")


def get(user, address="", **query):
    client = Client()
    if user:
        client.force_login(user)
    answer = client.get(f"/api/pz/help/{address}", query)
    return answer.status_code, answer.json()


def keys(user):
    return {article["key"] for group in get(user)[1]["groups"] for article in group["articles"]}


def test_the_catalogue_and_the_texts_are_the_same_articles():
    assert help_center.ENTRIES.keys() == help._texts("en").keys() == help._texts("ar").keys()
    for key, entry in help_center.ENTRIES.items():
        assert set(entry.related) <= help_center.ENTRIES.keys() - {key}, key


def test_everybody_reads_the_articles_for_everybody(sara):
    assert keys(sara) == help_center.ENTRIES.keys() - FOR_ADMINS
    status, article = get(sara, "personal-tasks/")
    assert status == 200 and article["title"] == "Personal tasks"
    assert article["page"] == f"/northwind/profile/{sara.id}/personal-tasks"
    assert "**Add personal task**" in article["body"]
    assert article["group"]["title"] == "Tasks and projects"


def test_an_admin_article_does_not_exist_for_others(sara):
    missing = get(sara, "there-is-no-such-article/")
    assert missing[0] == 404
    for key in sorted(FOR_ADMINS):
        assert get(sara, f"{key}/") == missing, key
    assert not FOR_ADMINS & {found["key"] for found in get(sara, q="audit log")[1]["results"]}


def test_nobody_is_sent_to_an_article_that_is_not_theirs(sara):
    for key in sorted(help_center.ENTRIES.keys() - FOR_ADMINS):
        related = {link["key"] for link in get(sara, f"{key}/")[1]["related"]}
        assert not related & FOR_ADMINS, key


@pytest.mark.parametrize(
    "permission, theirs",
    [
        (ORG_PEOPLE_MANAGE, {"invite-people", "change-a-manager", "deactivate-a-person"}),
        (ORG_AUDIT_READ, {"audit-log"}),
        (
            ORG_SETTINGS_MANAGE,
            {"setup-guide", "name-and-logo", "what-automations-may-do", "updates", "address-and-https"},
        ),
    ],
)
def test_whoever_runs_something_reads_about_that(sara, permission, theirs):
    give(sara, [permission], ORG)
    assert keys(sara) & FOR_ADMINS == theirs


def test_a_department_is_enough_for_its_articles(sara):
    with changes.change(sara) as ch:
        department = departments.create(ch, code="IT", name_en="IT", name_ar="")
    give(sara, [DEPT_TYPES_MANAGE], {"department": department.id})
    assert keys(sara) & FOR_ADMINS == {
        "ask-only-when-it-matters",
        "copy-a-request-type",
        "create-a-request-type",
        "set-approval-handover",
    }


@pytest.mark.parametrize(
    "typed, key",
    [
        ("How do I send a request?", "send-a-request"),
        ("stick", "stickies"),
        ("due da", "set-dates"),
        ("مخطط زم", "timeline"),
        ("ملاحظات لاص", "stickies"),
    ],
)
def test_search_answers_while_somebody_types(sara, typed, key):
    assert key in [found["key"] for found in get(sara, q=typed)[1]["results"]][:3]


def test_search_finds_nothing_for_nonsense(sara):
    assert get(sara, q="zzz qqq")[1] == {"results": []}
    assert get(sara, q="?")[1] == {"results": []}


def test_the_language_is_that_of_the_person(sara):
    sara.profile.language = "ar"
    sara.profile.save()
    assert get(sara, "stickies/")[1]["title"] == help._texts("ar")["stickies"].title


def test_only_for_people_who_are_signed_in():
    assert get(None)[0] == 401
    assert get(None, "stickies/")[0] == 401
