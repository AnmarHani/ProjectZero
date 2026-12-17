---
name: voice-ClickUp
description: How the product sounds in English and Arabic - plain, exact, and always saying whose move it is
project: ClickUp
type: voice
owner: product
---

# Voice

This file decides how every string a person reads should sound: screens, emails and PDFs. Terms come from [GLOSSARY.md](../GLOSSARY.md); a word in its "Avoid" column never appears in the product. The look this voice belongs to is in [design-ui.md](design-ui.md).

## Identity

Stance: a capable colleague at the next desk, who tells you where your request is and what happens next.
Person: "you" for the reader; the product has no "I" and no "we". The one exception is the request question on Home in Arabic (see below).
Commitment: commits. It states what happened, who has to act, and when. It hedges only when the system does not know.

## Base

Straight Line 70 / Friend Who Knows 30. Straight Line gives short, literal sentences for work screens, errors and admin pages. Friend Who Knows adds one degree of warmth on Home's request widget, in empty states and in emails to requesters.

## Dials by surface

| Surface                                                 | Formality  | Warmth | Humor | Rhythm                                          |
| ------------------------------------------------------- | ---------- | ------ | ----- | ----------------------------------------------- |
| Home request widget, a request as its requester sees it | low to mid | mid    | none  | short sentences                                 |
| Your work tabs, department queue                        | mid        | low    | none  | fragments allowed in tables                     |
| Builders and org admin pages                            | mid        | low    | none  | even; one fact per sentence                     |
| Errors and refusals                                     | mid        | low    | none  | what happened, why, what to do                  |
| Emails                                                  | mid        | mid    | none  | subject carries the status; body under 80 words |
| PDF reports for clients                                 | high       | low    | none  | full sentences, no product terms                |

## Move set

- **Say whose move it is.** Every status sentence names the next person or group: "Waiting for Huda Al-Sayed since Tuesday."
- **Buttons are verbs that name the result,** and the same word follows through: "Send request", then "Sent."; "Send back", then "Sent back to Sara."
- **An error has three parts:** what happened, why, what to do now. It never blames and never says "please".
- **A refusal names the thing that blocks it:** "Add at least one resolver before publishing."
- **Numbers before adjectives:** "31 MB. The limit is 25 MB." not "The file is too large."
- **Consequences come before the action, in the dialog:** who will see it, who is told, whether it can be undone.
- **An empty screen says what will appear there** and, when the person can act, how to start.
- **Sentence case everywhere.** No exclamation marks, no emoji, no "successfully", no "oops".
- **One string is one whole sentence** with named placeholders. No sentence is assembled from fragments, because Arabic word order and agreement differ.

## Words in

request, request type, approval, step, decision, approve, send back, reject, queue, take, resolve, time target, stand-in, personal task, work item, dashboard, card, doc, organization, org admin, emergency access, "can read", "is told", "waiting for", "late by", "left".

## Words out

ticket, issue, workflow, SLA, delegate, deputy, permission denied, invalid, submit (on buttons), please, sorry, oops, successfully, simply, just, user (for a person), superuser, workspace (the organization, or its name), page (for a doc; a page of a list or of the app stays a page), god mode.

## Anti-voice (never do this)

- Cheerfulness about routine work: "All caught up!", "Great job!".
- System language shown to people: "Error 403", "Validation failed", "null".
- Blame: "You entered an invalid date."
- Vague status: "Pending", "Processing", "In review" without saying who has it.
- Marketing verbs: streamline, empower, seamless.

## English: before and after

