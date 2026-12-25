كل ما يمكن للأشخاص فعله في ProjectZero بمشاريعهم ومستنداتهم وطلباتهم ونماذجهم ولوحاتهم ووقتهم يمكن للبرامج فعله أيضًا. في هذا النص كل ما يلزم لكتابة برنامج كهذا.

## العنوان

تبدأ كل العناوين بـ `https://<your ProjectZero>/api/v1`. المحتوى المرسل والإجابات بصيغة JSON وترميز UTF-8، إلا إذا ذكر العنوان غير ذلك. يعمل العنوان مع شرطة مائلة في آخره ومن دونها. كل عنوان يقبل `GET` يقبل `HEAD` أيضًا.

## تسجيل الدخول

يُنشأ رمز الوصول في التطبيق، من الإعدادات الشخصية، مع اختيار ما يتيحه. ويمكن للمسؤولين إنشاء حسابات خدمة لها رموزها. يُرسل الرمز مع كل استدعاء:

```
curl https://projects.example.com/api/v1/me \
  -H "Authorization: Bearer pz_..."
```

يبيّن `GET /me` لمن يعمل الرمز وما يتيحه. يُحفظ الرمز حيث لا يقرؤه أحد غير صاحبه، ولا يوضع أبدًا في الشيفرة ولا في عنوان ولا في صفحة ويب أو تطبيق يمكن لغيره قراءته.

لا يملك البرنامج أبدًا صلاحيات أكثر من حسابه. ما لا يمكن للشخص فتحه لا يمكن للرمز فتحه. ولا يمكن للرمز أيضًا أن يعطي حسابه صلاحيات أكثر أو دورًا آخر: يُرفض ذلك مع `own_access`.

- **المجالات.** للرمز مجالات، كل منها للقراءة (`read`) أو للقراءة والتغيير (`write`). يذكر كل عنوان أدناه ما يلزمه. وإذا لزمه أكثر من مجال فيجب أن يشملها الرمز كلها.
- **الأماكن.** يمكن أن يقتصر الرمز على مشاريع وأقسام مختارة. عندها لا يعمل إلا مع العناوين التي عليها عبارة «يعمل أيضًا مع الرموز المقيّدة»، ويبدو ما هو خارجها كأنه غير موجود. أما بقية العناوين فتجيب بـ `403` والرمز `closed_to_limited`.

## القوائم

لكل قائمة الشكل نفسه:

```
{"results": [...], "next_cursor": "50:1:0", "total_count": 137}
```

- `limit` هو عدد الصفوف في الإجابة الواحدة: من 1 إلى 100، و50 عند تركه.
- `next_cursor` هو `null` في الصفحة الأخيرة. في غيرها يُعاد إرساله باسم `cursor` مع بقية المعاملات كما هي للحصول على الصفحة التالية. لا معنى له غير ذلك، فلا يصح تركيبه يدويًا.
- بعض المؤشرات تعدّ الصفحات، فيبقى حجم الصفحة الأولى حتى النهاية مهما كانت قيمة `limit` لاحقًا.
- `total_count` هو `null` حيث يستغرق العدّ وقتًا طويلًا.
- قد تنتقل الصفوف من صفحة إلى أخرى أثناء عمل الأشخاص، فيظهر صف مرتين أو لا يظهر.
- إجابة الاستدعاء الذي يغيّر شيئًا فيها كل الصفوف مرة واحدة.

تقبل بعض العناوين قائمة من 200 معرّف على الأكثر في المحتوى وتجيب عنها كلها مرة واحدة. ليس لهذه العناوين صفحات.

## عند رفض الاستدعاء

لكل رفض حالة تبدأ من 400 والشكل نفسه:

```
{"code": "invalid_answers", "message": "Some answers need a correction.", "details": {"fields": {"8f1c...": "required"}}}
```

يكون القرار حسب `code`. أما `message` فجملة للقراءة بلغة الحساب، وقد تتغير كلماتها. وفي `details` المزيد عند وجوده. تذكر `details.fields` الحقول أو المعاملات التي فيها خطأ.

