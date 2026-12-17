# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from orgdesk.ai.assistant import router

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-34.6")]

OPEN_ITEM = {"item": "5f2b7c1e-8f53-4f3f-9d0a-111111111111"}
OWNERS_SENTENCE = (
    "take all my stickies and organize it as organized tasks for example, and put the first two as on progress. "
    "and complete the last two"
)
SENTENCES = {
    "help": [
        "how do i send a request?",
        "How do I bake bread",  # No text has the answer, and the panel says so. It is still no instruction.
        "How to use stickies",
        "How can I add a personal task?",
        "Where do I find my personal tasks?",
        "What is a sticky?",
        "Please, can I send a request to finance?",
        "كيف أرسل طلبًا؟",
        "كَيْفَ أضيف مهمة شخصية",
        "اين المهام الشخصية؟",
        "ما هي الملاحظات اللاصقة؟",
        "هل يمكنني إرسال طلب إلى قسم المالية؟",
    ],
    "find": [
        "what is overdue for me?",
        "Which work items are due this week",
        "who works on the website",
        "Show me everything assigned to Sara",
        "please list my open work items",
        "How many are late?",
        "Where is the invoice for the printer?",  # Begins like a how-to question, and no help text fits.
        "Can you put WEB-12 in progress?",
        "ما المتأخر من مهامي؟",
        "كم عنصر عمل متأخر",
        "عرض العناصر ذات الأولوية العالية",
        "أين فاتورة الطابعة؟",
    ],
    "do": [
        OWNERS_SENTENCE,
        "Put WEB-12 in progress",
        "Create a task to summarize the report",
        "Summarize WEB-12 and WEB-14",
        "Summarize my week",
        "Findings of today: make a task for each",
        "Make tasks of these notes\n- call Omar?\nWhat about the van?",
        "Listen to the recording, then add a personal task",
        "حوّل ملاحظاتي اللاصقة إلى مهام",
        "إنشاء مهمة للاتصال بالمطبعة غدًا",
        "نقل WEB-12 إلى الدورة الحالية",
        "تلخيص WEB-12 و WEB-14",
    ],
    "summary": [
        "Summarize WEB-12",
        "summarise web-12 for me",
        "Please summarize WEB-12",
        "Summarize WEB-12, only what happened to WEB-12 this week",
        "Summarize A1B-7\nwith the newest comments",
        "SUMMARIZE WEB-12.",
        "لخّص WEB-12",
        "لخص WEB-12",
        "تلخيص WEB-12",
        "تلخيص العنصر WEB-12",
        "من فضلك لخّص WEB-12",
        "تَلْخِيص التعليقات في WEB-12",
    ],
}
ALL = [(kind, sentence) for kind, sentences in SENTENCES.items() for sentence in sentences]


@pytest.mark.parametrize("kind, sentence", ALL)
def test_the_kind_of_a_sentence(kind, sentence):
    assert router.kind(sentence, None, {}) == kind


@pytest.mark.parametrize("kind, sentence", ALL)
def test_what_the_person_chose_wins(kind, sentence):
    for chosen in set(router.KINDS) - {kind}:
        assert router.kind(sentence, chosen, OPEN_ITEM) == chosen


@pytest.mark.parametrize("sentence", ["Summarize this work item", "تلخيص عنصر العمل هذا"])
def test_a_summary_is_of_one_item_that_is_named_or_open(sentence):
    assert router.kind(sentence, None, OPEN_ITEM) == "summary"
    assert router.kind(sentence, None, {"item": None}) == "do"
    assert router.kind("Summarize WEB-12 and WEB-14", None, OPEN_ITEM) == "do"