| Where                   | Before                                        | After                                                                                                             |
| ----------------------- | --------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Status                  | Pending approval                              | Waiting for approval. Step 2 of 3: IT budget. Waiting for Huda Al-Sayed since Tuesday.                            |
| Send button             | Submit                                        | Send request                                                                                                      |
| After sending           | Your request has been submitted successfully! | Sent. Your request is IT-142.                                                                                     |
| Field error             | Invalid input                                 | Enter the price as a number, for example 1850.                                                                    |
| File refused            | Upload failed: file too large                 | quote.pdf is 31 MB. The limit is 25 MB.                                                                           |
| No access               | 403 Forbidden. You do not have permission.    | This page does not exist, or you do not have access to it.                                                        |
| Empty approvals         | No pending items                              | Nothing is waiting for you. New requests that need your decision appear here and in your email.                   |
| Reject dialog           | Are you sure?                                 | Why are you rejecting it? Rejecting closes the request. It cannot be undone.                                      |
| Decided by someone else | Conflict: task already completed              | Omar Khalil already approved this step. Nothing more is needed from you.                                          |
| Emergency access        | Warning: this action will be logged           | You will be able to read IT-142 for 24 hours. The IT department managers are told now, with your name and reason. |
| Email subject           | [OrgDesk] Notification: action required       | IT-142 needs your decision: New laptop for design work                                                            |
| SMTP test               | SMTP error 535                                | The relay refused the sign-in. Check the username and password.                                                   |

## Arabic

**Register.** Modern Standard Arabic in its light, modern form: the register of a well-written bank or government app. No dialect, no classical flourishes. This was chosen because staff may come from several countries and a workplace tool should read the same to all of them.

**How it was written.** The Arabic strings were composed in Arabic from the meaning, not translated from the English strings. They were not checked against live Arabic products and have not been read by a native reviewer. FR-07.6 requires that review before release; the reviewer may change any term below.

**Rules.**

- **Buttons and menu items use the verbal noun,** not the imperative: حفظ، إرسال، إلغاء، موافقة، رفض. The imperative is gendered (ابحث, ابحثي); the verbal noun is not.
- **Address the reader in forms that are written the same for a man and a woman:** the attached pronoun (طلباتك، قرارك، بانتظارك), "يمكنك" followed by a verbal noun, a nominal sentence, or a passive. Avoid second-person present verbs (تستطيع, ترى), which are gendered.
- **Do not make a verb agree with a person's name.** The product does not know anyone's gender. Write the action as a noun and attach the name: «موافقة من عمر خليل», «بانتظار قرار هدى السيد», «الطلب قيد التنفيذ لدى لينا منصور»; not «وافق عمر خليل».
- **The request question on Home is the one place the product says "we":** «بماذا نساعدك يا سارة؟». The literal form «ماذا تحتاج؟» is gendered.
- **Arabic punctuation:** ، ؛ ؟ and « ». No Latin comma or question mark inside Arabic text.
- **Sentences may be longer than in English** and joined with و where English would start a new sentence. Chopped two-word sentences read as machine output.
- **No «قم بـ» and no «من خلال»** as filler. «إرسال الطلب», not «قم بإرسال الطلب».
- **Digits are Western (0 to 9), dates Gregorian,** and counted nouns follow Arabic number agreement through plural rules in the string files (موافقة واحدة، موافقتان، 3 موافقات، 11 يومًا).
- **Codes, emails, file names and product names in Latin letters stay as they are** and are isolated so they do not reorder.

**Terms.**