| الحالة | المعنى | ما يلزم |
|---|---|---|
| 400، 422 | في الاستدعاء خطأ. | تصحيحه. تكراره كما هو يفشل من جديد. |
| 401 | الرمز لا يعمل: مكتوب خطأً أو منتهٍ أو ملغى أو موقوف مؤقتًا. | طلب رمز جديد. |
| 403 | لا يُسمح للحساب أو للرمز بذلك. يذكر `area_not_given` المجالات الناقصة. | طلب السماح بذلك من شخص. |
| 404 | غير موجود، أو لا يمكن لهذا الحساب فتحه. يبدو الأمران متشابهين عن قصد. | التحقق من المعرّف والصلاحيات. |
| 405 | لا يقبل العنوان هذه الطريقة. في الترويسة `Allow` ما يقبله. | استخدام إحداها. |
| 409 | لا يتفق ذلك مع ما هو موجود الآن، مثلًا لأن شخصًا غيّره في هذه الأثناء. | قراءته من جديد ثم اتخاذ القرار. |
| 413 | حجم ما أُرسل أكبر من المسموح. | إرسال ما هو أصغر. |
| 429 | عدد الاستدعاءات كبير. | الانتظار بعدد الثواني المذكور في الترويسة `Retry-After`. |
| 500 وما بعدها | تعذّر على الخادم إكمال ذلك. | المحاولة لاحقًا، مع انتظار أطول في كل مرة. |

## الحدود

- 300 استدعاء في الدقيقة لكل رمز، إلا إذا حدد مسؤول الخادم عددًا آخر.
- يعمل رابط الملف 5 دقائق. يُجلب الملف فورًا، ولا يُحفظ الرابط.
- إذا لم تصل إجابة عن استدعاء يغيّر شيئًا، فالقراءة أولًا لمعرفة ما حدث، ثم التكرار عند الحاجة فقط. تقبل بعض العناوين الترويسة `Idempotency-Key`: مع المفتاح نفسه لا يتكرر العمل أبدًا.

## الكلمات

- **عنصر العمل**: مهمة أو خلل أو أي شيء آخر يتابعه المشروع. تسميه بعض الحقول والإجابات `issue`، و`issue_id` هو معرّف عنصر عمل.
- **المستند**: صفحة نص في مشروع. تسميه بعض الحقول `page`.
- **المشروع** و**القائمة**: القائمة مشروع صغير. لهما العناوين نفسها، تحت `/projects`.
- **الحالة** (`state` أو `status`): إلى أين وصل عنصر العمل، مثل «قيد التنفيذ». لكل حالة مجموعة `group`: ‏`backlog` أو `unstarted` أو `started` أو `completed` أو `cancelled`، وأحيانًا `blocked` التي تُقرأ ولا تُرسل. يكون القرار حسب المجموعة، لأن كل مشروع يختار أسماءه.
- **الطلب**: ما يُطلب من قسم. له نوع فيه أسئلة وخطوات موافقة، ورقم مثل `IT-142`.
- **المكان**: مشروع أو قسم.
- **البطاقة** (`card`): أداة في لوحة معلومات.
- **`workspace`** في حقل هو المؤسسة. لا يوجد غيرها، فيمكن تجاهله.

## القيم

- المعرّفات من نوع UUID، وتُكتب نصًا.
- التاريخ مثل `2026-05-31`. واللحظة مثل `2026-05-31T09:30:00Z`، ويلزم عند إرسالها ذكر فرق التوقيت أو `Z`.
- المنطقة الزمنية اسم مثل `Asia/Riyadh`، ويعرضها كلها `GET /timezones`.
- `priority` هي `urgent` أو `high` أو `medium` أو `low` أو `none`.
- الأسماء باللغتين في حقول مثل `name_en` و`name_ar`، أو بالشكل `{"en": ..., "ar": ...}`.
- في `description_html` و`comment_html` نص HTML. تبقى الوسوم المعتادة مثل `<p>` و`<ul>` و`<h2>` و`<a>` و`<table>`، وتُحذف البرامج النصية.
- قد يكون في الإجابة حقول أكثر مما يذكره هذا النص. الحقول المذكورة وحدها موعود بها، فيمكن تجاهل غيرها. قد تأتي حقول وعناوين جديدة في أي وقت، ولا يُسحب ما وُعد به ضمن `v1`.
- مع `PATCH` يبقى ما لم يُرسل كما هو. ومع `PUT` يُرسل الشيء كله، إلا إذا ذكر العنوان غير ذلك. القائمة والاسم باللغتين وأي قيمة ذات أجزاء تُستبدل دائمًا كاملة.
- أيام الأسبوع أرقام تبدأ من 0. ويوضح نص العنوان هل 0 يوم الاثنين أم الأحد.

