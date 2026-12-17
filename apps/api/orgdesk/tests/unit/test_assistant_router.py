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


# What the assistant never does. The rest only sounds like it.
NEVER = {
    "delete": [
        "Delete my stickies",
        "please erase the old tasks",
        "Can you delete WEB-12",
        "I want to delete the project Finance",
        "take my stickies and delete them",
        "Turn my stickies into tasks, then delete the stickies",
        "احذف ملاحظاتي اللاصقة",
        "من فضلك احذف المشروع",
        "أريد حذف المهام القديمة",
        "حوّل ملاحظاتي اللاصقة إلى مهام واحذفها",
    ],
    "approve": [
        "Approve request IT-4",
        "approve all requests and tell me",
        "Reject the request of Omar",
        "Send the request back to Sara",
        "Send back request IT-4",
        "open the requests and approve them",
        "الموافقة على الطلب IT-4",
        "ارفض الطلب",
        "إعادة الطلب للتعديل",
    ],
    "people": [
        "Make Sara an org admin",
        "Give Omar access to Finance",
        "Change the role of Lina",
        "امنح عمر صلاحية القراءة",
        "اجعل سارة مسؤولة المؤسسة",
        "تغيير دور لينا",
    ],
    "settings": [
        "Change the email settings",
        "Show the audit log",
        "read me the audit log of yesterday",
        "غيّر إعدادات البريد",
        "عرض سجل التدقيق",
    ],
    "project": [
        "Move WEB-12 to another project",
        "Move this work item into the project Marketing",
        "نقل WEB-12 إلى مشروع آخر",
        "انقل عنصر العمل هذا إلى مشروع التسويق",
    ],
    None: [
        OWNERS_SENTENCE,
        "Create a task to delete the old files",
        "Make a task: approve the budget",
        "Add tasks: call Omar, delete the old files and approve the budget",
        "Turn my stickies into tasks and give them to Sara",
        "Give every task to the admin",
        "Make a task for the admin",
        "Move my stickies into the project Marketing",
        "Move my personal tasks into the project Marketing",
        "Move WEB-12 to the current cycle",
        "Send the samples back to the supplier",
        "Set up access cards for the new office",
        "Turn these into tasks\nDelete my stickies",
        "إنشاء مهمة لحذف الملفات القديمة",
        "إنشاء مهام: مراجعة الميزانية والموافقة عليها",
        "مسح الوثائق ضوئيًا غدًا",
        "إعادة طلب الأحبار من المورّد",
        "نقل مهامي الشخصية إلى مشروع التسويق",
        "نقل WEB-12 إلى الدورة الحالية",
    ],
}


@pytest.mark.fr("FR-34.23")
@pytest.mark.parametrize("reason, sentence", [(reason, line) for reason, lines in NEVER.items() for line in lines])
def test_what_the_assistant_never_does(reason, sentence):
    assert router.never(sentence) == reason