| English              | Arabic          | English               | Arabic                    |
| -------------------- | --------------- | --------------------- | ------------------------- |
| Request              | طلب             | Request type          | نوع الطلب                 |
| Requester            | مقدّم الطلب     | Approver              | المعتمِد                  |
| Resolver             | المنفّذ         | Stand-in              | البديل                    |
| Approval chain       | سلسلة الموافقات | Approval step         | خطوة الموافقة             |
| Queue                | قائمة القسم     | Time target           | المدة المستهدفة           |
| Department           | قسم             | Group                 | مجموعة                    |
| Manager              | المدير المباشر  | Department manager    | مدير القسم                |
| Org admin            | مسؤول المؤسسة   | Emergency access      | الوصول الطارئ             |
| Task                 | مهمة            | Personal task         | مهمة شخصية                |
| Project              | مشروع           | Client                | عميل                      |
| Dashboard            | لوحة            | Card                  | بطاقة                     |
| Form                 | نموذج           | Custom field          | حقل مخصص                  |
| Formula              | صيغة            | Audit log             | سجل التدقيق               |
| Your work            | عملك            | Approvals (tab)       | الموافقات                 |
| Personal tasks (tab) | المهام الشخصية  | Requests (tab)        | الطلبات                   |
| To resolve (tab)     | طلبات للتنفيذ   | Departments (sidebar) | الأقسام                   |
| Request type         | نوع الطلب       | New request           | طلب جديد                  |
| Waiting for you      | بانتظارك        | Read and decide       | قراءة واتخاذ القرار       |
| Requester            | مقدّم الطلب     | Who can read this     | من يستطيع قراءة هذا الطلب |
| Approve              | موافقة          | Send back             | إعادة للتعديل             |
| Reject               | رفض             | Take                  | استلام                    |

**Statuses.** مسودة، بانتظار الموافقة، مطلوب تعديل، مفتوح، قيد التنفيذ، بانتظار مقدّم الطلب، تم الحل، مغلق، مرفوض، ملغى.

**Before and after.**

| Where            | Before (translated from English)      | After (written in Arabic)                                                                       |
| ---------------- | ------------------------------------- | ----------------------------------------------------------------------------------------------- |
| Status           | في انتظار الموافقة المعلقة            | بانتظار الموافقة. الخطوة 2 من 3: ميزانية تقنية المعلومات، بانتظار قرار هدى السيد منذ الثلاثاء.  |
| Send button      | قم بإرسال الطلب                       | إرسال الطلب                                                                                     |
| After sending    | تم تقديم طلبك بنجاح!                  | تم الإرسال. رقم طلبك IT-142.                                                                    |
| Search hint      | ابحث عن ما تحتاجه                     | بحث، مثلًا: حاسوب أو إجازة                                                                      |
| File refused     | فشل الرفع: الملف كبير جدًا            | حجم الملف quote.pdf هو 31 ميغابايت، والحد الأقصى 25 ميغابايت.                                   |
| No access        | ليس لديك إذن للوصول، خطأ 403          | هذه الصفحة غير موجودة، أو ليست متاحة لك.                                                        |
| Empty approvals  | لا توجد عناصر معلقة                   | لا شيء بانتظارك. تظهر هنا وفي بريدك الطلبات الجديدة التي تحتاج إلى قرارك.                       |
| Reject dialog    | هل أنت متأكد؟                         | ما سبب الرفض؟ الرفض يغلق الطلب، ولا يمكن التراجع عنه.                                           |
| Decision note    | قرارك نهائي وسيتم تسجيله من خلال اسمك | قرارك نهائي ويُسجَّل باسمك.                                                                     |
| Stand-in record  | هدى السيد وافقت نيابةً عن عمر خليل    | موافقة من هدى السيد عن عمر خليل                                                                 |
| Emergency access | تحذير: سيتم تسجيل هذا الإجراء         | ستتاح لك قراءة الطلب IT-142 مدة 24 ساعة، ويُبلَّغ مديرو قسم تقنية المعلومات الآن باسمك وبالسبب. |

## AI text

AI screens use the same voice as errors: literal, short, and exact about time. The product never calls the AI "I", never gives it a name, and never says "thinking" or "magic". It says what the server is doing and how long it has taken.