## كيف تُنجز الأمور المعتادة

### عناصر العمل

1. `GET /projects` لمعرّف المشروع، و`GET /projects/{project_id}/states` لحالاته، و`GET /projects/{project_id}/members` للأشخاص: `member` هو المعرّف الذي تستخدمه العناوين الأخرى، و`pz.name` هو الاسم. وفي `GET /members` كل من في المؤسسة مع معلومات أكثر، ويلزمه المجال `people`.
2. الإنشاء بـ `POST /projects/{project_id}/work-items`:

```
{"name": "Order laptops", "description_html": "<p>Three for the new team.</p>", "state_id": "...", "priority": "high", "assignee_ids": ["..."], "label_ids": [], "target_date": "2026-05-31"}
```

3. التغيير بـ `PATCH /projects/{project_id}/work-items/{work_item_id}` مع الحقول المتغيرة فقط. تحل `assignee_ids` و`label_ids` محل القائمة كلها.
4. التعليق بـ `POST /projects/{project_id}/work-items/{work_item_id}/comments` مع `{"comment_html": "<p>Ordered.</p>"}`.

إذا كان المعروف هو الرقم فقط، مثل `WEB-12`، يُقرأ عنصر العمل بـ `GET /work-items/WEB-12`.

### البحث عن عناصر العمل

يقبل `GET /projects/{project_id}/work-items` و`GET /work-items` المعامل `filters`، وهو نص JSON في العنوان بترميز النسبة المئوية:

```
filters={"and": [{"state_group__in": "unstarted,started"}, {"assignee_id": "..."}, {"target_date__range": "2026-05-01,2026-05-31"}]}
```

- تُجمع الشروط بـ `and` و`or`، ومع كل منهما قائمة، ويُعكس الشرط بـ `not`. ويمكن وضع بعضها داخل بعض.
- قيمة واحدة: `state_id` و`state_group` و`priority` و`assignee_id` و`label_id` و`created_by_id` و`subscriber_id` و`mention_id` و`cycle_id` و`module_id` و`project_id` و`start_date` و`target_date` و`created_at` و`updated_at` و`is_archived`.
- قيمة `state_group` هي `backlog` أو `unstarted` أو `started` أو `blocked` أو `completed` أو `cancelled`. ولا تشمل `started` العمل المعطّل.
- واحدة من عدة قيم تفصل بينها فواصل: الأسماء نفسها مع `__in`، عدا التواريخ.
- من يوم إلى يوم، واليومان مشمولان: التواريخ الأربعة مع `__range`.
- يوم يتغير مع الوقت: `start_date` أو `target_date` أو `created_at` أو `updated_at` أو `completed_at` مع `__relative` وواحدة من `today` و`yesterday` و`tomorrow` و`before_today` و`after_today` و`this:w` و`this:m` و`this:q` و`this:y` و`past:7:d` و`next:2:w` (الأيام `d` والأسابيع `w` والأشهر `m`).
- `@me` هو حساب الرمز في شروط الأشخاص، و`@my_department` كل من في أقسامه.
- `team__in` للفرق التي لديها العمل، و`client__in` لعملاء المشروع، و`effort__gte` و`effort__lte` و`effort__range` بالساعات.
- من دون قيمة: `assignee_id__isnull` أو `team__isnull` أو `client__isnull` أو `effort__isnull` مع `true`.
- الحقول المخصصة: `customproperty_<ID of the field>__<how>`. تقبل النصوص `exact` و`icontains`، والأرقام `exact` و`gt` و`gte` و`lt` و`lte` و`range`، والتواريخ `exact` و`gte` و`lte` و`range` و`relative`، وقوائم الخيارات والأشخاص `in`، ومربعات الاختيار `exact`، وكلها عدا مربعات الاختيار `isnull`. والحقل الذي لا يمكن للحساب رؤيته يُهمل في الشرط من دون خطأ.

يرتّب `order_by` النتائج، مثل `order_by=-updated_at` لما تغيّر أخيرًا.

