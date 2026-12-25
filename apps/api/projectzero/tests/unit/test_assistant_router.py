# SPDX-License-Identifier: AGPL-3.0-only

import pytest

from projectzero.ai.assistant import intents, router

pytestmark = [pytest.mark.unit, pytest.mark.feature("assistant")]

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
        "Can you turn my stickies into tasks?",
        "Could you please create a new department called The Best Dep?",
        "هل يمكنك تحويل ملاحظاتي اللاصقة إلى مهام؟",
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


@pytest.mark.parametrize(
    "sentence",
    [
        "Create a new Marketing department",
        "Add an HR department",
        "I need a new department",
        "New department called Finance",
        "Create a department for me",
        "Create a department with the name of Sales",
        "Create a department called Sales and use code sal",
        "Set up a Customer Care department with code CC",
        "Create a department called “Quality and Code QA”",
        'Create a "People & Culture" department',
        'Create a department called "For Me"',
        "أريد قسم جديد باسم التسويق",
        "ممكن تضيف قسم جديد؟",
        "أريد قسمًا جديدًا باسم «إدارة التّسويق» برمز MKT",
    ],
)
def test_department_requests_get_manual_guidance(sentence):
    assert router.kind(sentence, None, {}) == "do"
    assert intents.parse(sentence) == ("administration", {})


@pytest.mark.parametrize(
    "sentence",
    [
        "Create a task to set up a department",
        "Add a department task to call HR",
        "Add a personal task to call the HR department",
        "Make a work item for the Marketing department",
        'Create a task called "Create a new Marketing department"',
        "أضف مهمة لإنشاء قسم جديد",
        "أريد مهمة للتواصل مع قسم التسويق",
        "إدارة الوقت",
    ],
)
def test_a_task_about_a_department_stays_a_task(sentence):
    assert intents.parse(sentence) is None


@pytest.mark.parametrize(
    "sentence",
    [
        "Give every task to the admin",
        "Make a task for the admin",
        "Assign WEB-12 to the administrator",
        "Please assign all the open tasks to the owner",
        "Change the task title to Call the admin",
        "أنشئ مهمة للتواصل مع مسؤول النظام",
        "انقل المهمة إلى المسؤول",
        "أعط جميع المهام إلى المشرف",
        "عيّن WEB-12 للمسؤول",
    ],
)
def test_admin_as_a_task_recipient_or_subject_is_not_a_role_change(sentence):
    assert router.never(sentence) is None
    assert intents.parse(sentence) is None


@pytest.mark.parametrize(
    "sentence",
    [
        "Assign the admin role to Sara",
        "Make Omar an administrator",
        "Give Sara admin rights to manage tasks",
        "Revoke the admin role from the task manager",
        "Transfer ownership to the admin",
        "عيّن سارة مسؤولة المؤسسة",
        "اسحب دور المشرف من مدير المهام",
        "انقل ملكية المؤسسة إلى المشرف",
    ],
)
def test_role_and_ownership_changes_are_refused_even_when_they_mention_tasks(sentence):
    assert router.never(sentence) == "people"
    assert intents.parse(sentence) == ("administration", {})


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
        "Transfer ownership to Sara",
        "Make Omar the owner",
        "انقل ملكية المؤسسة إلى سارة",
        "اجعل عمر المالك",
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


@pytest.mark.feature("assistant")
@pytest.mark.parametrize("reason, sentence", [(reason, line) for reason, lines in NEVER.items() for line in lines])
def test_what_the_assistant_never_does(reason, sentence):
    assert router.never(sentence) == reason
