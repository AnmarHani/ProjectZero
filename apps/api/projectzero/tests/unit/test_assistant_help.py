# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from projectzero.ai.assistant import help
from projectzero.core import permissions
from projectzero.core.permissions import ORG_AUDIT_READ, ORG_PEOPLE_MANAGE, PROJECT_MANAGE
from projectzero.tests.give import ORG, give

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("assistant")]

QUESTIONS = {
    "en": [
        ("How do I send a request?", "send-a-request"),
        ("how can I ask the IT department for a new laptop", "send-a-request"),
        ("Where do I submit a leave request?", "send-a-request"),
        ("how do I order a chair for the meeting room on floor 2 and send the request to finance", "send-a-request"),
        ("How do I add a personal task?", "personal-tasks"),
        ("where are my own tasks", "personal-tasks"),
        ("What is a personal task?", "personal-tasks"),
        ("How do I add a sticky?", "stickies"),
        ("what are stickies", "stickies"),
        ("How to jot down a quick note", "stickies"),
        ("How do I approve a request?", "approve-a-request"),
        ("Where are the requests waiting for my approval?", "approve-a-request"),
        ("how do I send a request back to the requester", "approve-a-request"),
        ("How do I resolve a request?", "resolve-a-request"),
        ("how do I take a ticket", "resolve-a-request"),
        ("How do I add a quick link?", "quick-links"),
        ("where can I save a bookmark", "quick-links"),
        ("How do I invite someone?", "invite-people"),
        ("how do I add a new employee", "invite-people"),
        ("How do I deactivate a user?", "deactivate-a-person"),
        ("someone left the company, how do I remove their account", "deactivate-a-person"),
        ("How do I change someone's manager?", "change-a-manager"),
        ("How do I create a department?", "create-a-department"),
        ("how do I add a new division", "create-a-department"),
        ("How do I create a group of approvers?", "create-a-team"),
        ("How do I create a role?", "roles"),
        ("what permissions does a viewer have", "roles"),
        ("How do I give someone access to a project?", "give-a-role"),
        ("how do I remove someone's access", "give-a-role"),
        ("How do I make a new request type?", "create-a-request-type"),
        ("how do I build a form for requests", "create-a-request-type"),
        ("how do I add an approval step", "create-a-request-type"),
        ("How do I add a custom field?", "custom-fields"),
        ("how do I add a column with a dropdown", "custom-fields"),
        ("How do I create a project?", "create-a-place"),
        ("how do I make a list for routine tasks", "create-a-place"),
        ("where is the audit log", "audit-log"),
        ("who changed this setting", "audit-log"),
        ("how do I set up the AI", "ai-server"),
        ("how do I connect ollama", "ai-server"),
    ],
    "ar": [
        ("كيف أرسل طلبًا؟", "send-a-request"),
        ("كيف أرسل طلبا", "send-a-request"),
        ("كيف يمكنني تقديم طلب إجازة؟", "send-a-request"),
        ("كيف أطلب حاسوبًا من قسم تقنية المعلومات؟", "send-a-request"),
        ("أين المهام الشخصية؟", "personal-tasks"),
        ("كيف أضيف مهمة شخصية؟", "personal-tasks"),
        ("كَيْفَ أُضيفُ مُهِمَّةً شَخْصِيَّةً؟", "personal-tasks"),
        ("ما هي الملاحظات اللاصقة؟", "stickies"),
        ("كيف أكتب ملاحظه لاصقه", "stickies"),
        ("كيف أرتب ملاحظاتي اللاصقة؟", "stickies"),
        ("كيف أوافق على طلب؟", "approve-a-request"),
        ("أين الطلبات التي تنتظر موافقتي؟", "approve-a-request"),
        ("كيف أنفذ طلبًا؟", "resolve-a-request"),
        ("كيف أستلم تذكرة؟", "resolve-a-request"),
        ("كيف أضيف رابطًا سريعًا؟", "quick-links"),
        ("كيف أدعو موظفًا جديدًا؟", "invite-people"),
        ("كيف أوقف حساب موظف غادر الشركة؟", "deactivate-a-person"),
        ("كيف أغير المدير المباشر لموظف؟", "change-a-manager"),
        ("كيف أنشئ قسمًا؟", "create-a-department"),
        ("كيف أنشئ فريقًا؟", "create-a-team"),
        ("كيف أنشئ دورًا جديدًا؟", "roles"),
        ("كيف أمنح شخصًا دورًا في مشروع؟", "give-a-role"),
        ("كيف أنشئ نوع طلب جديد؟", "create-a-request-type"),
        ("كيف أضيف حقلًا مخصصًا؟", "custom-fields"),
        ("كيف أنشئ قائمة مهام؟", "create-a-place"),
        ("أين سجل التدقيق؟", "audit-log"),
        ("كيف أشغل الذكاء الاصطناعي؟", "ai-server"),
    ],
}


