# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from orgdesk.ai.assistant import help
from orgdesk.core.permissions import ORG_AUDIT_READ, PROJECT_MANAGE
from orgdesk.tests.give import ORG, give

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.fr("FR-34.7")]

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


@pytest.mark.fr("FR-34.8")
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
            assert "**" not in text.body and "<" not in text.body


def test_a_text_is_plain_and_its_page_is_the_persons_own(sara):
    found, _ = help.find("personal tasks", "en", sara)
    assert found.page == f"/northwind/profile/{sara.id}/personal-tasks"
    assert 'Press "Add personal task"' in found.body
    assert "«إضافة مهمة شخصية»" in help.find("personal tasks", "ar", sara)[0].body


def test_the_page_comes_only_for_who_can_open_it(sara, texts):
    texts(title="Audit log", page="/{workspace}/settings/audit-log", permission=ORG_AUDIT_READ)
    assert help.find("where is the audit log", "en", sara)[0].page is None
    give(sara, [ORG_AUDIT_READ], ORG)
    assert help.find("where is the audit log", "en", sara)[0].page == "/northwind/settings/audit-log"
    texts(title="Audit log", page="/{workspace}/settings/audit-log", permission=PROJECT_MANAGE)
    assert help.find("where is the audit log", "en", sara)[0].page is None


def test_other_texts_that_fit_are_offered(sara):
    found, more = help.find("How do I add a personal task or a sticky note?", "en", sara)
    assert (found.key, more) == ("personal-tasks", [{"key": "stickies", "title": "Stickies"}])