| Moment              | English                                                                                      | Arabic                                                                           |
| ------------------- | -------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| Button              | AI                                                                                           | الذكاء الاصطناعي                                                                 |
| Where the text goes | Only the selected text and your instruction go to {organization}'s AI server.                | يُرسَل النص المحدد وتعليماتك فقط إلى خادم الذكاء الاصطناعي لدى {organization}.   |
| Waiting             | Waiting for the AI server. 12 seconds so far.                                                | بانتظار خادم الذكاء الاصطناعي. مضت 12 ثانية.                                     |
| Slow start          | The first answer after a pause can take a minute while the model loads.                      | قد تستغرق أول إجابة بعد توقف دقيقة إلى أن يُحمَّل النموذج.                       |
| Writing             | Response, still being written. 34 seconds so far.                                            | الإجابة قيد الكتابة. مضت 34 ثانية.                                               |
| Stop                | Stop                                                                                         | إيقاف                                                                            |
| Stopped             | You stopped it after 34 seconds. This is what was written.                                   | أُوقفت بعد 34 ثانية. هذا ما كُتب.                                                |
| Accept              | Replace selection · Insert below · Try again · Discard                                       | استبدال النص المحدد · إدراج أسفله · إعادة المحاولة · تجاهل                       |
| No answer           | The AI server did not answer within 2 minutes. Your text has not been changed.               | لم يُجب خادم الذكاء الاصطناعي خلال دقيقتين. لم يتغير نصك.                        |
| Too long            | This is too much text for the AI server. Select less text and try again.                     | النص أطول مما يقبله خادم الذكاء الاصطناعي. يلزم تحديد نص أقصر ثم إعادة المحاولة. |
| Proposals           | 5 proposals. Nothing is saved until you press Create.                                        | 5 مقترحات. لا يُحفظ شيء قبل الضغط على «إنشاء».                                   |
| Unknown person      | Nobody called "sam" in this project.                                                         | لا أحد باسم «sam» في هذا المشروع.                                                |
| Unreadable answer   | The AI server's answer could not be read, so nothing was proposed. Your notes are unchanged. | تعذرت قراءة إجابة خادم الذكاء الاصطناعي، فلم يُقترح شيء. ملاحظاتك كما هي.        |
| Filter answer       | The filter gives the result, not the AI. It shows only requests you can open.                | النتيجة من عامل التصفية لا من الذكاء الاصطناعي، وتشمل الطلبات المتاحة لك فقط.    |
| Activity line       | Made with AI help                                                                            | أُنشئ بمساعدة الذكاء الاصطناعي                                                   |
| Test passed         | It works. {model} answered in 14 seconds.                                                    | الاتصال يعمل. أجاب {model} خلال 14 ثانية.                                        |
| Public address      | This address is on the public internet. Text people send will leave your network.            | هذا العنوان على الإنترنت العام. النصوص المرسلة ستغادر شبكتكم.                    |

## Rejections (append-only, dated)

- 2026-12-17: rejected "What can we help you with today?" for the English portal question: longer and service-desk generic. Chosen: "What do you need, Sara?".
- 2026-12-17: rejected "Submit" on any button: it names the mechanism, not the result. Chosen: "Send request".
- 2026-12-17: rejected "Pending" as a status word: it does not say who has it. Chosen: "Waiting for approval" plus the step and the person.
- 2026-12-17: rejected the Arabic imperative on buttons and hints (ابحث، احفظ): gendered. Chosen: the verbal noun.
- 2026-12-17: rejected a confirmation question before Approve ("Are you sure?"): it slows every decision. Chosen: a standing line, "Your decision is final and is recorded with your name."
- 2026-12-17: rejected a separate portal, "My approvals" and "My work" as names of areas: the owner asked for Plane's own pages. Chosen: Plane's "Home" and "Your work", with tabs "Personal tasks", "Requests", "To resolve", "Approvals".
- 2026-12-17: rejected "Thinking…", "Generating…" and any name for the AI: they hide what is happening on a slow server. Chosen: "Waiting for the AI server" and "still being written", each with the seconds so far.
- 2026-12-17: rejected Plane's "By using this feature, you consent to sharing the message with a 3rd party service": the server is the organization's own. Chosen: a line that names the organization and what is sent.
- 2026-12-17: rejected an Approve button on Home and in list rows: a decision is final and needs the request in view. Chosen: "Read and decide".