@pytest.fixture
def sara(workspace, make_user):
    return make_user("sara@example.com")


@pytest.fixture
def texts(monkeypatch):
    """`texts(title="Audit log")`: the only help text there is, in both languages."""

    def only(**facts):
        blank = {"key": "only", "title": "", "words": "", "body": "", "page": None, "permission": None}
        text = help.Text(**{**blank, **facts})
        monkeypatch.setattr(help, "_texts", lambda language: {"only": text})
        help._indexed.cache_clear()

    yield only
    help._indexed.cache_clear()


@pytest.mark.parametrize("language, question, key", [(lang, *row) for lang, rows in QUESTIONS.items() for row in rows])
def test_the_text_that_answers_a_question(sara, language, question, key):
    found, _ = help.find(question, language, sara)
    assert found.key == key


@pytest.mark.feature("assistant")
@pytest.mark.parametrize(
    "question",
    [
        "How do I bake bread?",
        "Where is the printer invoice task?",
        "What does Omar write in the request of finance about WEB-12?",
        "How do I?",
        "?",
        "كيف أخبز الخبز؟",
        "أين فاتورة الطابعة في مشروع الموقع؟",
    ],
)
def test_a_question_about_nothing_we_ship(sara, question):
    assert help.find(question, "en", sara) == (None, [])


def test_the_text_is_in_the_language_of_the_person(sara):
    english, _ = help.find("كيف أرسل طلبًا؟", "en", sara)
    arabic, _ = help.find("How do I send a request?", "ar", sara)
    assert (english.title, arabic.title) == ("Send a request", "إرسال طلب")


def test_every_text_exists_in_both_languages():
    assert help._texts("en").keys() == help._texts("ar").keys()
    for language in ("en", "ar"):
        for text in help._texts(language).values():
            assert text.title and text.words and len(text.body.split()) <= 120
            # A star that is shown has a stroke before it.
            assert text.body.replace("\\*", "").count("**") % 2 == 0 and "<" not in text.body


@pytest.mark.parametrize("key", sorted(help._texts("en")))
def test_both_languages_lead_to_the_same_page_for_the_same_people(key):
    english, arabic = help._texts("en")[key], help._texts("ar")[key]
    assert (english.page, english.permission) == (arabic.page, arabic.permission)
    known = {value for value in vars(permissions).values() if isinstance(value, str) and "." in value}
    assert english.permission is None or english.permission in known
    assert english.page is None or english.page.format(workspace="w", person="p").startswith("/w")


def test_a_text_is_plain_and_its_page_is_the_persons_own(sara):
    found, _ = help.find("personal tasks", "en", sara)
    assert found.page == f"/northwind/profile/{sara.id}/personal-tasks"
    assert 'Press "Add personal task"' in found.body and "**" not in found.body
    assert "«إضافة مهمة شخصية»" in help.find("personal tasks", "ar", sara)[0].body


def test_the_page_comes_only_for_who_can_open_it(sara, texts):
    texts(title="Audit log", page="/{workspace}/settings/audit-log", permission=ORG_AUDIT_READ)
    assert help.find("where is the audit log", "en", sara)[0].page is None
    give(sara, [ORG_AUDIT_READ], ORG)
    assert help.find("where is the audit log", "en", sara)[0].page == "/northwind/settings/audit-log"
    texts(title="Audit log", page="/{workspace}/settings/audit-log", permission=PROJECT_MANAGE)
    assert help.find("where is the audit log", "en", sara)[0].page is None


def test_a_settings_page_comes_only_for_who_manages_it(sara):
    assert help.find("How do I invite someone?", "en", sara)[0].page is None
    give(sara, [ORG_PEOPLE_MANAGE], ORG)
    assert help.find("How do I invite someone?", "en", sara)[0].page == "/northwind/settings/members"


def test_other_texts_that_fit_are_offered(sara):
    found, more = help.find("How do I add a personal task or a sticky note?", "en", sara)
    assert found.key == "personal-tasks"
    assert more[0] == {"key": "stickies", "title": "Stickies"}