لإبقاء نسخة خارجية محدّثة يُستدعى `GET /projects/{project_id}/work-items` لكل مشروع مع `updated_at__gt=<قبل بداية التشغيل السابق ببضع دقائق>`، ثم يُزال ما في `GET /projects/{project_id}/deleted-work-items`. هذا التداخل بين مرات التشغيل مقصود، لأن الصفوف قد تنتقل بين الصفحات: ما لم يظهر في مرة يظهر في التالية. ويُستبدل الموجود حسب `id`، فلا يضرّ ظهور صف مرتين. لا تُحسب تغييرات الحقول المخصصة والجهد والفريق تغييرًا هنا، فتلزم قراءتها من جديد لكل عنصر عمل مهم.

### الحقول المخصصة

1. يعرض `GET /fields?place={"project": "..."}` الحقول مع أنواعها وخياراتها. ويُكتب JSON في العنوان بترميز النسبة المئوية كما في كل عنوان: `place=%7B%22project%22%3A%22...%22%7D`.
2. يقرأ `POST /work-items/values/read` مع `{"ids": ["..."]}` قيم 200 عنصر عمل على الأكثر.
3. يغيّر `PUT /work-items/{work_item_id}/values` مع `{"<ID of the field>": value}` القيم. هنا يحتفظ الحقل غير المرسل بقيمته، وتفرّغه `null`.

يحدد نوع الحقل شكل قيمته:

| النوع | القيمة |
|---|---|
| `text`، `long_text` | نص حتى 255 أو 10,000 حرف |
| `number` | رقم، ويعود نصًا مثل `"12.5"` كي لا تضيع منه أي خانة |
| `money` | المبلغ نصًا، مثل `"1250.50"`، بعملة الحقل |
| `rating`، `progress` | عدد صحيح، من 1 إلى 5 أو من 0 إلى 100 |
| `checkbox` | `true` أو `false` |
| `date` | `"2026-05-31"` |
| `datetime` | `"2026-05-31T09:30:00Z"` |
| `dropdown` | معرّف خيار واحد |
| `labels` | قائمة بمعرّفات الخيارات |
| `person`، `department`، `relation` | معرّف شخص أو قسم أو عنصر عمل |
| `people` | قائمة بمعرّفات الأشخاص |
| `email`، `phone`، `link` | نص |
| `file`، `files` | معرّف ملف أو قائمة بمعرّفات ملفات. يجب أن يكون الملف مرفقًا بعنصر العمل نفسه. |
| `formula` | محسوب من حقول أخرى، ولا يمكن إرساله |

### الطلبات

1. يعرض `GET /portal/types` ما يمكن طلبه، وفي `GET /portal/types/{type_id}` الأسئلة.
2. ينشئ `POST /requests` مع `{"type": "...", "title": "Laptop", "answers": {"<field_id of the question>": value}}` مسودة. تُكتب الإجابات مثل قيم الحقول المخصصة.
3. يرسلها `POST /requests/{request_id}/submit`. تُرسل معه ترويسة `Idempotency-Key` فيها أي نص، كي لا يُرسل الطلب مرتين عند تكرار الاستدعاء.
4. يبيّن `GET /requests/{ref}` إلى أين وصل. `ref` هو معرّفه أو رقمه.

ما ينتظر قرار الحساب موجود في `GET /me/approvals`، ويُتخذ القرار بـ `POST /approvals/{assignment_id}/decide`.

### المستندات

ينشئ `POST /projects/{project_id}/docs` مع `{"name": "Handbook", "description_html": "<h2>Welcome</h2>"}` مستندًا. ويستبدل `PATCH /projects/{project_id}/docs/{doc_id}/content` مع `description_html` نصه كله. إذا كان المستند مفتوحًا عند شخص، فالإجابة `409` مع الرمز `doc_is_open`، كي لا يضيع ما يكتبه أحد. ويمكن تكرار المحاولة بعد بضع دقائق.

### الملفات

يذهب الملف إلى التخزين مباشرة، في ثلاث خطوات:

1. الإعلان عنه: `POST /projects/{project_id}/work-items/{work_item_id}/attachments` مع `{"name": "plan.pdf", "type": "application/pdf", "size": 48213}`. في الإجابة `upload_data` وفيها `url` و`fields`، ومعها `asset_id`.
2. إرسال نموذج (`multipart/form-data`) بطريقة `POST` إلى `url`: أولًا كل ما في `fields` كما هو، وأخيرًا الملف باسم `file`. يكون هذا الاستدعاء من دون الرمز.
3. الإبلاغ عن وصوله: `PATCH /projects/{project_id}/work-items/{work_item_id}/attachments/{asset_id}`.

ولجلبه تُتبع إعادة التوجيه من `GET /projects/{project_id}/work-items/{work_item_id}/attachments/{attachment_id}`، من دون إرسال الرمز في الاستدعاء الثاني. تعمل ملفات الطلبات بالطريقة نفسها تحت `/requests/{request_id}/files`: في الإجابة الأولى العنوان باسم `upload`، والخطوة الأخيرة `POST`.

### الوقت

يضيف `POST /work-items/{work_item_id}/time` وقتًا إلى عنصر عمل، ويقرأ `GET /time/week?start=2026-05-25` أسبوعًا.

### أنواع الطلبات

يحتوي `GET /request-types/{type_id}` على النوع كله في `draft`، فتفيد قراءة نوع موجود قبل كتابة نوع جديد. يُنشأ النوع الجديد بثلاث خطوات: `POST /departments/{department_id}/request-types` مع اسمه، ثم `PATCH /request-types/{type_id}` مع `draft`، ثم `POST /request-types/{type_id}/publish`.

```
{"draft": {
  "form": {"sections": [{"key": "s1", "title": {"en": "", "ar": "الحاسوب"}, "questions": [
    {"key": "q1", "field_id": null, "type": "text", "label": {"en": "", "ar": "الطراز"}, "help": {"en": "", "ar": ""}, "required": true, "options": []},
    {"key": "q2", "field_id": null, "type": "dropdown", "label": {"en": "", "ar": "الشاشة"}, "help": {"en": "", "ar": ""}, "required": false,
     "options": [{"key": "o1", "id": null, "label": {"en": "", "ar": "13 بوصة"}}, {"key": "o2", "id": null, "label": {"en": "", "ar": "15 بوصة"}}]}]}]},
  "chain": {"steps": [{"key": "a1", "name": {"en": "", "ar": "المدير"}, "rule": "any", "approvers": [{"kind": "role", "role": "requester_manager"}]}]}
}}
```

كل `key` من اختيار البرنامج ويبقى ثابتًا. وفي الإجابة `field_id` و`id` اللذان حصلت عليهما الأسئلة والخيارات: يلزم إرسالهما عند تعديل المسودة مرة أخرى، لأن السؤال الذي لا يحملهما سؤال جديد. أنواع الأسئلة هي أنواع الحقول المخصصة. مع `rule` بقيمة `any` تكفي موافقة واحدة، ومع `all` تلزم موافقة الجميع. يعرض `only_when` القسم أو السؤال أو الخطوة أو `chain` كلها بشرط، ويُكتب مثل عوامل التصفية مع `key` سؤال سابق: `{"q2__in": "o1"}`، أو `{"and": [{"price__gt": "1500"}, {"@department__in": "<ID>"}]}` مع قسم صاحب الطلب. ويحدد `targets` السرعة المطلوبة بدقائق العمل: `{"high": {"response": 60, "resolution": 480}}`. ومن يمكنه إرسال الطلبات تحدده الأدوار: `POST /grants` مع المكان `{"type": "<ID>"}`.

### النماذج

ينشئ `POST /forms` مسودة فارغة أو من `example` موجود في `GET /forms/examples`. ويستبدل `PATCH /forms/{form_id}` الأسئلة عند إرسال `draft` مع `revision` كما قُرئ، ويحدد مع `settings` من يجيب وحتى متى. ويفتحه `POST /forms/{form_id}/publish`. إذا نقص شيء فالإجابة `not_ready` مع `details.problems`. والرابط المخصص للأشخاص في `address`.

```
{"revision": 1, "draft": {"title": "غداء الفريق", "description": "", "language": "ar", "items": [
  {"id": "coming", "type": "yes_no", "title": "هل ستحضر الغداء؟", "required": true},
  {"id": "dish", "type": "choice", "title": "أي طبق؟", "options": [{"id": "fish", "label": "سمك"}, {"id": "rice", "label": "أرز"}],
   "show_if": {"match": "all", "conditions": [{"question": "coming", "op": "is", "value": true}]}}]}}
```

قيمة `id` للسؤال وللخيار من اختيار البرنامج: من 4 إلى 24 حرفًا لاتينيًا صغيرًا أو رقمًا، وأولها حرف. وتبقى ثابتة عند تغيير النصوص لأن الإجابات مرتبطة بها. يعرض `show_if` السؤال بشروط على أسئلة سابقة فقط، وينهي `end_if` النموذج عنده. وقيم `op` هي `answered` و`empty` و`is` و`is_not` و`contains` و`at_least` و`at_most`. يقبل كل سؤال `id` و`type` و`title` و`help` و`required` و`show_if` و`end_if`، ومعها:

| النوع | إعداداته |
|---|---|
<!-- questions -->

`low` و`high` هما الحدّان، و`right` الإجابة الصحيحة في الاختبار و`points` درجتها. و`rows` و`columns` بشكل `options`. ويبدأ `section` جزءًا جديدًا ولا يسأل شيئًا.

### لوحات المعلومات

ينشئ `POST /dashboards` لوحة، ويضيف `POST /dashboards/{dashboard_id}/cards` بطاقة لها `kind` و`spec`. وتمكن تجربة البطاقة أولًا بـ `POST /dashboards/preview` الذي لا يحفظ شيئًا ولا يلزمه `title` ولا `layout`. ويُحسب `layout` في 12 عمودًا.

```
{"kind": "bar", "title": "العمل المفتوح حسب الشخص", "layout": {"x": 0, "y": 0, "w": 6, "h": 4}, "spec": {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "assignees__id"}, "filters": {"state_group__in": "unstarted,started"}}}
```

- `number` و`progress` و`goal`: أرقام من دون `group_by`. يلزم `progress` مقياسان في `measures` أو `target`، ويلزم `goal` مقياس واحد و`target`.
- `bar` و`line` و`pie` و`table`: أرقام مع `group_by`. إذا كان `key` تاريخًا يُضاف `bucket`: ‏`day` أو `week` أو `month` أو `quarter` أو `year`.
- `task_list`: ‏`source` و`filters` و`limit` (من 5 إلى 50) و`columns` (`ref` و`name` و`place` و`status` و`assignees` و`due`) و`sort` (`due` أو `newest` أو `oldest`).
- `calendar`: ‏`source` و`filters` و`date_key`، وهو أحد تواريخ المصدر.
- `timeline`: ‏`source` بقيمة `work_items` و`show` (`projects` أو `tasks`) و`weeks` (من 4 إلى 52). و`workload`: مقياس واحد و`weeks` (من 1 إلى 12).
- `text`: ‏`text` فقط. و`group`: ‏`members`، وفيه معرّفات بطاقات أخرى.

قيم `fn` هي `count` و`sum` و`avg` و`median` و`min` و`max`، ويلزمها كلها `key` ما عدا `count`. و`filters` هي نفسها الموصوفة تحت «البحث عن عناصر العمل». ولعناصر العمل والطلبات يصلح الحقل المخصص مفتاحًا في كل موضع: `customproperty_<ID of the field>`.

| `source` | مفاتيح `group_by` | التواريخ | مفاتيح القياس |
|---|---|---|---|
<!-- sources -->

### الأتمتة

الأتمتة `graph` من خطوات (`nodes`) وخطوط بينها (`edges`). يذكر `GET /automation/catalogue` كل أنواع الخطوات مع إعداداتها (`fields`) ومخارجها (`ports`) ومثال لما تسلّمه (`sample`)، وفي `GET /automation/examples` مخططات كاملة يمكن النسخ منها.

1. ينشئ `POST /automation/flows` مسودة مع `place` و`name` و`graph`.
2. يعدّلها `PATCH /automation/flows/{flow_id}` مع `updated_at` كما قُرئ. وتذكر الإجابة في `problems` ما ينقص وفي أي خطوة.
3. يجرّبها `POST /automation/flows/{flow_id}/test`، ويشغّلها `POST /automation/flows/{flow_id}/publish`.

```
{"place": {"project": "..."}, "name": "إشعار عند الإنجاز", "graph": {
  "nodes": [{"id": "n1", "kind": "task_status_changed", "x": 0, "y": 0, "params": {"from": [], "to": ["group:completed"]}},
            {"id": "n2", "kind": "notify", "x": 260, "y": 0, "params": {"to": ["creator"], "title": "تم الإنجاز", "text": "{{ trigger.task.title }}"}}],
  "edges": [{"from": "n1", "port": "next", "to": "n2"}]}}
```

يتكون `id` من `n` ورقم. ويمكن أن تحتوي النصوص في `params` على قيم من خطوات سابقة: `{{ trigger.task.title }}` و`{{ steps.n2.count }}` و`{{ loop.item.title }}` و`{{ today }}`. والخطوة الأولى مشغّل.

إعداد الأشخاص (`"type": "people"` في `GET /automation/catalogue`) قائمة، فيها `"creator"` و`"assignees"` لمنشئ عنصر العمل أو الطلب والمسندين إليه، و`"starter"` لمن شغّل الأتمتة يدويًا، و`{"person": "<ID>"}` لشخص واحد. وحيث يوجد `"emails": true`، كما في `to` و`reply_to` لخطوة `send_email`، يمكن أيضًا وضع عنوان مثل `"client@example.com"`، ما لم تقصر الإدارة العناوين على من لهم حساب. وفي مثال `POST /automation/flows` أتمتة كاملة ترسل بريدًا إلكترونيًا.

هذه هي المشغّلات. يذكر `GET /automation/catalogue` المتاح منها في المكان وما يقبله كل إعداد:

| المشغّل | إعداداته في `params` |
|---|---|
<!-- triggers -->

أما الأتمتة القصيرة بلا مخطط، بمشغّل واحد و1 إلى 10 إجراءات متتالية، فينشئها `POST /automation/rules`:

```
{"place": {"project": "..."}, "name": "عمل عاجل", "trigger": {"kind": "created"}, "conditions": {"priority": "urgent"}, "actions": [{"kind": "notify", "to": ["assignees"], "text": "عاجل"}], "state": "on"}
```

يذكر `GET /automation/options?project=<ID>` المشغّلات والإجراءات المتاحة في المكان، ومعرّفات حالاته وأشخاصه وحقوله. وتُكتب `conditions` مثل مرشّح عناصر العمل. وما يحتاجه كل نوع إلى جانب `kind`:

| المشغّل | إعداداته |
|---|---|
| `created` | - |
| `status_changed` | `from` و`to`: قائمتان بمعرّفات الحالات، وكلتاهما اختيارية |
| `field_changed` | `key`: `priority` أو `start_date` أو `target_date` أو `assignees` أو `labels` أو `customproperty_<معرّف الحقل>` |
| `date_reached` | `key`: `start_date` أو `target_date` أو حقل مخصص نوعه `date`، و`days` من -30 (قبل) إلى 30 (بعد)، و`hour` من 0 إلى 23 |
| `request_submitted`, `request_approved`, `request_rejected`, `request_resolved`, `request_reopened`, `request_status_changed` | للأقسام فقط، مع `type` لنوع طلب واحد، ومع الأخير `to` |

| الإجراء | إعداداته |
|---|---|
| `assign` | `mode`: القيمة `add` أو `replace`، و`user_ids`، وللأقسام شخص واحد فقط |
| `follow` | `user_ids`، للمشاريع فقط |
| `set_status` | `state_id` |
| `set_field` | `key` و`value`، ويمكن أن يكون التاريخ `{"relative": "today"}` أو `{"relative": "in:7:d"}` |
| `comment` | `text` |
| `notify` | `text`، و`to`: قائمة من `assignees` و`creator` و`{"person": "<ID>"}` |
| `create_task` | `project_id` و`title` و`description` |

### القوالب

في القالب عناصر عمل أو دورة أو مشروع كامل، مع متغيرات تُملأ عند استخدامه. يعرض `GET /templates?origin=examples` الأمثلة، ويحتوي `GET /templates/{template_id}` على محتوى القالب في `payload`، وهو يوضح شكل `draft`. وينشئ `POST /templates/from` قالبًا من عمل موجود، وهذا أسهل من كتابته.

لاستخدام قالب: `GET /templates/{template_id}` لمعرفة متغيراته، ثم `POST /templates/{template_id}/preview` للمعاينة، ثم `POST /templates/{template_id}/runs` مع الترويسة `Idempotency-Key` للإنشاء. ويوضح `GET /template-runs/{run_id}` مدى التقدم.
