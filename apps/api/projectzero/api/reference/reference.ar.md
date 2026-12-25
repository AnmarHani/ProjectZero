# واجهة ProjectZero البرمجية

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
| `short_text` | `shortest`, `longest`, `pattern`, `right` |
| `long_text` | `shortest`, `longest` |
| `choice` | `options`, `other`, `right` |
| `dropdown` | `options`, `other`, `right` |
| `choices` | `options`, `other`, `low`, `high`, `right` |
| `yes_no` | `right` |
| `number` | `low`, `high`, `whole`, `right` |
| `date` | `low`, `high` |
| `time` | - |
| `scale` | `low`, `high`, `low_label`, `high_label` |
| `stars` | `high` |
| `ranking` | `options` |
| `table` | `rows`, `columns`, `several` |
| `email` | - |
| `phone` | - |
| `link` | - |
| `file` | `most`, `kinds` |
| `person` | - |
| `section` | `picture` |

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
| `work_items` | `assignees__id`, `client`, `created_by`, `cycle_id`, `issue_module__module_id`, `labels__id`, `priority`, `project_id`, `state__group`, `state_id`, `type_id` | `completed_at`, `created_at`, `start_date`, `target_date` | `age_days`, `completed_items`, `estimate_points`, `estimated_hours`, `logged_hours`, `overdue_items`, `time_entries`, `time_to_complete_hours` |
| `requests` | `approval_outcome`, `assignees__id`, `department`, `priority`, `requester`, `status`, `team`, `type` | `closed_at`, `opened_at`, `resolved_at`, `submitted_at` | `approval_hours`, `approval_wait_hours`, `approved_hours`, `step_late`, `time_to_open_hours`, `time_to_resolve_hours` |
| `approval_steps` | `approval_state`, `approval_step_name`, `approval_target_state`, `approver`, `approver_department`, `department` | `approval_decided_at`, `approval_due_at`, `waiting_since` | `approval_elapsed_hours`, `late_steps` |
| `cycle_history` | `cycle_id`, `project_id` | `snapshot_day` | `completed_days` |
| `status_history` | `project_id`, `state_id` | `entered_at` | `status_hours` |
| `time_entries` | `client`, `project_id`, `user_id` | `entry_date` | `logged_hours` |
| `meetings` | `meeting_origin` | `starts_at` | `meeting_hours` |
| `pending_approvals` | `department` | `waiting_since` | `waiting_hours` |
| `project_budgets` | `client`, `project_id` | `budget_updated_at` | `budget_amount`, `expense_amount`, `spent_amount`, `unpriced_entries` |
| `availability` | `calendar_id` | - | `booked_hours`, `free_hours`, `open_assignments` |
| `service_targets` | `department`, `target_kind`, `target_state` | `target_completed`, `target_due`, `target_start` | `hours_over_target`, `met_targets`, `target_minutes` |
| `request_ratings` | `department`, `rating` | `resolved_at` | `rated_requests`, `rating_score` |
| `form_answers` | `form` | `answered_on` | `answer_score`, `fill_minutes` |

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
| `form_answered` | `form` |
| `manual` | `inputs` |
| `request_approved` | `where`, `type` |
| `request_date` | `where`, `type`, `key`, `days`, `hour` |
| `request_field_changed` | `where`, `type`, `key` |
| `request_rejected` | `where`, `type` |
| `request_reopened` | `where`, `type` |
| `request_resolved` | `where`, `type` |
| `request_status_changed` | `where`, `type`, `to` |
| `request_submitted` | `where`, `type` |
| `schedule` | `repeat` |
| `task_commented` | `where`, `by_people_only` |
| `task_created` | `where` |
| `task_date` | `where`, `key`, `days`, `hour` |
| `task_field_changed` | `where`, `key` |
| `task_status_changed` | `where`, `from`, `to` |
| `webhook` | `answer` |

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

## مجالات الرمز

- `work` (عناصر العمل والمشاريع): المشاريع والقوائم، وعناصر العمل مع حقولها وتعليقاتها، والدورات والوحدات وطرق العرض والمخطط الزمني.
- `docs` (المستندات): المستندات في المشاريع وإصداراتها ومن يمكنه قراءتها.
- `requests` (الطلبات): أنواع الطلبات، والطلبات مع إجاباتها وتعليقاتها، وقوائم انتظار الأقسام.
- `approvals` (الموافقات): ما هو بانتظار قرارك، واتخاذ القرار فيه.
- `forms` (النماذج): نماذجك وأسئلتها والإجابات التي وصلت إليها.
- `dashboards` (اللوحات): اللوحات وأرقام بطاقاتها. لا تعرض البطاقة إلا ما يشمله أحد مجالات الرمز.
- `time` (الوقت وعبء العمل): سجلات الوقت والمؤقتات وعبء العمل والميزانيات والأسعار.
- `meetings` (الاجتماعات): الاجتماعات المحجوزة في المشاريع وملاحظاتها والمشاركون فيها.
- `templates` (القوالب): القوالب والعمل المنشأ منها والعمل المتكرر وعمليات الاستيراد.
- `automations` (الأتمتة): عمليات الأتمتة ونتائج تشغيلها. مع «قراءة وتغيير» يمكن للأتمتة أيضًا استخدام تطبيقاتك المتصلة والذكاء الاصطناعي وإرسال بريد إلى عناوين خارج مؤسستك، وتستمر بعد انتهاء الرمز.
- `clients` (العملاء): العملاء والتقارير المعدّة لهم.
- `people` (الأشخاص والأقسام): العاملون هنا، والأقسام والفرق والإجازات.
- `access` (الأدوار والصلاحيات): من لديه أي دور، ومنح الأدوار للآخرين أو سحبها. ما مُنح للآخرين يبقى بعد انتهاء الرمز.
- `personal` (الشخصي): مهامك الشخصية وملاحظاتك اللاصقة ومفضلتك وتفضيلاتك. تحتاج إشعاراتك أيضًا إلى مجالي عناصر العمل والطلبات.
- `files` (الملفات): رفع المرفقات وفتحها، مع مجال ما هي مرفقة به.
- `organization` (إعدادات المؤسسة): إعدادات المؤسسة كلها وأيام عملها وحقولها وحالاتها، والمهام التي تعمل في الخلفية.
- `audit` (سجل التدقيق): قراءة من غيّر ماذا. لا يمكن تغيير شيء في السجل.

## أشكال تشترك فيها عدة عناوين

تعني `?` بعد الاسم أن الحقل قد لا يكون موجودًا. `uuid` و`date` و`datetime` و`email` نصوص بهذا الشكل. و`any` أي شيء. وفي الإجابات `Page<X>` هي `{results: X[], next_cursor: string|null, total_count: int|null}`.

```ts
Project = {anchor: string|null, archive_in: int, archived_at: datetime|null, close_in: int, cover_image: string|null, cover_image_asset: uuid|null, cover_image_url: string|null, created_at: datetime, created_by: uuid|null, cycle_view: boolean, default_assignee: uuid|null, default_state: uuid|null, description: string, description_html: string|null, emoji: string|null, estimate: uuid|null, external_id: string|null, external_source: string|null, guest_view_all_features: boolean, id: uuid, identifier: string, inbox_view: boolean, intake_view: boolean, is_favorite: boolean, is_time_tracking_enabled: boolean, issue_views_view: boolean, logo_props: object, member_role: int, members: uuid[], module_view: boolean, name: string, network: int, next_work_item_sequence: int, page_view: boolean, project_lead: uuid|null, sort_order: number, timezone: string, updated_at: datetime, updated_by: uuid|null}
IssueAttachment = {asset: string, asset_url: string, attributes: object, created_by: uuid|null, id: uuid, updated_at: datetime, updated_by: uuid|null}
IssueLink = {created_at: datetime, created_by_id: uuid, id: uuid, issue_id: uuid, metadata: object, title: string, url: string}
RelatedWorkItem = {created_at: datetime, created_by: uuid|null, id: uuid, name: string, priority: string, project_id: uuid, relation_type: string, sequence_id: int, state_id: uuid, updated_at: datetime, updated_by: uuid|null}
Label = {color: string, id: uuid, name: string, name_ar: string, parent: uuid|null, project_id: uuid, sort_order: number}
WorkItemRow = {archived_at: date|null, assignee_ids: uuid[], attachment_count: int|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], link_count: int|null, module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state__group: string, state_id: uuid, sub_issues_count: int|null, target_date: date|null, updated_at: datetime, updated_by: uuid|null}
Right = {audience: {id: uuid, kind: string, label: string}[], can_change: boolean, can_delete: boolean, can_publish: boolean, is_mine: boolean, owner_gone: boolean, sharing: string}
OrganizationView = {access: int, archived_at: datetime|null, created_at: datetime, created_by: uuid|null, description: string, display_filters: object, display_properties: object, filters: object, id: uuid, is_locked: boolean, logo_props: object, name: string, name_ar: string, owned_by: uuid, project: uuid|null, pz: Right, query: {}, rich_filters: object, sort_order: number, updated_at: datetime, updated_by: uuid|null}
OrganizationViewBody = {name: string, description?: string, display_filters?: object, display_properties?: object, rich_filters?: object, sort_order?: number, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, name_ar?: string, pz?: {sharing: "private"|"everyone"|"audience", audience?: {kind: "person"|"team"|"department", id?: uuid}[]}}
OrganizationViewBody2 = {name?: string, description?: string, display_filters?: object, display_properties?: object, rich_filters?: object, sort_order?: number, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, name_ar?: string, pz?: {sharing: "private"|"everyone"|"audience", audience?: {kind: "person"|"team"|"department", id?: uuid}[]}}
State = {color: string, default: boolean, description: string, group: string, id: uuid, name: string, name_ar: string, order: number, project_id: uuid, sequence: number}
Point = {created_at: datetime, created_by: uuid|null, description: string, estimate: uuid, id: uuid, key: int, project: uuid, updated_at: datetime, updated_by: uuid|null, value: string}
Estimate = {created_at: datetime, created_by: uuid|null, description: string, id: uuid, last_used: boolean, name: string, points: Point[], project: uuid, type: string, updated_at: datetime, updated_by: uuid|null}
Draft = {assignee_ids: uuid[], completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid|null, sort_order: number, start_date: date|null, state_id: uuid|null, target_date: date|null, type_id: uuid|null, updated_at: datetime, updated_by: uuid|null}
DraftBody = {state_id?: uuid|null, parent_id?: uuid|null, label_ids?: uuid[], assignee_ids?: uuid[], name?: string|null, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none", start_date?: date|null, target_date?: date|null, sort_order?: number, external_source?: string|null, external_id?: string|null, estimate_point?: uuid|null, project_id?: uuid, cycle_id?: uuid, module_ids?: uuid[]}
Data = {completed_issues?: int, count: int, created_issues?: int, high?: int, key: string, name: string, none?: int}
ActorDetail = {avatar: string, avatar_url: string|null, display_name: string, first_name: string, id: uuid, is_bot: boolean, last_name: string}
WorkItemDetail = {description_html: string|null, id: uuid, name: string, priority: string, sequence_id: int, sort_order: number, start_date: date|null, target_date: date|null}
ProjectDetail = {cover_image: string|null, cover_image_url: string|null, description: string, id: uuid, identifier: string, logo_props: object, name: string}
Member = {avatar: string, avatar_url: string|null, display_name: string, email: string, first_name: string, id: uuid, is_bot: boolean, last_login_medium: string, last_name: string}
DescriptionVersion = {created_at: datetime, created_by: uuid|null, id: uuid, issue: uuid, last_saved_at: datetime, owned_by: uuid, project: uuid, updated_at: datetime, updated_by: uuid|null}
ProjectDescriptionVersion = {created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, issue: uuid, last_saved_at: datetime, owned_by: uuid, project: uuid, updated_at: datetime, updated_by: uuid|null}
Reaction = {actor: uuid, comment: uuid|null, created_at: datetime, created_by: uuid|null, display_name: string, id: uuid, project: uuid, reaction: string, updated_at: datetime, updated_by: uuid|null}
ProjectState = {color: string, default: boolean, description: string, group: string, id: uuid, name: string, name_ar: string, project_id: uuid, sequence: number}
ProjectLabel = {color: string, from: {id: uuid, kind: string, label: string}|null, id: uuid, name: string, name_ar: string, parent: uuid|null, project_id: uuid, sort_order: number}
View = {access: int, archived_at: datetime|null, created_at: datetime, created_by: uuid|null, description: string, display_filters: object, display_properties: object, filters: object, id: uuid, is_favorite: boolean, is_locked: boolean, logo_props: object, name: string, name_ar: string, owned_by: uuid, project: uuid, pz: Right, query: {}, rich_filters: object, sort_order: number, updated_at: datetime, updated_by: uuid|null}
Cycle = {assignee_ids: uuid[], completed_issues: int, created_by: uuid|null, description: string, end_date: datetime|null, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, status: string, total_issues: int, version: int}
ProjectLabel2 = {color: string|null, completed_issues: int, label_id: uuid|null, label_name: string|null, pending_issues: int, total_issues: int}
Assignee = {assignee_id: uuid|null, avatar_url: string|null, completed_issues: int, display_name: string|null, first_name: string|null, last_name: string|null, pending_issues: int, total_issues: int}
Module = {backlog_issues: int, cancelled_issues: int, completed_estimate_points: number, completed_issues: int, created_at: datetime, description: string, description_html: string|null, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, lead_id: uuid|null, logo_props: object, member_ids: uuid[], name: string, project_id: uuid, sort_order: number, start_date: date|null, started_issues: int, status: string, target_date: date|null, total_estimate_points: number, total_issues: int, unstarted_issues: int, updated_at: datetime}
LinkModule = {created_at: datetime, created_by: uuid|null, id: uuid, metadata: object, module: uuid, project: uuid, title: string, updated_at: datetime, updated_by: uuid|null, url: string}
ProjectModule = {archived_at?: datetime|null, backlog_estimate_points?: number, backlog_issues?: int, cancelled_estimate_points?: number, cancelled_issues?: int, completed_estimate_points?: number, completed_issues?: int, created_at?: datetime, description?: string, description_html?: string|null, distribution: {assignees: Assignee[], completion_chart: {}, labels: ProjectLabel2[]}, estimate_distribution: {}, external_id?: string|null, external_source?: string|null, id?: uuid, is_favorite?: boolean, lead_id?: uuid|null, link_module?: LinkModule[], logo_props?: object, member_ids: uuid[], name?: string, project_id?: uuid, sort_order?: number, start_date?: date|null, started_estimate_points?: number, started_issues?: int, status?: string, sub_issues?: int, target_date?: date|null, total_estimate_points?: number, total_issues?: int, unstarted_estimate_points?: number, unstarted_issues?: int, updated_at?: datetime}
DuplicateIssueDetail = {created_at: datetime, created_by: uuid|null, id: uuid, name: string, priority: string, project_id: uuid, sequence_id: int}
WorkItem = {archived_at: date|null, assignee_ids: uuid[], completed_at: datetime|null, created_at: datetime, created_by: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, target_date: date|null, updated_at: datetime, updated_by: uuid|null}
Intake = {duplicate_issue_detail: DuplicateIssueDetail|null, duplicate_to: uuid|null, id: uuid, issue: WorkItem, snoozed_till: datetime|null, source: string, status: int}
Comment = {access: string, actor: uuid, actor_detail: ActorDetail, attachments: any[], comment_html: string, comment_reactions: Reaction[], created_at: datetime, created_by: uuid|null, description: uuid, edited_at: datetime|null, external_id: string|null, external_source: string|null, id: uuid, issue: uuid, issue_detail: WorkItemDetail, parent: uuid|null, project: uuid, project_detail: ProjectDetail, updated_at: datetime, updated_by: uuid|null}
Link = {created_at: datetime, created_by: uuid|null, created_by_detail: ActorDetail, id: uuid, issue: uuid, metadata: object, project: uuid, title: string, updated_at: datetime, updated_by: uuid|null, url: string}
ProjectRelatedWorkItem = {assignee_ids: uuid[], created_at: datetime, created_by: uuid|null, id: uuid, label_ids: uuid[], name: string, priority: string, project_id: uuid, relation_type: string, sequence_id: int, sort_order: number, state_id: uuid, updated_at: datetime, updated_by: uuid|null}
ProjectReaction = {actor: uuid, actor_detail: ActorDetail, created_at: datetime, created_by: uuid|null, id: uuid, issue: uuid, project: uuid, reaction: string, updated_at: datetime, updated_by: uuid|null}
ProjectRow = {can: string[], clients: {id: uuid, name: string}[], done: int, ends: date, health: {chosen: {at: datetime, by: string|null, reason: string}|null, reasons: {code: string, count: int}[], status: string, suggested: string}, id: uuid, identifier: string, late: int, logo_props: object, manager: {display_name: string, id: uuid}|null, money: {amount: string, currency: string, share: number, spent: string}|null, name: string, starts: date, total: int}
Status = {color: string, default: boolean, group: string, id: uuid, items: int, label: string, name: {ar: string, en: string}}
StatusSet = {can: string[], id: uuid, is_standard: boolean, label: string, name: {ar: string, en: string}, scope: {id: uuid|null, kind: string, label: string}, statuses: Status[], used_by: int}
TaskType = {color: string, id: uuid, is_active: boolean, is_milestone: boolean, name_ar: string, name_en: string}
Field = {can_edit: boolean, config: object, default: any, edit_roles: uuid[], help: {ar: string, en: string, label: string}, hidden_at: datetime|null, id: uuid, key: string, name: {ar: string, en: string, label: string}, options: {archived: boolean, color: string, id: uuid, label: {ar: string, en: string, label: string}}[], purge_at: datetime|null, required: boolean, scope: {id: uuid, kind: string}, type: string, view_roles: uuid[]}
Label2 = {can: string[], color: string, id: uuid, label: string, name: {ar: string, en: string}, scope: {id: uuid|null, kind: string, label: string}, used: int}
Item = {config: object, display: string|null, field_id: uuid, files: {id: uuid, name: string, size: int}[], key: string, label: string, type: string, value: boolean|string|null}
Question = {config: object, field_id: uuid, help: {ar: string, en: string, label: string}, key: string, label: {ar: string, en: string, label: string}, options: {id: uuid, key: string, label: {ar: string, en: string, label: string}}[], required: boolean, type: string}
RequestItem = {as?: string|null, begun?: boolean, count: int|null, id?: uuid, label: string, steps?: int[], until?: datetime|null}
Route = {alternative?: any[], approvers?: {as: string, display_name: string, id: uuid, stand_in: {display_name: string, id: uuid}|null, state: string}[], at?: datetime, by?: {display_name: string, id: uuid}, decisions?: {at: datetime, by: {display_name: string, id: uuid}, comment: string|null, decision: string, for: {display_name: string, id: uuid}|null}[], flagged?: boolean, handed_over_at?: datetime|null, kind: string, late_minutes?: int|null, name?: {ar: string, en: string, label: string}, number?: int, progress?: {approved: int, of: int}, rule?: string, since?: datetime|null, skip_reason?: {only_when: object, operands: {config: object, key: string, label: string, options: {id: uuid, label: string}[], type: string}[]}|null, state: string, target?: {due_at: datetime|null, minutes: int|null, state: string}}
Step = {alternative: any[], handed_over_at: datetime|null, late_minutes: int|null, name: string, number: int, of: int, target: {due_at: datetime|null, minutes: int|null, state: string}}
Task = {assignees: {display_name: string, id: uuid}[], id: uuid, name: string, number: string, project_id: uuid, state: {color: string, group: string, name: string, name_ar: string}}
RequestRight = {actions: string[], answers: {items: Item[], section: string}[], asked_again: any[], asked_before: string|null, assignable: {display_name: string, id: uuid}[], assignee: {display_name: string, id: uuid}|null, assignees: {display_name: string, id: uuid}[], closed_at: datetime|null, comment_count: int, cycle: int, deletion: {at: datetime, by: {display_name: string, id: uuid}, reason: string}|null, department: {code: string, id: uuid, label: string}, emergency?: {expires_at: datetime|null, reason: string}|null, file_limits: {bytes: int, most: int|null, refused: string[]}, files: any[], form: {calendar: {timezone: string, today: date, week_starts: int}, sections: {key: string, questions: Question[], title: {ar: string, en: string, label: string}}[]}|null, group: string, looked_after_by: {display_name: string, id: uuid}|null, my_assignment: {as: string, for: {display_name: string, id: uuid}|null, id: uuid, step_name: string, step_number: int}|null, number: string, opened_at: datetime|null, rating: {comment: string|null, editable_until: datetime, rated_at: datetime, score: int|null}|null, readers: {admins_can_read: boolean, groups: {items: RequestItem[], kind: string}[]}, requester: {display_name: string, id: uuid}, resolved_at: datetime|null, route: Route[], status: {label: string, phrase: string, standard: string}, statuses: {id: uuid, label: string, standard: string, state_id: uuid}[], step: Step|null, steps?: {approvers: {count: int|null, id?: uuid, label: string}[], name: {ar: string, en: string, label: string}, number: int, rule: string}[], submitted_at: datetime|null, submitted_by: {display_name: string, id: uuid}|null, target: {due_at: null, minutes: null, state: string}|null, tasks?: {id: uuid, task: Task|null}[], team: {id: uuid, label: string}|null, type: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, label: string}, type_version: int, waiting_for: {display_name: string, id: uuid}[]}
Request = {assignee_ids: uuid[], attachment_count: int, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, label_ids: uuid[], link_count: int, name: string, priority: string, project_id: uuid, pz: RequestRight, sequence_id: int, start_date: date|null, state_id: uuid, sub_issues_count: int, target_date: date|null, type_id: uuid, updated_at: datetime}
Assignment = {as: string, decision?: {at: datetime, comment: string|null, decision: string}, for: {display_name: string, id: uuid}|null, id: uuid, step: Step, waiting_since: datetime|null}
RequestRight2 = {assignee: {display_name: string, id: uuid}|null, assignees: {display_name: string, id: uuid}[], cycle: int, department: {code: string, id: uuid, label: string}, group: string, number: string, requester: {display_name: string, id: uuid}, status: {label: string, phrase: string, standard: string}, step: Step|null, target: {due_at: null, minutes: null, state: string}|null, team: {id: uuid, label: string}|null, type: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, label: string}, waiting_for: {display_name: string, id: uuid}[], assignment?: Assignment}
RequestRow = {assignee_ids: uuid[], attachment_count: int, created_at: datetime, created_by: uuid|null, id: uuid, label_ids: uuid[], link_count: int, name: string, priority: string, project_id: uuid, pz: RequestRight2, sequence_id: int, start_date: date|null, state_id: uuid, sub_issues_count: int, target_date: date|null, type_id: uuid, updated_at: datetime}
RequestComment = {access: string, actor: uuid, actor_detail: {avatar_url: string|null, display_name: string, id: uuid}, comment_html: string, created_at: datetime, edited_at: datetime|null, id: uuid, issue: uuid, project: uuid, pz: {changeable_until: datetime|null, files: {id: uuid, name: string, size: int}[], private: boolean}, updated_at: datetime}
RequestStep = {alternative: any[], approvers: {as: string, display_name: string, id: uuid, stand_in: {display_name: string, id: uuid}|null, state: string}[], decisions: {at: datetime, by: {display_name: string, id: uuid}, comment: string, decision: string, for: null}[], flagged: boolean, handed_over_at: datetime|null, late_minutes: int|null, name: {ar: string, en: string, label: string}, number: int, progress: {approved: int, of: int}, rule: string, since: datetime|null, skip_reason: {only_when: object, operands: {config: object, key: string, label: string, options: any[], type: string}[]}|null, state: string, target: {due_at: datetime|null, minutes: int|null, state: string}}
RequestType = {admins_can_read: boolean, calendar: {timezone: string, today: date, week_starts: int}, department_id: uuid, draft: object, help_links: {title_ar: string, title_en: string, url: string}[], icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, my_departments: uuid[], name: {ar: string, en: string, label: string}, state: string, unpublished_changes: boolean, updated_at: datetime, version: int|null}
Approval = {answer: {approve: boolean, at: datetime, note: string}|null, asked: int, asked_at: datetime, by: {display_name: string, id: uuid}, closed: boolean, due_at: datetime|null, id: uuid, need: string, text: string, title: string}
Setting = {anonymous: boolean, change: boolean, closed_text: string, closes_at: datetime|null, copy: boolean, most: int|null, notify: string, once: boolean, opens_at: datetime|null, who: string}
Form = {address?: string, anonymous?: boolean, answers?: int, can_edit?: boolean, color?: string|null, draft?: object, drawing?: {options: int, title: string, type: string}[], google?: {checked_at: datetime, is_changed_here: boolean, keeps_on: boolean, problem: {code: string, message: string|null}|null}|null, id?: uuid, is_changed: boolean, is_mine?: boolean, is_shared?: boolean, language?: string, lists?: {answer: {id: uuid, kind: string, label: string}[], edit: {id: uuid, kind: string, label: string}[], read: {id?: uuid, kind: string, label: string}[]}, look: object, most_bytes?: int, name?: string, owner?: {display_name: string, id: uuid}, owner_gone?: boolean, public_forms?: boolean, reminded_at?: datetime|null, results_shown?: boolean, revision: int, settings?: Setting, state?: string, updated_at: datetime, version?: int|null, waiting?: int, who?: string}
Card = {id: uuid, kind: string, layout: {h: int, w: int, x: int, y: int}, spec: object, title: string, version: int}
Dashboard = {can_edit: boolean, can_publish: boolean, cards: Card[], description: string, filters: object, id: uuid, is_mine: boolean, is_pinned: boolean, is_shared: boolean, name: {ar: string, en: string, label: string}, owner: {display_name: string, id: uuid}, owner_gone: boolean, project: {id: uuid, label: string}|null, ready_made: string|null, sharing: {edit: {id: uuid, kind: string, label: string}[], view: {id: uuid, kind: string, label: string}[]}, source_projects: {id: uuid, label: string}[], updated_at: datetime, version: int}
Group = {color: string|null, combined: string|null, empty_count: int, key: string|null, label: string, values: (int|string|null)[]}
Entry = {asks_time: boolean, can_change: boolean, ended_at: datetime|null, entry_date: date, id: uuid, item_id: uuid, minutes: int, note: string, paused_at: datetime|null, paused_seconds: number, running: boolean, started_at: datetime|null, user_id: uuid}
Timer = {asks_time: boolean, can_change: boolean, can_stop: boolean, ended_at: datetime|null, entry_date: date, id: uuid, item: {id: uuid, name: string|null, project_id: uuid, project_identifier: string|null, sequence_id: int|null}, item_id: uuid, minutes: int, note: string, paused_at: datetime|null, paused_seconds: number, running: boolean, started_at: datetime, user_id: uuid}
Budget = {amount: string|null, can_manage: boolean, currency: string, expense_total: string, expenses: {amount: string, id: uuid, note: string, spent_on: date}[], labor_total: string, people: {display_name: string, id: uuid}[], rates: {amount: string, display_name: string, id: uuid, starts_on: date, user_id: uuid}[], remaining: string|null, spent: string, today: date, unpriced_entries: int}
WorkloadWorkItemRow = {assignees: uuid[], can_change: boolean, estimate: int|null, id: uuid, logged: int, name: string, project_id: uuid, project_identifier: string, sequence_id: int, start_date: date|null, target_date: date|null}
Note = {actions: {converted: boolean, id: uuid, task: {id: uuid, ref: string}|null, text: string}[], agenda: string, can_edit: boolean, description: string, destinations: {id: uuid, name: string}[], meeting_id: uuid, outcomes: string, revision: int}
Calendar = {attendees: {id: uuid|null, name: string}[], attending: boolean, can_edit: boolean, cancelled: boolean, ends_at: datetime, host: {id: uuid, name: string}, hosting: boolean, id: uuid, item_key: string|null, join_url: string, place: string, shared_by: uuid[], source: string, starts_at: datetime, title: string}
Meeting = {can_edit: boolean, cancelled: {at: datetime, by: string, reason: string}|null, emptied: string, ends_at: datetime, hosts: {name: string, user_id: uuid|null}[], item_id: uuid, join_state: string, join_url: string, more_people: int, moved: int|null, people: {answers?: {answer: string, question: string}[], email: string, kind: string, name: string, user_id: uuid|null}[], place: string, place_kind: string, set_in_calendly: boolean, source: string, starts_at: datetime}
EventType = {active: boolean|null, gone: boolean, kind: string, name: string, owner: string, project: {archived: boolean, id: uuid, label: string}|null, uri: string}
Template = {can: {change: boolean, delete: boolean, hide: boolean, share: boolean, use: boolean}, counts: {cycles?: int, items?: int, links?: int, modules?: int, variables?: int}, created_at: datetime, description: {ar: string, en: string, label: string}, draft?: object|null, draft_rev?: int, example: boolean, has_draft: boolean, hidden: boolean, id: uuid, kind: string, last_used_at: datetime|null, logo_props: object, mine: boolean, name: {ar: string, en: string, label: string}, named_people?: {id: uuid, display_name: string}[], owner: {display_name: string, id: uuid}, payload: object|null, schedules: int, sharing: {audience: {id: uuid, kind: string, label: string}[], places: {id: uuid, kind: string, label: string}[], reach: {everyone: boolean, people: int, places: int}|null, state: string}, source_project?: {id: uuid, name: string}|null, uses: int, version: {number: int, published_at: datetime}|null}
TemplateProject = {name?: string, identifier?: string, lead?: uuid|null, description?: string, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color: string}, emoji?: {value: string}}, cover_image?: string, cover_image_asset?: uuid|null}
TemplateItem = {assignees: {display_name: string, id: uuid}[], cycle: any, description_html: string|null, due: date|null, effort: int|null, estimate: {id: uuid, value: string}|null, fields: object, labels: {create: boolean, id: uuid, name: string}[], modules: any[], n: int, parent: int|null, priority: string, start: date|null, state: {group: string, id: uuid, name: string}|null, title: string, type: {id: uuid, name: string}|null}
Plan = {adds_members: any[], counts: {cycles: int, items: int, links: int, modules: int}, cycles: any[], items: TemplateItem[], left_out: any[], links: {from: int, lag_days: int, to: int, type: string}[], modules: any[], ok: boolean, problems: any[], project: uuid|null, top: {due: date|null, kind: string, start: date|null, title: string}}
Instance = {error: {at: string, code: string, message: string|null}|null, kept: {by: any, ref: string}|null, label: string, position: int, project: {identifier?: string}, root: {id: uuid, kind: string, name: string, project_id: uuid, ref: string}|null, start: date|null, state: string, values: object}
Run = {can_undo: boolean, created_at: datetime, done: int, failed: int, finished_at: datetime|null, id: uuid, instances: Instance[], item_count: int, kind: string, project: {id: uuid, name: string}|null, state: string, template: {id: uuid, label: string}, total: int, undo_until: datetime|null, version: int}
Can = {change: boolean, delete: boolean, pause: boolean, resume: boolean, resume_as_me: boolean, run_now: boolean}
TemplateSchedule = {after_done_days: int|null, ahead_days: int, can: Can, created_at: datetime, ends_on: date|null, failures: int, id: uuid, last_root_id: uuid|null, last_run: {at: datetime, id: uuid, state: string}|null, last_start_on: date|null, mine: boolean, next_run_at: datetime|null, next_start_on: date, owner: {display_name: string, id: uuid}, pause_message: string|null, pause_reason: string|null, project: {id: uuid, name: string}, repeat: {days?: int[], every: int, unit: string, day?: int}|null, state: string, template: {id: uuid|null, kind: string|null, label: string|null}, values: object, work_item: uuid|null}
TemplateScheduleBody = {template?: uuid, work_item?: uuid|null, project: uuid, repeat?: {unit: "day"|"week"|"month"|"year", every?: int, days?: int[]}|null, after_done_days?: int|null, ahead_days?: int, values?: {[key]: object}, start_on?: date|null, ends_on?: date|null, state?: "on"|"paused", resume_as_me?: boolean}
Count = {done: int, failed: int, left_out: int, total: int, kept?: int, undone?: int}
Import = {counts: Count, created_at: datetime, file_name: string, finished_at: datetime|null, id: uuid, kept: {id: uuid, name: string, ref: string}[], problem_count: int, problems: {column: string, is_warning: boolean, message: string|null, row: int, value: string}[], state: string, undo_until: datetime|null}
Column = {asks_order: boolean, date_order: any, field: string|null, index: int, name: string, samples: string[]}
Unknown = {can_make: boolean, column: int, field: string|null, group: any, rows: int, value: string}
ProjectImport = {choices: {assignee?: {id: uuid, label: string}[]}, columns: Column[], counts: {}, created_at: datetime, fields: {is_custom: boolean, key: string, label: string}[], file_name: string, finished_at: datetime|null, has_title: boolean, id: uuid, kept: {id: uuid, name: string, ref: string}[], preview: {columns: int[], rows: {cells: string[], row: int, wrong: boolean, wrong_columns: int[]}[]}, problem_count: int, problems: {column: string, is_warning: boolean, message: string|null, row: int, value: string}[], row_counts: {all: int, ready: int}, sheet: {encoding: string|null, kind: string, separator: string|null, sheet: string|null, sheets: string[]}, state: string, undo_until: datetime|null, unknown: Unknown[]}
Node = {id: string, kind: string, name: string, note: string, off: boolean, on_error: string, params: object, retry: {seconds: int|null, times: int}, x: int, y: int}
Rule = {actions: {kind: string, text: string}[], author: {display_name: string, id: uuid}, can_edit: boolean, conditions: object, consecutive_failures: int, description: string, flow: boolean, id: uuid, last_run: {at: datetime, outcome: string}|null, name: string, place: {department?: uuid, project?: uuid}, problems: int, state: string, steps: string[], stopped_because: string|null, trigger: {kind?: string}, updated_at: datetime}
Flow = {author: {display_name: string, id: uuid}, can_edit: boolean, changed: boolean, classic: boolean, description: string, graph: {edges: {from: string, port: string, to: string}[], nodes: Node[]}, hooks: {[key]: string}, id: uuid, name: string, place: {project?: uuid, organization?: boolean}, problems: {code: string, field: string|null, message: string|null, node: string|null}[], published: {at: datetime, by: {display_name: string, id: uuid}, number: int}|null, state: string, stopped_because: string|null, updated_at: datetime}
AutomationRun = {author: {display_name: string, id: uuid}, depth: int, due_at: datetime|null, error: {code: string, message: string}|null, finished_at: datetime|null, flow: uuid, id: uuid, item: {id: uuid, ref: string}|null, preview: boolean, source: string, started_at: datetime, status: string, until: string|null, version: int|null}
AutomationStep = {attempt: int, due_at: datetime|null, error: {code: string, message: string}|null, finished_at: datetime|null, input: object|null, node: string|null, output: object, path: string, port: string, started_at: datetime, status: string}
AutomationRun2 = {author: {display_name: string, id: uuid}, depth: int, due_at: datetime|null, error: {code: string, message: string}|null, finished_at: datetime|null, flow: uuid, graph: {edges: {from: string, port: string, to: string}[], nodes: Node[]}, id: uuid, item: {id: uuid, ref: string}|null, preview: boolean, private: boolean, source: string, started_at: datetime, status: string, steps: AutomationStep[], until: string|null, version: int}
AutomationNode = {id: string, kind: string, name?: string, x?: number, y?: number, params?: object, on_error?: "stop"|"continue"|"path", retry?: {times?: int, seconds?: int}, off?: boolean, note?: string}
ClientProject = {archived: boolean, id: uuid, identifier: string, logo_props: object, name: string, progress: {done: int, total: int}}
Report = {can: string[], client: {id: uuid, name: string}|null, file_url: string|null, id: uuid, kind: string, locale: string, made_at: datetime, made_by: string, project_id: uuid, state: string, title: string}
Client = {archived_at: datetime|null, can: string[], contacts: {email: string, name: string, note: string, phone: string, role: string}[], has_projects: boolean, id: uuid, logo_url: string|null, name: string, notes: string, projects: ClientProject[], reports: Report[]}
ProjectPlan = {cards: uuid[], client: {id: uuid, name: string}|null, columns: string[], estimates: boolean, from: any, group: string, kind: string, locale: string, money: boolean, orientation: string, people: boolean, risks_text: string, sections: string[], size: string, status_text: string, title: string, to: any}
ReportBody = {kind: "plan"|"progress", title: string, locale: "en"|"ar", size?: "A4"|"LETTER", orientation?: "landscape"|"portrait", to?: date|null, client?: uuid|null, sections: string[], columns?: string[], group?: "module"|"cycle"|"status"|"none", cards?: uuid[], status_text?: string, risks_text?: string, people?: boolean, money?: boolean, estimates?: boolean, from?: date|null}
MemberRight = {deactivated_at?: datetime|null, departments?: {code: string, id: uuid, label: string}[], is_owner?: boolean, last_seen?: datetime|null, manager: {display_name: string, id: uuid}|null, roles?: {label: string, place_kind: string, place_label: string|null}[], teams?: any[]}
Member2 = {created_at: datetime, id: uuid, is_active: boolean, member: Member, pz: MemberRight, role: int}
People = {departments?: {code: string, id: uuid, name: {ar: string, en: string, label: string}}[], display_name: string, email: string, id: uuid, locale: string, manager: {display_name: string, id: uuid}|null, teams?: {id: uuid, name: {ar: string, en: string, label: string}}[]}
Team = {can_ask: boolean, department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}|null, id: uuid, member_count: int, name: {ar: string, en: string, label: string}, waiting?: int}
JoinRequest = {asked_at: datetime, display_name: string, email: string, has_account: boolean, id: uuid, person: {display_name: string, email: string, id: uuid|null}, since: datetime, state: string, via: string}
Role = {id: uuid, is_builtin: boolean, key: string|null, name: {ar: string, en: string, label: string}, permissions: string[], tier: int|null}
Grant = {audience: {detail: int|null, id: uuid|null, kind: string, label: string, service_account?: boolean}[], by: {display_name: string, id: uuid}|null, can_change: boolean, id: uuid, opens_requests: boolean, role: {id: uuid, key: string|null, name: {ar: string, en: string, label: string}}, since: datetime, source: {kind: string, place: {id: any, kind: string, label: string}|null, step: any}}
Children = {can: string[], code: string, id: uuid, kind: string, label: string, logo_props: object}
Place = {can: string[], category?: string, children?: Children[], id: uuid, kind: string, label: string, logo_props?: object}
Home = {about: {ar: string, en: string, label: string}, ask: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, name: {ar: string, en: string, label: string}}[], can: string[], department: {code: string, id: uuid, label: string}, links: {id: uuid, title: {ar: string, en: string, label: string}, url: string}[], pins: {id: uuid, page: {id: uuid, is_private: boolean, name: string, project: {id: uuid, identifier: string, label: string}, updated_at: datetime}}[], places: Place[]}
PersonalTask = {checklist: {done: boolean, text: string}[], created_at: datetime, done_at: datetime|null, due_on: date|null, id: uuid, notes: string, priority: string, remind_at: datetime|null, repeat: {days: int[], every: int, unit: string}|null, title: string}
NotificationPreference = {email: boolean, email_state: string, group: {key: string, label: string}, in_app: boolean|null, kind: string, label: string, needs_action: boolean}
Pin = {folded: boolean, height: int, order: int, width: int, x: number, y: number}
Sticky = {background_color: string|null, color: string|null, created_at: datetime, created_by: uuid|null, description: {}, description_html: string|null, id: uuid, logo_props: object, name: string|null, owner: uuid, pin: Pin|null, sort_order: number, updated_at: datetime, updated_by: uuid|null}
MePin = {x?: number, y?: number, width?: int, height?: int, order?: int, folded?: boolean}
StickyBody = {name?: string|null, description_html?: string, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, color?: string|null, background_color?: string|null, sort_order?: number, pin?: MePin|null}
QuickLink = {created_at: datetime, created_by: uuid|null, id: uuid, metadata: object, owner: uuid, project: uuid|null, title: string, updated_at: datetime, updated_by: uuid|null, url: string}
Notification = {archived_at: datetime|null, created_at: datetime, created_by: uuid|null, data: {issue?: {id: uuid, identifier: string, name: string, sequence_id: int}, issue_activity?: {field: string|null, id: uuid, new_value: string|null, verb: string}, pz?: {kind: string, open: any, text: string, title: string}}, entity_identifier: uuid|null, entity_name: string, id: uuid, message: string|null, message_html: string, message_stripped: string|null, project: uuid|null, read_at: datetime|null, receiver: uuid, sender: string, snoozed_till: datetime|null, title: string, triggered_by: uuid|null, triggered_by_details: ActorDetail|null, updated_at: datetime, updated_by: uuid|null}
Favorite = {entity_data: {id: uuid, logo_props: object, name: string, project_id?: uuid}|null, entity_identifier: uuid|null, entity_type: string, id: uuid, is_folder: boolean, name: string|null, parent: uuid|null, project_id: uuid|null, sequence: number}
Profile = {background_color: string|null, company_name: string, created_at: datetime, id: uuid, is_app_rail_docked: boolean, is_smooth_cursor_enabled: boolean, language: string, mobile_timezone_auto_set: boolean, notification_view_mode: string, role: string|null, start_of_the_week: int, theme: object, updated_at: datetime, user: uuid|null}
Attachment = {asset: string, asset_url: string, attributes: object, comment: uuid|null, created_at: datetime, created_by: uuid|null, entity_identifier: uuid|null, entity_type: string, external_id: string|null, external_source: string|null, id: uuid, is_archived: boolean, is_uploaded: boolean, issue: uuid, page: any, project: uuid, size: number, updated_at: datetime, updated_by: uuid|null, user: uuid|null}
Organization = {background_color: string|null, created_at: datetime, created_by: uuid|null, id: uuid, logo: string|null, logo_asset: uuid|null, logo_url: string|null, name: string, organization_size: string|null, owner: uuid, slug: string, timezone: string, total_members: int, updated_at: datetime, updated_by: uuid|null}
SettingOrganization = {automation_email_outside: boolean, automation_scripts: boolean, automation_web: boolean, currency: string, default_locale: string, source_url: string, timezone: string}
Dark = {--bg-accent-primary: string, --bg-accent-primary-active: string, --bg-accent-primary-hover: string, --bg-accent-subtle: string, --bg-accent-subtle-hover: string, --border-accent-strong: string, --border-accent-subtle: string, --brand-200: string, --brand-300: string, --brand-default: string, --txt-accent-primary: string, --txt-accent-secondary: string, --txt-icon-accent-primary: string, --txt-link-primary: string}
```

## كل العناوين

يأتي كل مسار بعد `/api/v1`. تذكر «يلزم» المجالات التي يجب أن يشملها الرمز. وما بين القوسين في المسار معرّف أو اسم يأتي من عنوان آخر.

### لكل الرموز

`GET /me` صاحب الرمز، ومجالاته وأماكنه، وبيانات المؤسسة.
- يلزم: -; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{display_name: string, email: string, id: uuid, locale: string, organization: {name: string, slug: string, timezone: string}, token: {areas: {[key]: "read"|"write"}, id: uuid, name: string, places: {department?: uuid, project?: uuid}[]|null}}`

`GET /timezones` قائمة المناطق الزمنية المتاحة للأشخاص والمشاريع.
- يلزم: -; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{timezones: {gmt_offset: string, label: string, utc_offset: string, value: string}[]}`

`GET /api-reference` هذا المرجع، بصيغة OpenAPI للأدوات أو كنص لوكلاء الذكاء الاصطناعي.
- يلزم: -; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `as?: "openapi"|"text", download?: boolean, lang?: "en"|"ar"`
  - `as`: ملف للأدوات أو نص لوكلاء الذكاء الاصطناعي.
  - `download`: مع `true` يحفظه المتصفح.
  - `lang`: لغة النص. عند تركها تكون لغة الحساب.
- الإجابة: 200 application/vnd.oai.openapi+json / 200 text/markdown

### عناصر العمل والمشاريع

`GET /projects` قائمة المشاريع والقوائم المتاحة لك، بأسمائها ومعرّفاتها.
- يلزم: work:read
- المشاريع المؤرشفة موجودة في القائمة أيضًا، وفيها `archived_at`. ومعنى `member_role`: ‏20 مدير، و15 محرّر، و5 قارئ.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{archived_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_view: boolean, guest_view_all_features: boolean, id: uuid, identifier: string, inbox_view: boolean, intake_count: int, issue_views_view: boolean, logo_props: object, member_role: int, module_view: boolean, name: string, network: int, page_view: boolean, project_lead: uuid|null, sort_order: number, updated_at: datetime, updated_by: uuid|null}>`

`POST /projects` إنشاء مشروع أو قائمة في مكان من الشجرة.
- يلزم: work:write
- من دون `department` يكون المشروع خارج الأقسام. وقيمة `kind` هي `project` أو `list`، والقائمة ليست فيها دورات ولا وحدات. ويصبح `project_lead` مديرًا أيضًا.
- المحتوى: `{department?: uuid|null, folder?: uuid|null, status_set?: uuid|null, kind?: "project"|"list", name: string, description?: string, network?: 0|2, identifier: string, module_view?: boolean, cycle_view?: boolean, issue_views_view?: boolean, page_view?: boolean, is_time_tracking_enabled?: boolean, guest_view_all_features?: boolean, archive_in?: int, close_in?: int, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, timezone?: string, external_source?: string|null, external_id?: string|null, default_assignee?: uuid|null, project_lead?: uuid|null, cover_image_asset?: uuid|null, estimate?: uuid|null, default_state?: uuid|null}`
- مثال: `{"name": "Website relaunch", "identifier": "WEB", "kind": "project", "department": "<ID>"}`
- الإجابة: 201 `Project`

`GET /projects/details` قائمة المشاريع المتاحة لك مع إعداداتها وأعضائها.
- يلزم: work:read
- المشاريع المؤرشفة موجودة في القائمة أيضًا، وفيها `archived_at`. ومعنى `member_role`: ‏20 مدير، و15 محرّر، و5 قارئ.
- المعاملات: `fields?: string, search?: string, limit?, cursor?`
  - `fields`: هذه الحقول فقط، تفصل بينها فواصل.
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<Project>`

`GET /projects/{project_id}` مشروع واحد مع إعداداته.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- إجابة المشروع المؤرشف هنا `404`، مع أنه يظهر في القائمة.
- الإجابة: 200 `Project`

`PATCH /projects/{project_id}` تعديل اسم المشروع أو وصفه أو إعداداته.
- يلزم: work:write
- `inbox_view: true` يشغّل الاستقبال، و`estimate` يحدد مقياس التقدير. ولا يمكن تعديل مشروع مؤرشف.
- المحتوى: `{name?: string, description?: string, network?: 0|2, identifier?: string, module_view?: boolean, cycle_view?: boolean, issue_views_view?: boolean, page_view?: boolean, is_time_tracking_enabled?: boolean, guest_view_all_features?: boolean, archive_in?: int, close_in?: int, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, timezone?: string, external_source?: string|null, external_id?: string|null, default_assignee?: uuid|null, project_lead?: uuid|null, cover_image_asset?: uuid|null, estimate?: uuid|null, default_state?: uuid|null, inbox_view?: boolean}`
- مثال: `{"name": "Website", "inbox_view": true}`
- الإجابة: 200 `Project`

`DELETE /projects/{project_id}` حذف المشروع بكل ما فيه.
- يلزم: work:write
- الإجابة: 204

`GET /project-identifiers` معرفة إن كان معرّف المشروع، مثل WEB، مستخدمًا من قبل.
- يلزم: work:read
- `exists` رقم، و0 يعني أن المعرّف متاح.
- المعاملات: `name: string`
  - `name`: معرّف المشروع المطلوب، مثل `WEB`.
- الإجابة: 200 `{exists: int}`

`GET /project-stats` عدد عناصر العمل والدورات والوحدات والأعضاء في المشاريع.
- يلزم: work:read
- `completed_issues` يشمل عناصر العمل الملغاة أيضًا.
- المعاملات: `fields?: string, project_ids?: string, limit?, cursor?`
  - `fields`: هذه الحقول فقط، تفصل بينها فواصل.
  - `project_ids`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
- الإجابة: 200 `Page<{completed_issues: int, id: uuid, total_cycles: int, total_issues: int, total_members: int, total_modules: int}>`

`GET /work-items/{project_identifier}-{number}` عنصر عمل واحد حسب رقمه، مثل WEB-12.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{archived_at: date|null, assignee_ids: uuid[], attachment_count: int, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, is_intake: boolean, is_subscribed: boolean, issue_attachments?: IssueAttachment[], issue_link?: IssueLink[], issue_reactions?: {actor: uuid, display_name: string, id: uuid, issue: uuid, reaction: string}[], issue_related?: RelatedWorkItem[], issue_relation?: RelatedWorkItem[], label_ids: uuid[], labels?: Label[], link_count: int, module_ids: uuid[], name: string, parent?: uuid|null, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state?: {color: string, group: string, id: uuid, name: string}, state_id: uuid, sub_issues_count: int, target_date: date|null, updated_at: datetime, updated_by: uuid|null}`

`GET /work-items` قائمة عناصر العمل في كل المشاريع المتاحة لك، حسب عوامل التصفية.
- يلزم: work:read
- عناصر العمل المؤرشفة والمنتظرة في الاستقبال غير موجودة في القائمة. ولا يعمل `updated_at__gt` إلا في قائمة مشروع واحد.
- المعاملات: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر. ويمكن أيضًا `customproperty_<ID of the field>`.
  - `project`: هذا المشروع فقط.
- الإجابة: 200 `Page<WorkItemRow>`

`GET /organization-views` قائمة طرق العرض المحفوظة التي تشمل عدة مشاريع.
- يلزم: work:read
- المعاملات: `fields?: string, order_by?: string, limit?, cursor?`
  - `fields`: هذه الحقول فقط، تفصل بينها فواصل.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر.
- الإجابة: 200 `Page<OrganizationView>`

`POST /organization-views` حفظ طريقة عرض تشمل عدة مشاريع.
- يلزم: work:write
- طريقة العرض الجديدة خاصة. تتم مشاركتها بإرسال `pz: {"sharing": "everyone"}`، أو `pz: {"sharing": "audience", "audience": [...]}` مع أشخاص وفرق وأقسام محددة.
- المحتوى: `OrganizationViewBody`
- الإجابة: 201 `OrganizationView`

`GET /organization-views/{view_id}` طريقة عرض محفوظة واحدة تشمل عدة مشاريع.
- يلزم: work:read
- الإجابة: 200 `OrganizationView`

`PUT /organization-views/{view_id}` استبدال طريقة عرض تشمل عدة مشاريع.
- يلزم: work:write
- الحقل `name` وحده مطلوب. وما يُترك يبقى كما هو.
- المحتوى: `OrganizationViewBody`
- الإجابة: 200 `OrganizationView`

`PATCH /organization-views/{view_id}` تعديل طريقة عرض تشمل عدة مشاريع.
- يلزم: work:write
- لا يغيّر المشاركة إلا المالك. ولا يمكن تعديل طريقة عرض مقفلة.
- المحتوى: `OrganizationViewBody2`
- الإجابة: 200 `OrganizationView`

`DELETE /organization-views/{view_id}` حذف طريقة عرض تشمل عدة مشاريع.
- يلزم: work:write
- الإجابة: 204

`GET /states` قائمة الحالات في المشاريع التي تشارك في عضويتها.
- يلزم: work:read
- قد تكون `group` أيضًا `blocked`، لعمل بدأ وتعطّل.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<State>`

`GET /project-labels` قائمة الوسوم في المشاريع التي تشارك في عضويتها.
- يلزم: work:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Label>`

`GET /cycles` قائمة الدورات في المشاريع التي تشارك في عضويتها.
- يلزم: work:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{backlog_issues: int, cancelled_issues: int, completed_issues: int, description: string, end_date: datetime, external_id: string|null, external_source: string|null, id: uuid, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, started_issues: int, total_issues: int, unstarted_issues: int}>`

`GET /modules` قائمة الوحدات في المشاريع التي تشارك في عضويتها.
- يلزم: work:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{archived_at: datetime|null, backlog_issues: int, cancelled_issues: int, completed_issues: int, created_at: datetime, description: string, description_html: string|null, external_id: string|null, external_source: string|null, id: uuid, lead_id: uuid|null, logo_props: object, member_ids: uuid[], name: string, project_id: uuid, sort_order: number, start_date: date|null, started_issues: int, status: string, target_date: date|null, total_issues: int, unstarted_issues: int, updated_at: datetime}>`

`GET /estimates` قائمة مقاييس التقدير المستخدمة في المشاريع.
- يلزم: work:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Estimate>`

`GET /me/drafts` قائمة مسودات عناصر العمل الخاصة بك.
- يلزم: work:read
- المعاملات: `exclude_meetings?: "1", no_due_date?: "1", project?: uuid, limit?, cursor?`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `project`: هذا المشروع فقط.
- الإجابة: 200 `Page<Draft>`

`POST /me/drafts` حفظ مسودة عنصر عمل لا تظهر لغيرك.
- يلزم: work:write
- المحتوى: `DraftBody`
- الإجابة: 201 `Draft`

`PATCH /me/drafts/{draft_id}` تعديل إحدى مسوداتك.
- يلزم: work:write
- لا يمكن تغيير `project_id` لاحقًا.
- المحتوى: `DraftBody`
- الإجابة: 204

`DELETE /me/drafts/{draft_id}` حذف إحدى مسوداتك.
- يلزم: work:write
- الإجابة: 204

`POST /me/drafts/{draft_id}/publish` تحويل المسودة إلى عنصر عمل في مشروعها.
- يلزم: work:write
- يُنشأ عنصر العمل من المحتوى المرسل لا من المسودة، فيلزم إرسال كل الحقول من جديد، وعلى الأقل `name`. يلزم أن يكون للمسودة مشروع، وتُحذف بعد ذلك.
- المحتوى: `{state_id?: uuid|null, parent_id?: uuid|null, label_ids?: uuid[], assignee_ids?: uuid[], name: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none", start_date?: date|null, target_date?: date|null, sort_order?: number, external_source?: string|null, external_id?: string|null, estimate_point?: uuid|null, cycle_id?: uuid, module_ids?: uuid[]}`
- الإجابة: 201 `{archived_at: date|null, assignee_ids: uuid[], assignees: uuid[], completed_at: datetime|null, created_at: datetime, created_by: uuid|null, description_html: string|null, estimate_point: uuid|null, external_id: string|null, external_source: string|null, id: uuid, label_ids: uuid[], labels: uuid[], name: string, parent: uuid|null, parent_id: uuid|null, point: any, priority: string, project: uuid, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state: uuid, state_id: uuid, target_date: date|null, type: any, updated_at: datetime, updated_by: uuid|null}`

`GET /search` البحث بالكلمات عن المشاريع وعناصر العمل والدورات والوحدات وطرق العرض والمستندات.
- يلزم: work:read
- في `results` قائمة لكل نوع من دون صفحات، وفيها 100 عنصر عمل على الأكثر. ويلزم أن تكون الكلمات متتالية في الاسم.
- المعاملات: `entities?: string, project_id?: uuid, search: string, workspace_search?: "true"|"false"`
  - `entities`: هذه الأنواع فقط، تفصل بينها فواصل: `project` و`issue` (عناصر العمل) و`cycle` و`module` و`issue_view` (طرق العرض) و`page` (المستندات) و`intake`.
  - `project_id`: المشروع الذي يكون البحث فيه، إذا لم يكن في كلها.
  - `search`: الكلمات المطلوب البحث عنها في الأسماء وفي أرقام مثل `WEB-12`.
  - `workspace_search`: مع `true` في كل المشاريع.
- الإجابة: 200 `{results: {cycle?: {id: uuid, name: string, project__identifier: string, project_id: uuid}[], intake?: {id: uuid, name: string, project__identifier: string, project_id: uuid, sequence_id: int}[], issue?: {id: uuid, name: string, project__identifier: string, project_id: uuid, sequence_id: int}[], issue_view?: {id: uuid, name: string, project__identifier: string, project_id: uuid}[], module?: {id: uuid, name: string, project__identifier: string, project_id: uuid}[], page: {id: uuid, name: string, project_identifiers: string[], project_ids: uuid[]}[], project?: {id: uuid, identifier: string, name: string}[]}}`

`GET /search/suggestions` اقتراح أشخاص أو مشاريع أو عناصر عمل أو دورات أو وحدات أو مستندات للإشارة إليها أو ربطها.
- يلزم: work:read
- المعاملات: `count?: int, project_id?: uuid, query?: string, query_type?: string`
  - `count`: العدد من كل نوع، وهو عادةً 5.
  - `project_id`: في هذا المشروع فقط.
  - `query`: الحروف أو الكلمات الأولى.
  - `query_type`: المطلوب، تفصل بينه فواصل: `user_mention` (الأشخاص) و`project` و`issue` (عناصر العمل) و`cycle` و`module` و`page` (المستندات).
- الإجابة: 200 `{cycle?: {id: uuid, name: string, project__identifier: string, project_id: uuid, status: string}[], issue?: {id: uuid, name: string, priority: string, project__identifier: string, project_id: uuid, sequence_id: int, state_id: uuid, type_id: uuid|null}[], module?: {id: uuid, name: string, project__identifier: string, project_id: uuid, status: string}[], page?: {id: uuid, logo_props: object, name: string, projects__id: uuid}[], project?: {id: uuid, identifier: string, logo_props: object, name: string}[], user_mention?: {member__avatar_url: string, member__display_name: string, member__id: uuid}[]}`

`GET /analytics` الأعداد الإجمالية في مشاريعك، إما نظرة عامة أو عناصر العمل حسب الحالة.
- يلزم: work:read
- المعاملات: `date_filter?: string, project_ids?: string, tab?: "overview"|"work-items"`
  - `date_filter`: الفترة، مثل `yesterday` أو `last_7_days` أو `last_30_days`.
  - `project_ids`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
  - `tab`: ما يُحسب.
- الإجابة: 200 `{backlog_work_items?: {count: int}, completed_work_items?: {count: int}, started_work_items?: {count: int}, total_admins?: {count: int}, total_cycles?: {count: int}, total_guests?: {count: int}, total_intake?: {count: int}, total_members?: {count: int}, total_projects?: {count: int}, total_users?: {count: int}, total_work_items: {count: int}, un_started_work_items?: {count: int}}`

`GET /analytics/stats` عدد عناصر العمل في كل مشروع حسب الحالة، لعرضها في جدول.
- يلزم: work:read
- لا أثر لـ `date_filter` هنا.
- المعاملات: `date_filter?: string, project_ids?: string, type?: "work-items", limit?, cursor?`
  - `date_filter`: الفترة، مثل `yesterday` أو `last_7_days` أو `last_30_days`.
  - `project_ids`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
  - `type`: أي أرقام.
- الإجابة: 200 `Page<{backlog_work_items: int, cancelled_work_items: int, completed_work_items: int, project__name: string, project_id: uuid, started_work_items: int, un_started_work_items: int}>`

`GET /analytics/charts` نقاط مخطط يشمل عدة مشاريع.
- يلزم: work:read
- قيمة `type` هي `projects` (عند تركها)، أو `work-items` لكل شهر، أو `custom-work-items` مع `x_axis` و`group_by`.
- المعاملات: `date_filter?: string, group_by?: "STATES"|"STATE_GROUPS"|"LABELS"|"ASSIGNEES"|"ESTIMATE_POINTS"|"CYCLES"|"MODULES"|"PRIORITY"|"START_DATE"|"TARGET_DATE"|"CREATED_AT"|"COMPLETED_AT"|"CREATED_BY", project_ids?: string, type?: "projects"|"work-items"|"custom-work-items", x_axis?: "STATES"|"STATE_GROUPS"|"LABELS"|"ASSIGNEES"|"ESTIMATE_POINTS"|"CYCLES"|"MODULES"|"PRIORITY"|"START_DATE"|"TARGET_DATE"|"CREATED_AT"|"COMPLETED_AT"|"CREATED_BY", limit?, cursor?`
  - `date_filter`: الفترة، مثل `yesterday` أو `last_7_days` أو `last_30_days`.
  - `group_by`: مع النوع `custom-work-items`، كيف تُقسم كل نقطة.
  - `project_ids`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
  - `type`: أي أرقام.
  - `x_axis`: مع النوع `custom-work-items`، ما تمثله نقاط المخطط.
- الإجابة: 200 `Page<{count: int, key: string, name: string}> & {data?: Data[], schema?: object}`

`GET /people/{user_id}/activity` قائمة ما غيّره شخص في عناصر العمل المتاحة لك.
- يلزم: work:read
- المعاملات: `order_by?: string, project?: uuid, limit?, cursor?`
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر.
  - `project`: هذه المشاريع فقط. يمكن تكرار المعامل.
- الإجابة: 200 `Page<{actor: uuid, actor_detail: ActorDetail, attachments: any[], comment: string|null, created_at: datetime, created_by: uuid|null, epoch: number, field: string|null, id: uuid, issue: uuid, issue_comment: any, issue_detail: WorkItemDetail, new_identifier: uuid|null, new_value: string|null, old_identifier: uuid|null, old_value: string|null, project: uuid, project_detail: ProjectDetail, source_data: any, updated_at: datetime, updated_by: uuid|null, verb: string}>`

`GET /people/{user_id}/work-items` قائمة عناصر العمل المتاحة لك التي أنشأها شخص أو كُلّف بها أو يتابعها.
- يلزم: work:read
- عناصر العمل التي كانت مسندة إلى الشخص سابقًا موجودة أيضًا.
- المعاملات: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر. ويمكن أيضًا `customproperty_<ID of the field>`.
  - `project`: هذا المشروع فقط.
- الإجابة: 200 `Page<WorkItemRow>`

`GET /people/{user_id}/profile` الملف الشخصي لشخص وأعداده في كل مشروع متاح لك.
- يلزم: work:read
- الإجابة: 200 `{project_data: {assigned_issues: int, completed_issues: int, created_issues: int, id: uuid, logo_props: object, pending_issues: int}[], user_data: {avatar_url: string|null, cover_image_url: string|null, date_joined: datetime, display_name: string, email: string, first_name: string, last_name: string, user_timezone: string}}`

`GET /people/{user_id}/stats` عدد عناصر عمل شخص حسب الحالة والأولوية.
- يلزم: work:read
- المعاملات: `exclude_meetings?: "1", no_due_date?: "1", project?: uuid`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `project`: هذا المشروع فقط.
- الإجابة: 200 `{assigned_issues: int, completed_issues: int, created_issues: int, pending_issues: int, present_cycles: {cycle__id: uuid, cycle__name: string, cycle__project_id: uuid}[], priority_distribution: {priority: string, priority_count: int, priority_order: int}[], state_distribution: {state_count: int, state_group: string}[], subscribed_issues: int, upcoming_cycles: {cycle__id: uuid, cycle__name: string, cycle__project_id: uuid}[]}`

`POST /projects/{project_id}/archive` أرشفة المشروع.
- يلزم: work:write
- الإجابة: 200 `{archived_at: datetime|null}`

`DELETE /projects/{project_id}/archive` إعادة المشروع من الأرشيف.
- يلزم: work:write
- الإجابة: 204

`GET /projects/{project_id}/members` قائمة أعضاء المشروع مع أدوارهم.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- معنى `role`: ‏20 مدير، و15 محرّر، و5 قارئ. حسابات الخدمة غير موجودة في القائمة.
- المعاملات: `audiences?: string, limit?, cursor?`
  - `audiences`: مع أي قيمة تُضاف الفرق والأقسام التي لها دور في المشروع، إذا كان لك القرار في الأدوار.
- الإجابة: 200 `Page<{created_at: datetime, id: uuid, member: uuid, original_role: int, pz: {name?: string, roles: {id: uuid, key: string|null, name: {ar: string, en: string, label: string}}[], via: {id: uuid, kind: string, label: string, role: uuid}[]}, role: int}> & {audiences?: {audience: {id: uuid, kind: string, label: string, service_account: boolean}[], by: any, id: uuid, place: {project: uuid}, role: {id: uuid, key: string, name: {ar: string, en: string, label: string}}, since: datetime}[]}`

`GET /projects/{project_id}/members/{membership_id}` عضوية واحدة في المشروع.
- يلزم: work:read
- معنى `role`: ‏20 مدير، و15 محرّر، و5 قارئ.
- الإجابة: 200 `{comment: string|null, created_at: datetime, created_by: uuid|null, id: uuid, is_active: boolean, member: Member, project: ProjectDetail, role: int, sort_order: number, updated_at: datetime, updated_by: uuid|null}`

`GET /projects/{project_id}/members/me` عضويتك في المشروع.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- معنى `role`: ‏20 مدير، و15 محرّر، و5 قارئ.
- الإجابة: 200 `{comment: string|null, created_at: datetime, created_by: uuid|null, default_props: {display_filters: object, filters: object}, id: uuid, is_active: boolean, member: ActorDetail, preferences: {navigation: {default_tab: string, hide_in_more_menu: any[]}, pages: {block_display: boolean}}, project: ProjectDetail, role: int, sort_order: number, updated_at: datetime, updated_by: uuid|null}`

`GET /projects/{project_id}/work-items` قائمة عناصر العمل في المشروع، حسب التصفية والترتيب المطلوبين.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- عناصر العمل المؤرشفة والمنتظرة في الاستقبال غير موجودة في القائمة.
- المعاملات: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, updated_at__gt?: datetime, limit?, cursor?`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر. ويمكن أيضًا `customproperty_<ID of the field>`.
  - `project`: هذا المشروع فقط.
  - `updated_at__gt`: ما تغيّر بعد هذه اللحظة فقط.
- الإجابة: 200 `Page<WorkItemRow>`

`POST /projects/{project_id}/work-items` إنشاء عنصر عمل في المشروع.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الأشخاص الذين لا يمكنهم التعديل في المشروع ووسوم المشاريع الأخرى تُترك دون خطأ، ولذلك تلزم مقارنة الإجابة. ومن دون `assignee_ids` يُسند إلى المسؤول المعتاد في المشروع. وللدورات والوحدات عناوينها.
- المحتوى: `{state_id?: uuid|null, parent_id?: uuid|null, label_ids?: uuid[], assignee_ids?: uuid[], name: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none", start_date?: date|null, target_date?: date|null, sort_order?: number, external_source?: string|null, external_id?: string|null, estimate_point?: uuid|null}`
- مثال: `{"name": "Order laptops", "description_html": "<p>Three for the new team.</p>", "state_id": "<ID>", "priority": "high", "assignee_ids": ["<ID>"], "label_ids": [], "start_date": "2026-05-18", "target_date": "2026-05-31"}`
- الإجابة: 201 `{archived_at: date|null, assignee_ids: uuid[], attachment_count: int|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], link_count: int|null, module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, sub_issues_count: int|null, target_date: date|null, updated_at: datetime, updated_by: uuid|null}`

`GET /projects/{project_id}/work-items/several` عدة عناصر عمل من المشروع حسب معرّفاتها.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `exclude_meetings?: "1", fields?: string, filters?: string, issues: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `fields`: هذه الحقول فقط، تفصل بينها فواصل.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `issues`: معرّفات عناصر العمل، تفصل بينها فواصل.
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر. ويمكن أيضًا `customproperty_<ID of the field>`.
  - `project`: هذا المشروع فقط.
- الإجابة: 200 `Page<{archived_at: date|null, assignee_ids: uuid[], attachment_count: int, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, issue_attachments?: IssueAttachment[], issue_link?: IssueLink[], issue_reactions?: {actor: uuid, display_name: string, id: uuid, issue: uuid, reaction: string}[], issue_related?: RelatedWorkItem[], issue_relation?: RelatedWorkItem[], label_ids: uuid[], labels?: Label[], link_count: int, module_ids: uuid[], name: string, parent?: uuid|null, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state?: {color: string, group: string, id: uuid, name: string}, state_id: uuid, sub_issues_count: int, target_date: date|null, updated_at: datetime, updated_by: uuid|null}>`

`GET /projects/{project_id}/work-items/detailed` قائمة عناصر العمل في المشروع، مع علاقاتها عند طلبها.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- `expand=issue_relation,issue_related` يضيف العلاقات: المسجلة في هذا العنصر، والمسجلة في العنصر الآخر.
- المعاملات: `description?: "true"|"false", exclude_meetings?: "1", fields?: string, filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `description`: مع `true` يُضاف نص كل عنصر عمل.
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `fields`: هذه الحقول فقط، تفصل بينها فواصل.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر. ويمكن أيضًا `customproperty_<ID of the field>`.
  - `project`: هذا المشروع فقط.
- الإجابة: 200 `Page<{archived_at: date|null, assignee_ids: uuid[], attachment_count: int, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, issue_related?: RelatedWorkItem[], issue_relation?: RelatedWorkItem[], label_ids: uuid[], link_count: int, module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, sub_issues_count: int, target_date: date|null, updated_at: datetime, updated_by: uuid|null}>`

`GET /projects/{project_id}/work-items/{work_item_id}` عنصر عمل واحد مع وصفه.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{archived_at: date|null, assignee_ids: uuid[], attachment_count: int|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, is_subscribed: boolean, issue_attachments?: IssueAttachment[], issue_link?: IssueLink[], issue_reactions?: {actor: uuid, display_name: string, id: uuid, issue: uuid, reaction: string}[], issue_related?: RelatedWorkItem[], issue_relation?: RelatedWorkItem[], label_ids: uuid[], labels?: Label[], link_count: int|null, module_ids: uuid[], name: string, parent?: uuid|null, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state?: {color: string, group: string, id: uuid, name: string}, state_id: uuid, sub_issues_count: int|null, target_date: date|null, updated_at: datetime, updated_by: uuid|null}`

`PATCH /projects/{project_id}/work-items/{work_item_id}` تعديل عنصر عمل، مثل حالته أو تواريخه أو وسومه أو المكلَّفين به.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الأشخاص الذين لا يمكنهم التعديل في المشروع ووسوم المشاريع الأخرى تُترك دون خطأ. وعنصر العمل الموجود في الأرشيف أو في الاستقبال إجابته `404`.
- المحتوى: `{state_id?: uuid|null, parent_id?: uuid|null, label_ids?: uuid[], assignee_ids?: uuid[], name?: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none", start_date?: date|null, target_date?: date|null, sort_order?: number, external_source?: string|null, external_id?: string|null, estimate_point?: uuid|null}`
- مثال: `{"state_id": "<ID>", "target_date": "2026-06-07"}`
- الإجابة: 204

`DELETE /projects/{project_id}/work-items/{work_item_id}` حذف عنصر عمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- تُحذف معه عناصره الفرعية بعد قليل.
- الإجابة: 204

`GET /projects/{project_id}/work-items/{work_item_id}/archive` عنصر عمل واحد من الأرشيف.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{archived_at: date|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, description_html: string|null, estimate_point: uuid|null, id: uuid, is_subscribed: boolean, name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, target_date: date|null, updated_at: datetime, updated_by: uuid|null}`

`POST /projects/{project_id}/work-items/{work_item_id}/archive` أرشفة عنصر عمل مكتمل أو ملغى.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{archived_at: date|null}`

`DELETE /projects/{project_id}/work-items/{work_item_id}/archive` إعادة عنصر عمل من الأرشيف.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`GET /projects/{project_id}/archived-work-items` قائمة عناصر العمل المؤرشفة في المشروع.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, show_sub_issues?: "true"|"false", limit?, cursor?`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر. ويمكن أيضًا `customproperty_<ID of the field>`.
  - `project`: هذا المشروع فقط.
  - `show_sub_issues`: مع `false` عناصر العمل التي ليست تحت غيرها فقط.
- الإجابة: 200 `Page<WorkItemRow>`

`GET /projects/{project_id}/deleted-work-items` عرض معرّفات عناصر العمل المحذوفة أو المؤرشفة، كي تُزال من نسخة خارجية.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- في القائمة معرّفات. ويخرج منها المحذوف بعد نحو 60 يومًا. ولا يشمل `updated_at__gt` ما حذفه `delete-several`، فالاستدعاء من دونه أدق.
- المعاملات: `updated_at__gt?: datetime, limit?, cursor?`
  - `updated_at__gt`: ما تغيّر بعد هذه اللحظة فقط.
- الإجابة: 200 `Page<uuid>`

`POST /projects/{project_id}/work-items/archive-several` أرشفة عدة عناصر عمل دفعة واحدة.
- يلزم: work:write
- يلزم أن تكون كلها مكتملة أو ملغاة، وإلا فلا يُؤرشف شيء منها.
- المحتوى: `{issue_ids: uuid[]}`
- الإجابة: 200 `{archived_at: date|null}`

`DELETE /projects/{project_id}/work-items/delete-several` حذف عدة عناصر عمل دفعة واحدة.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- المعرّفات غير الموجودة أو المؤرشفة تُتجاوز، و`message` وحدها توضح عدد ما حُذف. وتبقى العناصر الفرعية.
- المحتوى: `{issue_ids: uuid[]}`
- الإجابة: 200 `{message: string|null}`

`POST /projects/{project_id}/work-items/dates` تعديل تواريخ البدء والاستحقاق لعدة عناصر عمل دفعة واحدة.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- لا يُفرغ `null` التاريخ: لذلك يُستخدم `PATCH`. المعرّفات غير الموجودة في المشروع تُتجاوز. وإذا كان تاريخ بدء بعد تاريخ استحقاقه فلا يُحفظ شيء.
- المحتوى: `{updates: {id: uuid, start_date?: date, target_date?: date}[]}`
- مثال: `{"updates": [{"id": "<ID>", "start_date": "2026-05-18", "target_date": "2026-05-31"}]}`
- الإجابة: 200 `{message: string|null}`

`GET /projects/{project_id}/work-items/search` البحث بالكلمات عن عناصر عمل لربطها، مثلًا عنصرًا أصل أو ضمن دورة.
- يلزم: work:read
- 100 عنصر عمل على الأكثر.
- المعاملات: `cycle?: "true"|"false", issue_id?: uuid, issue_relation?: "true"|"false", module?: uuid, parent?: "true"|"false", search?: string, sub_issue?: "true"|"false", target_date?: "none", workspace_search?: "true"|"false", limit?, cursor?`
  - `cycle`: مع `true` ما ليس في أي دورة فقط.
  - `issue_id`: عنصر العمل المطلوب ربطه. يلزم مع `parent` و`sub_issue` و`issue_relation`.
  - `issue_relation`: مع `true` ما ليست له علاقة بـ `issue_id` بعد فقط.
  - `module`: ما ليس في هذه الوحدة فقط.
  - `parent`: مع `true` ما يصلح أن يكون العنصر الأصل لـ `issue_id` فقط.
  - `search`: الكلمات المطلوب البحث عنها.
  - `sub_issue`: مع `true` ما يمكن وضعه تحت `issue_id` فقط.
  - `target_date`: مع `none` ما ليس له تاريخ استحقاق فقط.
  - `workspace_search`: مع `true` في كل المشاريع.
- الإجابة: 200 `Page<{id: uuid, name: string, project__identifier: string, project__name: string, project_id: uuid, sequence_id: int, start_date: date|null, state__color: string, state__group: string, state__name: string}>`

`GET /projects/{project_id}/work-items/{work_item_id}/description-versions` قائمة الإصدارات السابقة من وصف عنصر العمل.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- أحدث إصدار هو النص الحالي. وتغييرات الشخص نفسه خلال 10 دقائق إصدار واحد.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<DescriptionVersion> & {cursor: string, page_count: int}`

`GET /projects/{project_id}/work-items/{work_item_id}/description-versions/{version_id}` إصدار سابق واحد من وصف عنصر العمل.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `ProjectDescriptionVersion`

`GET /projects/{project_id}/comments/{comment_id}/reactions` قائمة التفاعلات مع تعليق.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `search?: string, limit?, cursor?`
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<Reaction>`

`POST /projects/{project_id}/comments/{comment_id}/reactions` إضافة تفاعلك مع تعليق.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- قيمة `reaction` هي الرمز التعبيري كرقم عشري، مثل `128077` للإبهام المرفوع، مع `-` بين عدة أرقام. ولا يُقبل التفاعل نفسه مرتين.
- المحتوى: `{reaction: string}`
- الإجابة: 201 `Reaction`

`DELETE /projects/{project_id}/comments/{comment_id}/reactions/{reaction_code}` إزالة تفاعلك مع تعليق.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`GET /projects/{project_id}/states` قائمة الحالات الممكنة لعناصر العمل في المشروع.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- قد تكون `group` أيضًا `blocked`، لعمل بدأ وتعطّل.
- المعاملات: `search?: string, limit?, cursor?`
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<State>`

`POST /projects/{project_id}/states` إنشاء حالة في المشروع.
- يلزم: work:write
- تشترك المشاريع عادةً في مجموعة حالات. إذا كان لك تعديل المجموعة وصل التغيير إلى كل مشروع يستخدمها، وإلا فالإجابة `409` مع `statuses_come_from_a_set`.
- المحتوى: `{name: string, color: string, group?: "backlog"|"unstarted"|"started"|"completed"|"cancelled"|"triage", description?: string, sequence?: number, order?: number, name_ar?: string}`
- مثال: `{"name": "In review", "group": "started", "color": "#3366FF"}`
- الإجابة: 200 `ProjectState`

`GET /projects/{project_id}/states/{state_id}` حالة واحدة من حالات المشروع.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `ProjectState`

`PATCH /projects/{project_id}/states/{state_id}` تعديل حالة في المشروع.
- يلزم: work:write
- تشترك المشاريع عادةً في مجموعة حالات. إذا كان لك تعديل المجموعة وصل التغيير إلى كل مشروع يستخدمها، وإلا فالإجابة `409` مع `statuses_come_from_a_set`.
- المحتوى: `{name?: string, color?: string, group?: "backlog"|"unstarted"|"started"|"completed"|"cancelled"|"triage", description?: string, sequence?: number, order?: number, name_ar?: string}`
- الإجابة: 200 `ProjectState`

`DELETE /projects/{project_id}/states/{state_id}` حذف حالة ليست لأي عنصر عمل.
- يلزم: work:write
- تكون الإجابة `409` مع `status_in_use` أيضًا إذا كانت الحالة لعنصر عمل في مشروع آخر له المجموعة نفسها. ولا يمكن حذف آخر حالة في المجموعتين `unstarted` و`completed`.
- الإجابة: 204

`POST /projects/{project_id}/states/{state_id}/mark-default` جعل هذه الحالة حالة عناصر العمل الجديدة.
- يلزم: work:write
- الإجابة: 204

`GET /projects/{project_id}/labels` قائمة الوسوم الممكنة لعناصر العمل في المشروع.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- تظهر `from` في الوسوم القادمة من المؤسسة أو من قسم. ولا يمكن تعديل وسم منها أو حذفه هنا: `409` مع `label_comes_from_above`.
- المعاملات: `search?: string, limit?, cursor?`
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<ProjectLabel>`

`POST /projects/{project_id}/labels` إنشاء وسم في المشروع.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{parent?: uuid|null, name: string, color?: string, sort_order?: number, name_ar?: string}`
- مثال: `{"name": "Print", "color": "#3366FF"}`
- الإجابة: 201 `ProjectLabel`

`PATCH /projects/{project_id}/labels/{label_id}` تعديل وسم في المشروع.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{parent?: uuid|null, name?: string, color?: string, sort_order?: number, name_ar?: string}`
- الإجابة: 200 `ProjectLabel`

`DELETE /projects/{project_id}/labels/{label_id}` حذف وسم من المشروع.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`GET /projects/{project_id}/estimates` قائمة مقاييس التقدير في المشروع مع نقاطها.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Estimate>`

`POST /projects/{project_id}/estimates` إنشاء مقياس تقدير مع نقاطه.
- يلزم: work:write
- لا يستخدم المشروع المقياس إلا بعد `PATCH /projects/{project_id}` مع `estimate`. ومع النوع `points` يلزم أن تكون كل `value` رقمًا. طول `value` حتى 20 حرفًا، و`key` هو الترتيب.
- المحتوى: `{estimate: {name?: string, type?: "categories"|"points"|"time"}, estimate_points: {id?: uuid, key: int, value: string}[]}`
- مثال: `{"estimate": {"name": "Points", "type": "points"}, "estimate_points": [{"key": 1, "value": "1"}, {"key": 2, "value": "3"}]}`
- الإجابة: 200 `Estimate`

`GET /projects/{project_id}/estimates/{estimate_id}` مقياس تقدير واحد مع نقاطه.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `Estimate`

`PATCH /projects/{project_id}/estimates/{estimate_id}` تعديل مقياس تقدير ونقاطه.
- يلزم: work:write
- `estimate_points` يعدّل النقاط الموجودة حسب `id`. ولا يضيف نقاطًا ولا يحذفها.
- المحتوى: `{estimate?: {name?: string, type?: "categories"|"points"|"time"}, estimate_points: {id?: uuid, key: int, value: string}[]}`
- الإجابة: 200 `Estimate`

`DELETE /projects/{project_id}/estimates/{estimate_id}` حذف مقياس تقدير.
- يلزم: work:write
- الإجابة: 204

`POST /projects/{project_id}/estimates/{estimate_id}/points` إضافة نقطة إلى مقياس تقدير.
- يلزم: work:write
- المحتوى: `{key: int, value: string}`
- الإجابة: 200 `Point`

`PATCH /projects/{project_id}/estimates/{estimate_id}/points/{point_id}` تعديل نقطة في مقياس تقدير.
- يلزم: work:write
- المحتوى: `{key?: int, description?: string, value?: string}`
- الإجابة: 200 `Point`

`DELETE /projects/{project_id}/estimates/{estimate_id}/points/{point_id}` حذف نقطة من مقياس تقدير، مع إمكان نقل عناصر عملها إلى نقطة أخرى.
- يلزم: work:write
- قيمة `new_estimate_id` معرّف نقطة أخرى، وليس معرّف مقياس. ومن دونه تفقد عناصر العمل تقديرها.
- المحتوى: `{new_estimate_id?: uuid}`
- الإجابة: 200 `Page<Point>`

`GET /projects/{project_id}/views` قائمة طرق العرض المحفوظة في المشروع.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `fields?: string, limit?, cursor?`
  - `fields`: هذه الحقول فقط، تفصل بينها فواصل.
- الإجابة: 200 `Page<View>`

`POST /projects/{project_id}/views` حفظ طريقة عرض في المشروع.
- يلزم: work:write
- طريقة العرض الجديدة خاصة. تتم مشاركتها بإرسال `pz: {"sharing": "everyone"}`، أو `pz: {"sharing": "audience", "audience": [...]}` مع أشخاص وفرق وأقسام محددة.
- المحتوى: `OrganizationViewBody`
- مثال: `{"name": "Urgent work", "rich_filters": {"priority__in": "urgent,high"}}`
- الإجابة: 201 `View`

`GET /projects/{project_id}/views/{view_id}` طريقة عرض محفوظة واحدة في المشروع.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `View`

`PUT /projects/{project_id}/views/{view_id}` استبدال طريقة عرض في المشروع.
- يلزم: work:write
- الحقل `name` وحده مطلوب. وما يُترك يبقى كما هو.
- المحتوى: `OrganizationViewBody`
- الإجابة: 200 `View`

`PATCH /projects/{project_id}/views/{view_id}` تعديل طريقة عرض في المشروع.
- يلزم: work:write
- لا يغيّر المشاركة إلا المالك. ولا يمكن تعديل طريقة عرض مقفلة.
- المحتوى: `OrganizationViewBody2`
- الإجابة: 200 `View`

`DELETE /projects/{project_id}/views/{view_id}` حذف طريقة عرض من المشروع.
- يلزم: work:write
- الإجابة: 204

`GET /projects/{project_id}/cycles` قائمة دورات المشروع مع تقدمها.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- قيمة `status` هي `CURRENT` أو `UPCOMING` أو `COMPLETED`، أو `DRAFT` لدورة بلا تواريخ.
- المعاملات: `cycle_view?: "all"|"current", search?: string, limit?, cursor?`
  - `cycle_view`: مع `current` الدورة الجارية فقط.
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<{assignee_ids: uuid[], cancelled_issues: int, completed_issues: int, created_by: uuid|null, description: string, end_date: datetime, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, status: string, total_issues: int, version: int}>`

`POST /projects/{project_id}/cycles` إنشاء دورة في المشروع.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- يُرسل `start_date` و`end_date` معًا أو لا يُرسلان. التواريخ المتداخلة مع دورة أخرى لا تُرفض، فيلزم سؤال `date-check` أولًا. والقائمة ليست فيها دورات: `409` مع `list_has_no_cycles_or_modules`.
- المحتوى: `{name: string, description?: string, start_date?: datetime|null, end_date?: datetime|null, sort_order?: number, external_source?: string|null, external_id?: string|null, progress_snapshot?: any, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, timezone?: string, version?: int}`
- مثال: `{"name": "Sprint 12", "start_date": "2026-05-04", "end_date": "2026-05-15"}`
- الإجابة: 201 `Cycle`

`POST /projects/{project_id}/cycles/date-check` معرفة إن كانت التواريخ تتداخل مع دورة أخرى في المشروع.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- تكون `status` هي `true` إذا كانت التواريخ متاحة. ويُرسل `cycle_id` لاستثناء الدورة التي يجري تعديلها.
- المحتوى: `{start_date: date, end_date: date, cycle_id?: uuid}`
- الإجابة: 200 `{status: boolean}`

`GET /projects/{project_id}/cycles/{cycle_id}` دورة واحدة مع تقدمها.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{assignee_ids: uuid[], completed_issues: int, created_by: uuid|null, description: string, end_date: datetime, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, status: string, sub_issues: int, total_issues: int, version: int}`

`PATCH /projects/{project_id}/cycles/{cycle_id}` تعديل اسم الدورة أو تواريخها أو وصفها.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- لا يمكن في دورة منتهية إلا تعديل `sort_order`. ويُرسل التاريخان معًا.
- المحتوى: `{name?: string, description?: string, start_date?: datetime|null, end_date?: datetime|null, sort_order?: number, external_source?: string|null, external_id?: string|null, progress_snapshot?: any, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, timezone?: string, version?: int}`
- الإجابة: 200 `Cycle`

`DELETE /projects/{project_id}/cycles/{cycle_id}` حذف الدورة مع بقاء عناصر عملها.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`GET /projects/{project_id}/cycles/{cycle_id}/analytics` توزيع عمل الدورة على الأشخاص والوسوم، وتقدمه يومًا بيوم.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- يلزم أن يكون للدورة تاريخان. و`type=points` يحسب نقاط التقدير ويلزمه مقياس من النوع `points`.
- المعاملات: `type?: "issues"|"points"`
  - `type`: ما يُحسب.
- الإجابة: 200 `{assignees: {assignee_id: uuid|null, avatar_url: string|null, completed_issues: int, display_name: string|null, pending_issues: int, total_issues: int}[], completion_chart: {[key]: int|null}, labels: ProjectLabel2[]}`

`GET /projects/{project_id}/cycles/{cycle_id}/progress` عدد عناصر العمل في الدورة حسب الحالة.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{backlog_estimate_points: int, backlog_issues: int, cancelled_estimate_points: int, cancelled_issues: int, completed_estimate_points: int, completed_issues: int, started_estimate_points: int, started_issues: int, total_estimate_points: number, total_issues: int, unstarted_estimate_points: int, unstarted_issues: int}`

`POST /projects/{project_id}/cycles/{cycle_id}/archive` أرشفة دورة منتهية.
- يلزم: work:write
- الإجابة: 200 `{archived_at: datetime|null}`

`DELETE /projects/{project_id}/cycles/{cycle_id}/archive` إعادة الدورة من الأرشيف.
- يلزم: work:write
- الإجابة: 204

`GET /projects/{project_id}/cycles/{cycle_id}/work-items` قائمة عناصر العمل في الدورة.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر. ويمكن أيضًا `customproperty_<ID of the field>`.
  - `project`: هذا المشروع فقط.
- الإجابة: 200 `Page<WorkItemRow>`

`POST /projects/{project_id}/cycles/{cycle_id}/work-items` إضافة عناصر عمل إلى الدورة.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- عنصر العمل في دورة واحدة فقط، فيُنقل من دورته السابقة. والدورة المنتهية لا تقبل عناصر. وإذا كان أحد `issues` في هذه الدورة بالفعل فالإجابة `400` للاستدعاء كله.
- المحتوى: `{issues: uuid[]}`
- مثال: `{"issues": ["<ID>"]}`
- الإجابة: 201 `{message: string|null}`

`DELETE /projects/{project_id}/cycles/{cycle_id}/work-items/{work_item_id}` إزالة عنصر عمل من الدورة.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`POST /projects/{project_id}/cycles/{cycle_id}/transfer` نقل عناصر العمل غير المنتهية من دورة إلى دورة أخرى لم تنته.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- قيمة `new_cycle_id` هي الدورة المقصودة. وتبقى أرقام الدورة القديمة كما كانت في تلك اللحظة.
- المحتوى: `{new_cycle_id: uuid}`
- الإجابة: 200 `{message: string|null}`

`GET /projects/{project_id}/archived-cycles` قائمة الدورات المؤرشفة في المشروع.
- يلزم: work:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{archived_at: datetime|null, assignee_ids: uuid[], backlog_issues: int, cancelled_issues: int, completed_issues: int, description: string, end_date: datetime, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, started_issues: int, status: string, total_issues: int, unstarted_issues: int}>`

`GET /projects/{project_id}/archived-cycles/{cycle_id}` دورة واحدة من الأرشيف.
- يلزم: work:read
- الإجابة: 200 `{archived_at: datetime|null, assignee_ids: uuid[], backlog_issues: int, cancelled_issues: int, completed_estimate_points: number, completed_issues: int, created_by: uuid|null, description: string, distribution: {assignees: Assignee[], completion_chart: {[key]: int|null}, labels: ProjectLabel2[]}, end_date: datetime, estimate_distribution: {}, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, logo_props: object, name: string, owned_by_id: uuid, progress_snapshot: {}, project_id: uuid, sort_order: number, start_date: datetime|null, started_issues: int, status: string, sub_issues: int, total_estimate_points: number, total_issues: int, unstarted_issues: int}`

`GET /projects/{project_id}/modules` قائمة وحدات المشروع مع تقدمها.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `fields?: string, limit?, cursor?`
  - `fields`: هذه الحقول فقط، تفصل بينها فواصل.
- الإجابة: 200 `Page<Module>`

`POST /projects/{project_id}/modules` إنشاء وحدة في المشروع.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- يلزم ألا يتكرر الاسم في المشروع. والقائمة ليست فيها وحدات: `409` مع `list_has_no_cycles_or_modules`.
- المحتوى: `{lead_id?: uuid|null, member_ids?: uuid[], name: string, description?: string, description_html?: any, start_date?: date|null, target_date?: date|null, status?: "backlog"|"planned"|"in-progress"|"paused"|"completed"|"cancelled", sort_order?: number, external_source?: string|null, external_id?: string|null, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, lead?: uuid|null}`
- مثال: `{"name": "Print", "start_date": "2026-05-04", "target_date": "2026-06-30", "member_ids": ["<ID>"]}`
- الإجابة: 201 `Module`

`GET /projects/{project_id}/modules/{module_id}` وحدة واحدة مع روابطها وتقدمها.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `ProjectModule`

`PATCH /projects/{project_id}/modules/{module_id}` تعديل وحدة، مثل تواريخها أو قائدها أو حالتها.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- `member_ids` يستبدل القائمة كلها.
- المحتوى: `{lead_id?: uuid|null, member_ids?: uuid[], name?: string, description?: string, description_html?: any, start_date?: date|null, target_date?: date|null, status?: "backlog"|"planned"|"in-progress"|"paused"|"completed"|"cancelled", sort_order?: number, external_source?: string|null, external_id?: string|null, logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, lead?: uuid|null}`
- الإجابة: 200 `Module`

`DELETE /projects/{project_id}/modules/{module_id}` حذف الوحدة مع بقاء عناصر عملها.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`POST /projects/{project_id}/modules/{module_id}/archive` أرشفة وحدة مكتملة أو ملغاة.
- يلزم: work:write
- الإجابة: 200 `{archived_at: datetime|null}`

`DELETE /projects/{project_id}/modules/{module_id}/archive` إعادة الوحدة من الأرشيف.
- يلزم: work:write
- الإجابة: 204

`GET /projects/{project_id}/modules/{module_id}/work-items` قائمة عناصر العمل في الوحدة.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `exclude_meetings?: "1", filters?: string, no_due_date?: "1", order_by?: string, project?: uuid, limit?, cursor?`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر. ويمكن أيضًا `customproperty_<ID of the field>`.
  - `project`: هذا المشروع فقط.
- الإجابة: 200 `Page<WorkItemRow>`

`POST /projects/{project_id}/modules/{module_id}/work-items` إضافة عناصر عمل إلى الوحدة.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{issues: uuid[]}`
- مثال: `{"issues": ["<ID>"]}`
- الإجابة: 201 `{message: string|null}`

`DELETE /projects/{project_id}/modules/{module_id}/work-items/{work_item_id}` إزالة عنصر عمل من الوحدة.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`POST /projects/{project_id}/modules/{module_id}/links` إضافة رابط إلى الوحدة.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{title?: string|null, url: url}`
- الإجابة: 201 `LinkModule`

`PATCH /projects/{project_id}/modules/{module_id}/links/{link_id}` تعديل رابط في الوحدة.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- يلزم دائمًا إرسال `url`، حتى إذا تغيّر `title` وحده.
- المحتوى: `{title?: string|null, url?: url}`
- الإجابة: 200 `LinkModule`

`DELETE /projects/{project_id}/modules/{module_id}/links/{link_id}` حذف رابط من الوحدة.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`GET /projects/{project_id}/archived-modules` قائمة الوحدات المؤرشفة في المشروع.
- يلزم: work:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{archived_at: datetime|null, backlog_issues: int, cancelled_issues: int, completed_issues: int, created_at: datetime, description: string, description_html: string|null, external_id: string|null, external_source: string|null, id: uuid, is_favorite: boolean, lead_id: uuid|null, member_ids: uuid[], name: string, project_id: uuid, sort_order: number, start_date: date|null, started_issues: int, status: string, target_date: date|null, total_issues: int, unstarted_issues: int, updated_at: datetime}>`

`GET /projects/{project_id}/archived-modules/{module_id}` وحدة واحدة من الأرشيف.
- يلزم: work:read
- الإجابة: 200 `ProjectModule`

`GET /projects/{project_id}/intake` قائمة عناصر العمل في استقبال المشروع التي تنتظر القبول.
- يلزم: work:read
- المشروع الذي ليس فيه استقبال إجابته `404`. ويُشغَّل بـ `PATCH /projects/{project_id}` مع `inbox_view: true`.
- المعاملات: `exclude_meetings?: "1", no_due_date?: "1", order_by?: string, project?: uuid, status?: string, limit?, cursor?`
  - `exclude_meetings`: مع `1` من دون الاجتماعات.
  - `no_due_date`: مع `1` عناصر العمل التي ليس لها تاريخ استحقاق فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مثل `issue__created_at`، مع `-` قبله للاتجاه الآخر.
  - `project`: هذا المشروع فقط.
  - `status`: هذه فقط: `-2` بالانتظار، و`-1` مرفوض، و`0` مؤجل، و`1` مقبول، و`2` مكرر، تفصل بينها فواصل. ومن دونه ما هو بالانتظار فقط.
- الإجابة: 200 `Page<{created_by: uuid|null, duplicate_to: uuid|null, id: uuid, issue: {created_at: datetime, created_by: uuid|null, id: uuid, label_ids: uuid[], name: string, priority: string, project_id: uuid, sequence_id: int}, snoozed_till: datetime|null, source: string, status: int}>`

`POST /projects/{project_id}/intake` إضافة عنصر عمل إلى استقبال المشروع.
- يلزم: work:write
- حقول عنصر العمل داخل `issue`. ويلزم أن تكون في المشروع `inbox_view: true`.
- المحتوى: `{issue: {name: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none"}}`
- مثال: `{"issue": {"name": "New logo", "description_html": "<p>For the fair.</p>", "priority": "low"}}`
- الإجابة: 200 `Intake`

`GET /projects/{project_id}/intake/{work_item_id}` عنصر عمل واحد في الاستقبال.
- يلزم: work:read
- الإجابة: 200 `Intake`

`PATCH /projects/{project_id}/intake/{work_item_id}` قبول عنصر عمل في الاستقبال أو رفضه أو تأجيله أو تعديله.
- يلزم: work:write
- في `status`: ‏1 للقبول، و-1 للرفض، و0 للتأجيل حتى `snoozed_till`، و2 لتحديده مكررًا من `duplicate_to`. والقرار للمدير وحده: من غيره تُهمل `status` دون خطأ. وتعديلات عنصر العمل داخل `issue`.
- المحتوى: `{status?: -2|-1|0|1|2, snoozed_till?: datetime|null, duplicate_to?: uuid|null, issue?: {name?: string, description_html?: string, priority?: "urgent"|"high"|"medium"|"low"|"none"}}`
- مثال: `{"status": 1}`
- الإجابة: 200 `Intake`

`DELETE /projects/{project_id}/intake/{work_item_id}` حذف عنصر عمل من الاستقبال.
- يلزم: work:write
- يُحذف عنصر العمل أيضًا، إلا المقبول فيبقى في المشروع.
- الإجابة: 204

`GET /projects/{project_id}/intake/state` الحالة التي تكون لعناصر العمل أثناء انتظارها في الاستقبال.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `ProjectState`

`GET /projects/{project_id}/intake/{work_item_id}/description-versions` قائمة الإصدارات السابقة من وصف عنصر عمل في الاستقبال.
- يلزم: work:read
- أحدث إصدار هو النص الحالي. وتغييرات الشخص نفسه خلال 10 دقائق إصدار واحد.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<DescriptionVersion> & {cursor: string, page_count: int}`

`GET /projects/{project_id}/intake/{work_item_id}/description-versions/{version_id}` إصدار سابق واحد من وصف عنصر عمل في الاستقبال.
- يلزم: work:read
- الإجابة: 200 `ProjectDescriptionVersion`

`GET /projects/{project_id}/analytics` مجاميع عناصر العمل في المشروع.
- يلزم: work:read
- المعاملات: `cycle_id?: uuid, date_filter?: string, module_id?: uuid, project_ids?: string`
  - `cycle_id`: عناصر العمل في هذه الدورة فقط.
  - `date_filter`: الفترة، مثل `yesterday` أو `last_7_days` أو `last_30_days`.
  - `module_id`: عناصر العمل في هذه الوحدة فقط.
  - `project_ids`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
- الإجابة: 200 `{backlog_work_items: {count: int}, completed_work_items: {count: int}, started_work_items: {count: int}, total_work_items: {count: int}, un_started_work_items: {count: int}}`

`GET /projects/{project_id}/analytics/stats` أرقام كل شخص في المشروع لعرضها في جدول.
- يلزم: work:read
- عنصر العمل المسند إلى عدة أشخاص يُحسب لكل منهم، و`assignee_id: null` عمل بلا شخص.
- المعاملات: `cycle_id?: uuid, date_filter?: string, module_id?: uuid, project_ids?: string, type?: "work-items", limit?, cursor?`
  - `cycle_id`: عناصر العمل في هذه الدورة فقط.
  - `date_filter`: الفترة، مثل `yesterday` أو `last_7_days` أو `last_30_days`.
  - `module_id`: عناصر العمل في هذه الوحدة فقط.
  - `project_ids`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
  - `type`: أي أرقام.
- الإجابة: 200 `Page<{assignee_id: uuid|null, avatar_url: string|null, backlog_work_items: int, cancelled_work_items: int, completed_work_items: int, display_name: string|null, started_work_items: int, un_started_work_items: int}>`

`GET /projects/{project_id}/analytics/charts` نقاط مخطط عن المشروع.
- يلزم: work:read
- يلزم إرسال `type`. ومع `cycle_id` أو `module_id` يضيق النطاق ويكون العد باليوم.
- المعاملات: `cycle_id?: uuid, date_filter?: string, group_by?: "STATES"|"STATE_GROUPS"|"LABELS"|"ASSIGNEES"|"ESTIMATE_POINTS"|"CYCLES"|"MODULES"|"PRIORITY"|"START_DATE"|"TARGET_DATE"|"CREATED_AT"|"COMPLETED_AT"|"CREATED_BY", module_id?: uuid, project_ids?: string, type?: "work-items"|"custom-work-items", x_axis?: "STATES"|"STATE_GROUPS"|"LABELS"|"ASSIGNEES"|"ESTIMATE_POINTS"|"CYCLES"|"MODULES"|"PRIORITY"|"START_DATE"|"TARGET_DATE"|"CREATED_AT"|"COMPLETED_AT"|"CREATED_BY"`
  - `cycle_id`: عناصر العمل في هذه الدورة فقط.
  - `date_filter`: الفترة، مثل `yesterday` أو `last_7_days` أو `last_30_days`.
  - `group_by`: مع النوع `custom-work-items`، كيف تُقسم كل نقطة.
  - `module_id`: عناصر العمل في هذه الوحدة فقط.
  - `project_ids`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
  - `type`: أي أرقام.
  - `x_axis`: مع النوع `custom-work-items`، ما تمثله نقاط المخطط.
- الإجابة: 200 `{data: Data[], schema: object}`

`GET /projects/{project_id}/work-items/{work_item_id}/history` قائمة التعليقات والتغييرات على عنصر العمل، من الأقدم إلى الأحدث.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `activity_type?: "issue-property"|"issue-comment", created_at__gt?: datetime, limit?, cursor?`
  - `activity_type`: التغييرات فقط أو التعليقات فقط.
  - `created_at__gt`: ما أُنشئ بعد هذه اللحظة فقط.
- الإجابة: 200 `Page<{access?: string, actor: uuid, actor_detail: ActorDetail, attachments: any[], comment?: string|null, comment_html?: string, comment_reactions?: Reaction[], created_at: datetime, created_by: uuid|null, description?: uuid, edited_at?: datetime|null, epoch?: number, external_id?: string|null, external_source?: string|null, field?: string|null, id: uuid, issue: uuid, issue_comment?: any, issue_detail: WorkItemDetail, new_identifier?: uuid|null, new_value?: string|null, old_identifier?: uuid|null, old_value?: string|null, parent?: uuid|null, project: uuid, project_detail: ProjectDetail, source_data?: any, updated_at: datetime, updated_by: uuid|null, verb?: string}>`

`GET /projects/{project_id}/work-items/{work_item_id}/meta` رقم عنصر العمل ومعرّف مشروعه.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{project_identifier: string, sequence_id: int}`

`POST /projects/{project_id}/work-items/{work_item_id}/comments` إضافة تعليق إلى عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{comment_html?: string, external_source?: string|null, external_id?: string|null}`
- مثال: `{"comment_html": "<p>Ordered.</p>"}`
- الإجابة: 201 `Comment`

`PATCH /projects/{project_id}/work-items/{work_item_id}/comments/{comment_id}` تعديل تعليق على عنصر عمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{comment_html?: string, external_source?: string|null, external_id?: string|null}`
- الإجابة: 200 `Comment`

`DELETE /projects/{project_id}/work-items/{work_item_id}/comments/{comment_id}` حذف تعليق من عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`GET /projects/{project_id}/work-items/{work_item_id}/links` قائمة روابط عنصر العمل.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `search?: string, limit?, cursor?`
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<Link>`

`POST /projects/{project_id}/work-items/{work_item_id}/links` إضافة رابط إلى عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- لا يُقبل `url` نفسه مرتين في عنصر عمل واحد.
- المحتوى: `{title?: string|null, url: string}`
- مثال: `{"url": "https://example.com/offer", "title": "The offer"}`
- الإجابة: 201 `Link`

`PATCH /projects/{project_id}/work-items/{work_item_id}/links/{link_id}` تعديل رابط في عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{title?: string|null, url?: string}`
- الإجابة: 200 `Link`

`DELETE /projects/{project_id}/work-items/{work_item_id}/links/{link_id}` حذف رابط من عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`GET /projects/{project_id}/work-items/{work_item_id}/relations` قائمة ما يعيقه عنصر العمل أو يعيقه هو أو يكرره أو يرتبط به.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- في الإجابة قائمة لكل نوع. وفي `blocked_by` ما ينتظره هذا العنصر.
- الإجابة: 200 `{blocked_by: ProjectRelatedWorkItem[], blocking: ProjectRelatedWorkItem[], duplicate: ProjectRelatedWorkItem[], finish_after: ProjectRelatedWorkItem[], finish_before: ProjectRelatedWorkItem[], relates_to: ProjectRelatedWorkItem[], start_after: ProjectRelatedWorkItem[], start_before: ProjectRelatedWorkItem[]}`

`POST /projects/{project_id}/work-items/{work_item_id}/relations` ربط عنصر العمل بعناصر أخرى، مثلًا على أنها تعيقه.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- تُفهم `relation_type` من جهة العنصر الموجود في العنوان: `blocked_by` تعني أنه ينتظر ما في `issues`. ويمكن أن تكون في مشاريع أخرى. إذا كانت بين العنصرين علاقة في هذا الاتجاه فتُتجاوز الجديدة دون خطأ، ولو اختلف نوعها.
- المحتوى: `{relation_type: "blocking"|"blocked_by"|"relates_to"|"duplicate"|"start_before"|"start_after"|"finish_before"|"finish_after"|"implements"|"implemented_by", issues: uuid[]}`
- مثال: `{"relation_type": "blocked_by", "issues": ["<ID>"]}`
- الإجابة: 201 `Page<RelatedWorkItem>`

`POST /projects/{project_id}/work-items/{work_item_id}/relations/remove` إزالة العلاقة بين عنصري عمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- قيمة `related_issue` معرّف عنصر العمل الآخر، وليس معرّف العلاقة.
- المحتوى: `{related_issue: uuid}`
- الإجابة: 204

`GET /projects/{project_id}/work-items/{work_item_id}/sub-items` قائمة عناصر العمل الفرعية تحت عنصر العمل.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- كلها في `sub_issues` من دون صفحات، ومعرّفاتها حسب مجموعة الحالة في `state_distribution`. والعناصر الفرعية في مشاريع أخرى غير موجودة.
- المعاملات: `order_by?: string`
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر.
- الإجابة: 200 `{state_distribution: {started?: uuid[], unstarted?: uuid[]}, sub_issues: {archived_at: date|null, assignee_ids: uuid[], attachment_count: int, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, cycle_id: uuid|null, estimate_point: uuid|null, id: uuid, label_ids: uuid[], link_count: int, module_ids: uuid[], name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_group: string, state_id: uuid, sub_issues_count: int, target_date: date|null, updated_at: datetime, updated_by: uuid|null}[]}`

`POST /projects/{project_id}/work-items/{work_item_id}/sub-items` وضع عناصر عمل موجودة تحت عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- تُضاف إلى الموجود، ويُنقل كل عنصر من عنصره الأصل السابق. معرّفات المشاريع الأخرى تُتجاوز دون خطأ. ولإخراج عنصر يُستخدم `PATCH` عليه مع `parent_id: null`.
- المحتوى: `{sub_issue_ids: uuid[]}`
- مثال: `{"sub_issue_ids": ["<ID>"]}`
- الإجابة: 200 `{state_distribution: {unstarted?: uuid[]}, sub_issues: {archived_at: date|null, completed_at: datetime|null, created_at: datetime, created_by: uuid|null, estimate_point: uuid|null, id: uuid, name: string, parent_id: uuid|null, priority: string, project_id: uuid, sequence_id: int, sort_order: number, start_date: date|null, state_id: uuid, target_date: date|null, updated_at: datetime, updated_by: uuid|null}[]}`

`POST /projects/{project_id}/work-items/{work_item_id}/modules` إضافة عنصر العمل إلى وحدات وإزالته من أخرى.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- `modules` للإضافة فقط، وما يُزال يكون في `removed_modules`. والوحدات غير المذكورة تبقى.
- المحتوى: `{modules?: uuid[], removed_modules?: uuid[]}`
- الإجابة: 201 `{message: string|null}`

`GET /projects/{project_id}/work-items/{work_item_id}/reactions` قائمة التفاعلات مع عنصر العمل.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `search?: string, limit?, cursor?`
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<ProjectReaction>`

`POST /projects/{project_id}/work-items/{work_item_id}/reactions` إضافة تفاعلك مع عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- قيمة `reaction` هي الرمز التعبيري كرقم عشري، مثل `128077` للإبهام المرفوع، مع `-` بين عدة أرقام. ولا يُقبل التفاعل نفسه مرتين.
- المحتوى: `{reaction: string, created_by?: uuid|null, updated_by?: uuid|null}`
- مثال: `{"reaction": "128077"}`
- الإجابة: 201 `ProjectReaction`

`DELETE /projects/{project_id}/work-items/{work_item_id}/reactions/{reaction_code}` إزالة تفاعلك مع عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`GET /projects/{project_id}/work-items/{work_item_id}/subscribe` معرفة إن كنت تتابع عنصر العمل.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{subscribed: boolean}`

`POST /projects/{project_id}/work-items/{work_item_id}/subscribe` متابعة عنصر العمل لتلقي إشعاراته.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة `400` إذا كانت المتابعة قائمة بالفعل.
- الإجابة: 201 `{created_at: datetime, created_by: uuid|null, id: uuid, issue: uuid, project: uuid, subscriber: uuid, updated_at: datetime, updated_by: uuid|null}`

`DELETE /projects/{project_id}/work-items/{work_item_id}/subscribe` إلغاء متابعة عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة `404` إذا لم تكن هناك متابعة.
- الإجابة: 204

`GET /tree` شجرة الأقسام والمجلدات والمشاريع والقوائم وأنواع الطلبات المتاحة لك.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- ما لا ينتمي إلى قسم موجود في `projects`، ومنه المجلدات. المشاريع المؤرشفة غير موجودة، ولا تظهر أنواع الطلبات إلا مع رمز لمجال `requests` غير محدود بأماكن.
- الإجابة: 200 `{can: string[], departments: {can: string[], children: {can: string[], category?: string, children?: {can: string[], category?: string, code?: string, id: uuid, kind: string, label: string, logo_props: object}[], code?: string, id: uuid, kind: string, label: string, logo_props?: object}[], code: string, id: uuid, label: string, requests: {open: int}|null}[], projects: {can: string[], children?: {can: string[], id: uuid, kind: string, label: string, logo_props: object}[], code?: string, id: uuid, kind: string, label: string, logo_props?: object}[]}`

`GET /views` قائمة طرق العرض المحفوظة المتاحة لك، في المشاريع وفي المؤسسة كلها.
- يلزم: work:read
- قيمة `project_id` هي `null` لطريقة عرض في المؤسسة كلها.
- المعاملات: `project?: uuid, q?: string, tab?: "all"|"mine"|"shared"|"favorites", limit?, cursor?`
  - `project`: هذا المشروع فقط.
  - `q`: كلمات موجودة في الاسم.
  - `tab`: أي منها.
- الإجابة: 200 `Page<{id: uuid, is_favorite: boolean, is_mine: boolean, layout: string, name: string, name_ar: string, project_id: uuid|null, projects: {id: uuid, label: string}[]}>`

`POST /timeline` قراءة ما تنتظره عناصر العمل من بعضها، أو تعديله ونقل تواريخها، حسب `action`.
- يلزم: work:write
- مع `read` حتى 1,000 معرّف في `ids`، وفي الإجابة `edges` و`writable` و`milestones`. ومع `link` و`unlink`: ‏`from` و`to` و`type` (`FS` أو `SS` أو `FF` أو `SF`) و`delay` بالأيام. ومع `preview` و`move`: ‏`id` و`start_date` و`target_date`، وفي `previous` التاريخان كما هما الآن، وإلا فالإجابة `409` مع `stale`. ولنقل عناصر العمل التالية أيضًا يُرسل `cascade` من المعاينة مع `move`. والرمز الذي للقراءة فقط يستخدم `GET /projects/{project_id}/work-items/{work_item_id}/relations`.
- المحتوى: `{action: "read"|"link"|"unlink"|"preview"|"move", ids?: uuid[], from?: uuid, to?: uuid, type?: "FS"|"SS"|"FF"|"SF", delay?: int, id?: uuid, start_date?: date|null, target_date?: date|null, previous?: {start_date: date|null, target_date: date|null}, cascade?: string}`
- مثال: `{"action": "move", "id": "<ID>", "start_date": "2026-05-18", "target_date": "2026-05-31", "previous": {"start_date": "2026-05-11", "target_date": "2026-05-24"}}`
- الإجابة: 200 `{cascade?: string|null, changes?: {id: uuid, name: string, start_date: date|null, target_date: date|null}[], edge?: {delay: int, from: uuid, to: uuid, type: string}, edges?: {delay: int, from: uuid, to: uuid, type: string}[], visible?: uuid[], writable?: uuid[]}`

`POST /folders` إنشاء مجلد في أعلى الشجرة، خارج الأقسام.
- يلزم: work:write
- يُرسل `{"name": {"en": "...", "ar": "..."}}`، وتكفي لغة واحدة. إذا كان الاسم مستخدمًا بجانبه فالإجابة `409` مع `name_taken`.
- المحتوى: `{name: {en?: string, ar?: string}}`
- مثال: `{"name": {"en": "Campaigns", "ar": "الحملات"}}`
- الإجابة: 201 `{id: uuid, name: {ar: string, en: string, label: string}}`

`GET /folders/{folder_id}` اسما المجلد باللغتين.
- يلزم: work:read
- الإجابة: 200 `{id: uuid, name: {ar: string, en: string, label: string}}`

`PATCH /folders/{folder_id}` تعديل اسمي المجلد.
- يلزم: work:write
- يلزم إرسال اللغتين في `name`: اللغة المتروكة تصبح فارغة.
- المحتوى: `{name: {en?: string, ar?: string}}`
- الإجابة: 200 `{id: uuid, name: {ar: string, en: string, label: string}}`

`DELETE /folders/{folder_id}` حذف مجلد.
- يلزم: work:write
- لا يمكن حذف إلا مجلد فارغ، وإلا فالإجابة `409` مع `folder_not_empty`. وقد يكون فيه ما لا يظهر لك.
- الإجابة: 204

`POST /departments/{department_id}/folders` إنشاء مجلد في قسم.
- يلزم: work:write
- يُرسل `{"name": {"en": "...", "ar": "..."}}`، وتكفي لغة واحدة. إذا كان الاسم مستخدمًا بجانبه فالإجابة `409` مع `name_taken`.
- المحتوى: `{name: {en?: string, ar?: string}}`
- الإجابة: 201 `{id: uuid, name: {ar: string, en: string, label: string}}`

`PUT /projects/{project_id}/kind` تحويل قائمة إلى مشروع، أو مشروع إلى قائمة.
- يلزم: work:write
- قيمة `kind` هي `project` أو `list`. المشروع الذي فيه دورات أو وحدات، ولو مؤرشفة، لا يصبح قائمة: `409` مع `has_cycles_or_modules`.
- المحتوى: `{kind: "project"|"list"}`
- الإجابة: 200 `{kind: string}`

`PUT /projects/{project_id}/health` تحديد وضع المشروع مع ملاحظة.
- يلزم: work:write
- قيمة `status` هي `on_track` أو `at_risk` أو `late`، مع سبب في `reason` لا يزيد على 500 حرف. و`null` يلغيها، فتعود الحالة المقترحة.
- المحتوى: `{status: "on_track"|"at_risk"|"late"|null, reason?: string}`
- مثال: `{"status": "at_risk", "reason": "The pictures are late."}`
- الإجابة: 200 `ProjectRow`

`GET /projects/{project_id}/status-set` مجموعة الحالات التي يستخدمها المشروع.
- يلزم: work:read
- الإجابة: 200 `{can: string[], set: StatusSet}`

`PUT /projects/{project_id}/status-set` إعطاء المشروع مجموعة حالات أخرى ونقل عناصر عمله إليها.
- يلزم: work:write
- يُرسل `set` و`token` من المعاينة و`map` من كل معرّف قديم إلى جديد. ومع `409` و`preview_changed` تأتي معاينة جديدة. وبعد ذلك تصبح لكل حالات المشروع معرّفات جديدة.
- المحتوى: `{set: uuid, token: string, map: {[key]: uuid}}`
- الإجابة: 200 `{can: string[], set: StatusSet}`

`GET /projects/{project_id}/status-set/preview` عرض ما ستغيّره مجموعة حالات أخرى في المشروع.
- يلزم: work:read
- في الإجابة `token` و`map` لإجراء التغيير. وحيث تكون `to` هي `null` يلزم اختيار الحالة الجديدة.
- المعاملات: `set: uuid`
  - `set`: مجموعة الحالات المطلوب النظر فيها.
- الإجابة: 200 `{map: {from: {group: string, id: uuid, label: string}, items: int, to: {group: string, id: uuid, label: string}|null}[], token: string}`

`GET /projects/{project_id}/task-types` قائمة أنواع عناصر العمل في المشروع.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الأنواع الموقوفة موجودة أيضًا مع `is_active: false`. أما «مهمة» العادية فغير موجودة: نوع هذه العناصر `null`.
- المعاملات: `template?: "1", limit?, cursor?`
  - `template`: مع `1` الأنواع التي يمكن لقالب لهذا المشروع استخدامها.
- الإجابة: 200 `Page<TaskType> & {can_manage: boolean}`

`POST /projects/{project_id}/task-types` إنشاء نوع لعناصر العمل في المشروع.
- يلزم: work:write
- يلزم إرسال `name_en` و`name_ar` و`is_milestone`، ويمكن أن يكون أحد الاسمين نصًا فارغًا. ويكون `color` مثل `#3366FF`.
- المحتوى: `{name_en: string, name_ar: string, is_milestone: boolean, color?: string, is_active?: boolean}`
- مثال: `{"name_en": "Order", "name_ar": "طلب شراء", "is_milestone": false, "color": "#3366FF"}`
- الإجابة: 201 `TaskType`

`PUT /projects/{project_id}/task-types` تغيير ترتيب عرض الأنواع في المشروع.
- يلزم: work:write
- في `order` معرّفات كل أنواع المشروع، ومنها الموقوفة. وإلا فالإجابة `409` مع `order_changed`.
- المحتوى: `{order: uuid[]}`
- الإجابة: 200 `Page<TaskType> & {can_manage: boolean}`

`PUT /projects/{project_id}/task-types/{task_type_id}` تعديل نوع من أنواع عناصر العمل.
- يلزم: work:write
- يلزم دائمًا إرسال `name_en` و`name_ar` و`is_milestone`. ويبقى `color` و`is_active` عند تركهما. لا يُحذف النوع بل يوقف مع `is_active: false`.
- المحتوى: `{name_en: string, name_ar: string, is_milestone: boolean, color?: string, is_active?: boolean}`
- الإجابة: 200 `TaskType`

`GET /projects/{project_id}/work-items/{work_item_id}/task-type` نوع عنصر العمل.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{applicable: boolean, can_edit: boolean, type_id: uuid|null}`

`PUT /projects/{project_id}/work-items/{work_item_id}/task-type` تغيير نوع عنصر العمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- `type_id: null` هي المهمة العادية. لا يمكن إعطاء نوع موقوف، وليس للاجتماع نوع.
- المحتوى: `{type_id: uuid|null}`
- الإجابة: 200 `{applicable: boolean, can_edit: boolean, type_id: uuid|null}`

`GET /projects/overview` قائمة المشاريع المتاحة لك مع وضعها وتقدمها وتواريخها وميزانيتها.
- يلزم: work:read
- القوائم والمشاريع المؤرشفة غير موجودة هنا. لا يظهر `money` إلا مع رمز لمجال `time`، ولا `clients` إلا مع مجال `clients`. عناصر العمل الملغاة لا تُحسب في `done` ولا في `total`. وطرق العرض المحفوظة لك في `views`.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<ProjectRow> & {views: {id: uuid, name: string, query: string}[]}`

`POST /projects/overview/export` نظرة عامة على المشاريع في ملف لبرامج الجداول.
- يلزم: work:read
- في `projects` المعرّفات بترتيب الصفوف، حتى 5,000. وقيمة `format` هي `xlsx` (عند تركها) أو `csv`. والإجابة هي الملف نفسه.
- المحتوى: `{projects: uuid[], format?: "xlsx"|"csv"}`
- الإجابة: 200 text/csv

`POST /projects/overview/views` حفظ عوامل تصفية وترتيب للنظرة العامة على المشاريع باسم، لك وحدك.
- يلزم: work:write
- `query` هو ما يأتي بعد `?` في عنوان الصفحة، مثل `health=late,at_risk&sort=-ends`. الحد 30 طريقة عرض، لكل منها اسم مختلف.
- المحتوى: `{name: string, query?: string}`
- الإجابة: 201 `{id: uuid, name: string, query: string}`

`DELETE /projects/overview/views/{view_id}` حذف طريقة عرض محفوظة من النظرة العامة على المشاريع.
- يلزم: work:write
- الإجابة: 204

`POST /work-items/values/read` قيم الحقول المخصصة لعدة عناصر عمل.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- قيم الأنواع `relation` و`department` و`file` تعود كائنات فيها `id` و`name`. عنصر العمل المرتبط غير المتاح لك هو `{"private": true}`، والصيغة التي فشلت فيها `error` و`message`.
- المحتوى: `{ids: uuid[]}`
- مثال: `{"ids": ["<ID>"]}`
- الإجابة: 200 `{values: object}`

`PUT /work-items/{work_item_id}/values` تعديل قيم الحقول المخصصة في عنصر عمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- تُحفظ كل القيم أو لا شيء: `invalid_answers` يوضح الخطأ في كل حقل. لا يمكن إفراغ حقل فيه `required`. وتُستبدل قوائم الوسوم والأشخاص والملفات كاملة.
- المحتوى: `object`
- مثال: `{"<ID of the field>": "PO-2041"}`
- الإجابة: 200 `{values: object}`

`POST /work-items/effort/read` الجهد المقدّر لعدة عناصر عمل.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- حتى 500 معرّف في `ids`. ‏`estimate` و`logged` بالدقائق، مع أن عامل التصفية `effort` بالساعات.
- المحتوى: `{ids: uuid[]}`
- الإجابة: 200 `{items: {[key]: {estimate: int|null, logged: int}}, minutes_a_day: int}`

`PUT /work-items/{work_item_id}/effort` تعديل الجهد المقدّر لعنصر عمل.
- يلزم: work:write; يعمل أيضًا مع الرموز المقيّدة
- قيمة `minutes` من 1 إلى 600,000، و`null` يزيل الجهد. وهذا غير `estimate_point` في مقياس التقدير.
- المحتوى: `{minutes: int|null}`
- مثال: `{"minutes": 90}`
- الإجابة: 200 `{estimate: int|null, logged: int}`

`GET /work-items/team-options` قائمة الفرق التي يمكن إسناد عناصر العمل إليها.
- يلزم: work:read
- يُرسل إما `project` أو `type`، وليس كلاهما.
- المعاملات: `project?: uuid, type?: uuid, limit?, cursor?`
  - `project`: مشروع عنصر العمل. إما هذا أو `type`.
  - `type`: نوع الطلب. إما هذا أو `project`.
- الإجابة: 200 `Page<{department: any, id: uuid, label: string}>`

`GET /work-items/{work_item_id}/team` الفريق المسند إليه عنصر العمل، وكل الأشخاص المسند إليهم.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}|null}`

`PUT /work-items/{work_item_id}/team` إسناد عنصر العمل إلى فريق، أو إلغاء إسناده.
- يلزم: work:write
- قيمة `team` معرّف من `GET /work-items/team-options`، أو `null` لإزالته. ويبقى الأشخاص المسند إليهم كما هم.
- المحتوى: `{team: uuid|null}`
- مثال: `{"team": "<ID>"}`
- الإجابة: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}|null}`

`POST /work-items/{work_item_id}/team/join` الانضمام إلى من أُسند إليهم عنصر العمل.
- يلزم: work:write
- يلزم أن يكون عنصر العمل مسندًا إلى أحد، وإلا فالإجابة `409` مع `assignment_changed`. وإذا كان مسندًا إلى فريق تلزم العضوية فيه.
- الإجابة: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}|null}`

`POST /work-items/{work_item_id}/team/leave` إزالتك ممن أُسند إليهم عنصر العمل.
- يلزم: work:write
- الإجابة: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}}`

`POST /work-items/{work_item_id}/team/take` إسناد عنصر عمل إليك إذا لم يكن مسندًا إلى أحد بعد.
- يلزم: work:write
- إذا أصبح مسندًا إلى أحد فالإجابة `409` مع `already_taken`. وإذا كان مسندًا إلى فريق تلزم العضوية فيه.
- الإجابة: 200 `{assignees: {display_name: string, id: uuid}[], can: string[], team: {id: uuid, label: string}|null}`

`GET /fields` قائمة الحقول المخصصة في مكان ما، مع أنواعها وخياراتها.
- يلزم: work:read
- يعرض المشروع حقول المؤسسة أيضًا. ويلزم للقسم رمز لمجال `requests` كذلك. والخيارات التي فيها `archived: true` لم يعد اختيارها ممكنًا.
- المعاملات: `manage?: "1", place: string, limit?, cursor?`
  - `manage`: مع `1` الحقول التي يمكنك تغييرها هناك.
  - `place`: المكان بصيغة JSON: ‏`{"organization": true}` أو `{"department": "<ID>"}` أو `{"folder": "<ID>"}` أو `{"project": "<ID>"}` أو `{"type": "<ID>"}`.
- الإجابة: 200 `Page<Field> & {can_manage: {here: boolean, organization: boolean}}`

`GET /labels` قائمة الوسوم المشتركة بين عدة مشاريع.
- يلزم: work:read
- هذه المعرّفات لا تصلح في `label_ids`: لكل مشروع نسخته في `GET /projects/{project_id}/labels`.
- المعاملات: `place: string, limit?, cursor?`
  - `place`: المكان بصيغة JSON: ‏`{"organization": true}` أو `{"department": "<ID>"}` أو `{"folder": "<ID>"}` أو `{"project": "<ID>"}` أو `{"type": "<ID>"}`.
- الإجابة: 200 `Page<Label2>`

`GET /status-sets` قائمة مجموعات الحالات التي يمكن للمشاريع استخدامها.
- يلزم: work:read
- معرّفات الحالات هنا ليست `state_id` لعناصر العمل: لكل مشروع معرّفاته في `GET /projects/{project_id}/states`.
- المعاملات: `place: string, limit?, cursor?`
  - `place`: المكان بصيغة JSON: ‏`{"organization": true}` أو `{"department": "<ID>"}` أو `{"folder": "<ID>"}` أو `{"project": "<ID>"}` أو `{"type": "<ID>"}`.
- الإجابة: 200 `Page<StatusSet>`

`GET /service-accounts/names` أسماء وصور حسابات الخدمة التي يظهر لك عملها.
- يلزم: work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{avatar_url: string|null, display_name: string, id: uuid}>`

`POST /formulas/check` التحقق من صحة صيغة ومعرفة نوع نتيجتها.
- يلزم: work:read
- تُرسل الصيغة في `source` والمكان في `scope`، مثل `{"project": "<ID>"}`. والصيغة الخاطئة إجابتها `200` أيضًا، مع `ok: false` و`errors`.
- المحتوى: `{source: string, scope: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}, field_id?: uuid|null, sample_item?: uuid|null}`
- الإجابة: 200 `{errors: {code: string, from: int, message: string|null, to: int}[], ok: boolean, result_type: string|null, sample_result: any}`

`GET /formulas/functions` قائمة الدوال المتاحة في الصيغ.
- يلزم: work:read
- الإجابة: 200 `{built_ins: {key: string, name: string, type: string}[], functions: {example: string, help: string, name: string, signature: string}[]}`

`GET /me/team-work` قائمة عناصر العمل والطلبات المفتوحة المسندة إلى فرقك، ومنها ما يعمل عليه أحد بالفعل.
- يلزم: work:read + requests:read
- الإجابة: 200 `{teams: {items: {assignees: {display_name: string, id: uuid}[], can: string[], due: date|null, id: uuid, kind: string, name: string, place: {id: uuid, kind: string, label: string}, ref: string, status: {group: string, label: string}, target: {due_at: null, minutes: null, state: string}|null}[], team: {id: uuid, label: string}}[]}`

### المستندات

`GET /projects/{project_id}/docs` قائمة مستندات المشروع.
- يلزم: docs:read; يعمل أيضًا مع الرموز المقيّدة
- المستندات المؤرشفة موجودة أيضًا، وفيها `archived_at`.
- المعاملات: `order_by?: string, search?: string, limit?, cursor?`
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر.
  - `search`: كلمات موجودة في العنوان.
- الإجابة: 200 `Page<{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, id: uuid, is_favorite: boolean, is_locked: boolean, label_ids: uuid[], logo_props: object, name: string, owned_by: uuid, parent: uuid|null, project_ids: uuid[], updated_at: datetime, updated_by: uuid|null}>`

`POST /projects/{project_id}/docs` إنشاء مستند في المشروع.
- يلزم: docs:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{name?: string, access?: 0|1, color?: string, labels?: uuid[], logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}, description_html?: string}`
- مثال: `{"name": "Handbook", "description_html": "<h2>Welcome</h2>"}`
- الإجابة: 201 `{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, is_favorite: boolean, is_locked: boolean, label_ids: uuid[], logo_props: object, name: string, owned_by: uuid, parent: uuid|null, project_ids: uuid[], updated_at: datetime, updated_by: uuid|null}`

`GET /projects/{project_id}/docs/{doc_id}` مستند واحد مع نصه بصيغة HTML.
- يلزم: docs:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `track_visit?: "true"|"false"`
  - `track_visit`: مع `false` لا يظهر المستند بين ما فُتح أخيرًا.
- الإجابة: 200 `{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, is_favorite: boolean, is_locked: boolean, issue_ids: uuid[], label_ids: uuid[], logo_props: object, name: string, owned_by: uuid, parent: uuid|null, project_ids: uuid[], updated_at: datetime, updated_by: uuid|null}`

`PATCH /projects/{project_id}/docs/{doc_id}` تعديل عنوان المستند أو وسومه أو من يصل إليه.
- يلزم: docs:write
- يُعدّل النص بـ `PATCH /projects/{project_id}/docs/{doc_id}/content` وليس هنا. و`labels` يستبدل كل الوسوم. وما دام المستند مفتوحًا لدى أحدهم يُرفض `name` الجديد بـ `409` مع `doc_is_open`.
- المحتوى: `{name?: string, access?: 0|1, color?: string, labels?: uuid[], logo_props?: {in_use: "icon"|"emoji", icon?: {name: string, color?: string}, emoji?: {value: string}}}`
- الإجابة: 200 `{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, is_locked: boolean, logo_props: object, name: string, owned_by: uuid, parent: uuid|null, updated_at: datetime, updated_by: uuid|null}`

`DELETE /projects/{project_id}/docs/{doc_id}` حذف مستند موجود في الأرشيف.
- يلزم: docs:write
- تلزم أرشفة المستند أولًا، وإلا فالإجابة `400`.
- الإجابة: 204

`PATCH /projects/{project_id}/docs/{doc_id}/content` استبدال نص المستند.
- يلزم: docs:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{description_html: string}`
- مثال: `{"description_html": "<h2>Welcome</h2><p>Start here.</p>"}`
- الإجابة: 200 `{message: string|null}`

`POST /projects/{project_id}/docs/{doc_id}/access` جعل المستند خاصًا أو متاحًا للمشروع.
- يلزم: docs:write
- قيمة `access` هي 0 للمتاح في المشروع و1 للخاص. ولا يغيّرها إلا المالك، وتنهي المشاركة مع أشخاص محددين.
- المحتوى: `{access: 0|1}`
- الإجابة: 204

`POST /projects/{project_id}/docs/{doc_id}/archive` أرشفة المستند مع المستندات المتداخلة تحته.
- يلزم: docs:write
- الإجابة: 200 `{archived_at: datetime|null}`

`DELETE /projects/{project_id}/docs/{doc_id}/archive` إعادة المستند من الأرشيف.
- يلزم: docs:write
- الإجابة: 204

`POST /projects/{project_id}/docs/{doc_id}/duplicate` إنشاء نسخة من المستند.
- يلزم: docs:write
- الإجابة: 201 `{access: int, archived_at: date|null, color: string, created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, is_locked: boolean, logo_props: object, name: string, owned_by: uuid, parent: uuid|null, project_ids: uuid[], updated_at: datetime, updated_by: uuid|null}`

`POST /projects/{project_id}/docs/{doc_id}/lock` قفل المستند حتى لا يغيّره أحد.
- يلزم: docs:write
- الإجابة: 204

`DELETE /projects/{project_id}/docs/{doc_id}/lock` إلغاء قفل المستند.
- يلزم: docs:write
- الإجابة: 204

`GET /projects/{project_id}/docs/{doc_id}/versions` قائمة آخر 20 إصدارًا محفوظًا من المستند، الأحدث أولًا، ومعها الإصدار الحالي.
- يلزم: docs:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{created_at: datetime, created_by: uuid|null, id: uuid, last_saved_at: datetime, owned_by: uuid, page: uuid, updated_at: datetime, updated_by: uuid|null}>`

`GET /projects/{project_id}/docs/{doc_id}/versions/{version_id}` إصدار سابق واحد من المستند مع نصه.
- يلزم: docs:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{created_at: datetime, created_by: uuid|null, description_html: string|null, id: uuid, last_saved_at: datetime, owned_by: uuid, page: uuid, updated_at: datetime, updated_by: uuid|null}`

`GET /docs` قائمة المستندات المتاحة لك في كل المشاريع، الأحدث تعديلًا أولًا.
- يلزم: docs:read; يعمل أيضًا مع الرموز المقيّدة
- المستندات المؤرشفة غير موجودة.
- المعاملات: `project?: uuid, q?: string, tab?: "all"|"mine"|"shared"|"favorites", limit?, cursor?`
  - `project`: هذا المشروع فقط.
  - `q`: كلمات موجودة في الاسم.
  - `tab`: أي منها.
- الإجابة: 200 `Page<{has_audience: boolean, id: uuid, is_favorite: boolean, is_mine: boolean, is_private: boolean, name: string, owner_label: string, project: {id: uuid, identifier: string, label: string}, updated_at: datetime}>`

`GET /docs/{doc_id}/sharing` من تمت مشاركة المستند معهم.
- يلزم: docs:read
- تكون `audience` فارغة ما لم يكن المستند لك.
- المعاملات: `project?: uuid`
  - `project`: المشروع الذي يُفتح منه المستند، إذا كان في عدة مشاريع.
- الإجابة: 200 `{audience: {kind: string, id: uuid, label: string}[], can_share: boolean, sharing: string}`

`PUT /docs/{doc_id}/sharing` تعديل من تتم مشاركة المستند معهم.
- يلزم: docs:write
- للمالك وحده. و`audience` يستبدل القائمة كلها ولا يُرسل إلا مع `sharing: "audience"`.
- المعاملات: `project?: uuid`
  - `project`: المشروع الذي يُفتح منه المستند، إذا كان في عدة مشاريع.
- المحتوى: `{sharing: "private"|"project"|"audience", audience?: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[]}`
- مثال: `{"sharing": "audience", "audience": [{"kind": "team", "id": "<ID>"}]}`
- الإجابة: 200 `{audience: {id: uuid, kind: string, label: string}[], can_share: boolean, sharing: string}`

### الطلبات

`POST /requests` إنشاء مسودة طلب من نوع معيّن، ثم تُرسل بـ `submit`.
- يلزم: requests:write
- المحتوى: `{title?: string, answers?: object, requester?: uuid, type: uuid}`
- مثال: `{"type": "<ID>", "title": "Laptop for a new colleague", "answers": {"<field_id of a text>": "For Omar, from June", "<field_id of a dropdown>": "<ID of the option>"}}`
- الإجابة: 201 `{id: uuid, number: string, status: {label: string, standard: string}}`

`GET /requests/{ref}` طلب واحد حسب معرّفه أو رقمه، مثل IT-142، مع إجاباته وموافقاته.
- يلزم: requests:read
- الإجابة: 200 `Request`

`PATCH /requests/{ref}` تعديل إجابات طلب ما زال مسودة أو أُعيد إليك للتعديل.
- يلزم: requests:write
- الإجابات التي لا تُرسل تبقى كما هي، وكذلك `title` و`requester`.
- المحتوى: `{title?: string, answers?: object, requester?: uuid}`
- الإجابة: 200 `{id: uuid, number: string, status: {label: string, standard: string}}`

`POST /requests/{ref}/ask-to-delete` طلب موافقة مديري القسم على حذف الطلب نهائيًا.
- يلزم: requests:write
- يلزم أن تكون `ref` هي الرقم، مثل `IT-142`، وليس المعرّف. ويلزم إرسال `reason`. ولا يُحذف شيء حتى يوافق مدير آخر بـ `POST /requests/{request_id}/deletion`.
- المحتوى: `{reason?: string}`
- الإجابة: 204

`GET /requests/{request_id}/activity` قائمة ما جرى على الطلب، من الأقدم إلى الأحدث.
- يلزم: requests:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{also_for?: any[], at: datetime, by: {display_name: string, id: uuid}|null, comment?: string|null, decision?: string, for?: {display_name: string, id: uuid}|null, id: uuid, kind: string, reason?: string, step?: {name: {ar: string, en: string, label: string}, number: int}}>`

`POST /requests/{request_id}/ask-again` إنشاء مسودة جديدة بإجابات طلب مغلق، من دون ملفاته.
- يلزم: requests:write
- عند تكرار الاستدعاء تكون الإجابة هي المسودة الموجودة.
- الإجابة: 201 `{id: uuid, number: string, status: {label: string, standard: string}}`

`POST /requests/{request_id}/assign` إسناد الطلب إلى منفّذ، أو إعادته إلى قائمة القسم.
- يلزم: requests:write
- `resolver` يستبدل كل من يعمل على الطلب، و`null` يعيده إلى قائمة الانتظار.
- المحتوى: `{resolver: uuid|null}`
- مثال: `{"resolver": "<ID>"}`
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/cancel` إلغاء طلب قدّمته.
- يلزم: requests:write
- الإجابة: 200 `{id: uuid, number: string, status: {label: string, standard: string}}`

`GET /requests/{request_id}/comments` قائمة التعليقات المتاحة لك على الطلب.
- يلزم: requests:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<RequestComment>`

`POST /requests/{request_id}/comments` إضافة تعليق إلى الطلب، أو ملاحظة لا يقرؤها إلا القسم.
- يلزم: requests:write
- `body` بصيغة HTML، ويلزم دائمًا إرسال `private`. في `files` معرّفات ملفات أُرسلت من قبل مع `comment: true`. وتعليق صاحب الطلب يعيد الطلب الذي ينتظر رده إلى قيد التنفيذ. وتكون الإشارة إلى شخص بـ `<mention-component entity_name="user_mention" entity_identifier="<ID>"></mention-component>`.
- المحتوى: `{body: string, files?: uuid[], private: boolean}`
- مثال: `{"body": "<p>It arrives on Monday.</p>", "private": false}`
- الإجابة: 201 `RequestComment`

`PATCH /requests/{request_id}/comments/{comment_id}` تعديل تعليقك على الطلب ما دام ذلك ممكنًا.
- يلزم: requests:write
- ممكن خلال 15 دقيقة. و`files` هي القائمة كلها: الملفات المتروكة تُحذف، حتى إذا لم تُرسل `files` أصلًا.
- المحتوى: `{body: string, files?: uuid[]}`
- الإجابة: 200 `RequestComment`

`DELETE /requests/{request_id}/comments/{comment_id}` حذف تعليقك على الطلب ما دام ذلك ممكنًا.
- يلزم: requests:write
- ممكن خلال 15 دقيقة، وبعدها تكون الإجابة `409` مع `too_late`.
- الإجابة: 204

`POST /requests/{request_id}/confirm` تأكيد إنجاز طلبك بعد حلّه، فيُغلق.
- يلزم: requests:write
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/deletion` موافقة مدير القسم على حذف الطلب نهائيًا.
- يلزم: requests:write
- يُحذف الطلب وملفاته وتعليقاته وقراراته فورًا. ولا تصح الموافقة ممن طلب الحذف.
- الإجابة: 204

`DELETE /requests/{request_id}/deletion` الإبقاء على طلب طُلب حذفه.
- يلزم: requests:write
- الإجابة: 204

`POST /requests/{request_id}/give-to-team` إسناد الطلب إلى فريق، أو إلغاء إسناده.
- يلزم: requests:write
- `team: null` يزيل الإسناد إلى الفريق. ويبقى من يعمل على الطلب.
- المحتوى: `{team: uuid|null}`
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/join` الانضمام إلى من ينفّذ الطلب.
- يلزم: requests:write
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/leave` التوقف عن العمل على طلب وتركه للآخرين إن وُجدوا.
- يلزم: requests:write
- الإجابة: 200 `RequestRow`

`GET /requests/{request_id}/mentions` قائمة الأشخاص الذين يمكن الإشارة إليهم في تعليق على الطلب.
- يلزم: requests:read
- 20 شخصًا على الأكثر.
- المعاملات: `private?: boolean, q?: string, limit?, cursor?`
  - `private`: مع `true` من يمكنهم قراءة ملاحظات القسم فقط.
  - `q`: حروف موجودة في الاسم.
- الإجابة: 200 `Page<{display_name: string, id: uuid}>`

`POST /requests/{request_id}/priority` تغيير أولوية الطلب.
- يلزم: requests:write
- المحتوى: `{priority: "urgent"|"high"|"medium"|"low"|"none"}`
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/rating` تقييم حلّ طلبك.
- يلزم: requests:write
- يمكن إرساله مرة أخرى خلال 7 أيام لتغييره.
- المحتوى: `{score: int, comment?: string}`
- مثال: `{"score": 5, "comment": "Fast."}`
- الإجابة: 200 `Request`

`POST /requests/{request_id}/release` التخلي عن طلب لديك. ويعود إلى قائمة الانتظار إذا لم يكن لدى غيرك.
- يلزم: requests:write
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/reopen` إعادة فتح طلبك بعد حلّه.
- يلزم: requests:write
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/resolve` وضع علامة «تم الحل» على الطلب.
- يلزم: requests:write
- يُغلق الطلب تلقائيًا بعد 7 أيام إذا لم يرد صاحبه.
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/resubmit` إرسال الطلب من جديد بعد إعادته إليك للتعديل.
- يلزم: requests:write
- الترويسات: `Idempotency-Key`. أي نص جديد لكل عمل مطلوب. الاستدعاء الثاني بالنص نفسه لا يغيّر شيئًا ويعطي إجابة الأول.
- الإجابة: 200 `{id: uuid, next: {kind: string, step: int, waiting_for: {display_name: string, id: uuid}[]}, number: string, status: {label: string, standard: string}, steps: RequestStep[]}`

`POST /requests/{request_id}/share` إتاحة قراءة الطلب لمسؤولي المؤسسة.
- يلزم: requests:write
- يلزم إرسال `reason`، ويُحفظ في سجل الطلب وفي سجل التدقيق.
- المحتوى: `{reason?: string}`
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/status` تغيير حالة طلب قيد التنفيذ.
- يلزم: requests:write
- قيمة `status` هي `open` أو `in_progress` أو `waiting_for_requester` أو `resolved`. و`id` يحدد حالة من حالات القسم لها المعنى نفسه.
- المحتوى: `{status: "draft"|"waiting_for_approval"|"changes_requested"|"open"|"in_progress"|"waiting_for_requester"|"resolved"|"closed"|"rejected"|"cancelled", id?: uuid}`
- مثال: `{"status": "in_progress"}`
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/submit` إرسال مسودة طلب.
- يلزم: requests:write
- يلزم `Idempotency-Key` مختلف لكل مسودة: المفتاح المستخدم من قبل إجابته الطلب الأول ولا يُرسل شيء.
- الترويسات: `Idempotency-Key`. أي نص جديد لكل عمل مطلوب. الاستدعاء الثاني بالنص نفسه لا يغيّر شيئًا ويعطي إجابة الأول.
- الإجابة: 200 `{id: uuid, next: {department?: {ar: string, en: string, label: string}, kind: string, step?: int, waiting_for?: {display_name: string, id: uuid}[]}, number: string, status: {label: string, standard: string}, steps: RequestStep[]}`

`POST /requests/{request_id}/take` استلام طلب من قائمة القسم.
- يلزم: requests:write
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/unshare` إنهاء إتاحة قراءة الطلب لمسؤولي المؤسسة.
- يلزم: requests:write
- الإجابة: 200 `RequestRow`

`GET /me/requests` قائمة طلباتك وما أرسلته من أجل غيرك، الأحدث أولًا، ومعها مسوداتك.
- يلزم: requests:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<RequestRow>`

`GET /me/to-resolve` قائمة الطلبات التي عليك تنفيذها أو يمكنك استلامها.
- يلزم: requests:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{assignee_ids: uuid[], assignees: {display_name: string, id: uuid}[], attachment_count: int, can: string[], created_at: datetime, created_by: uuid|null, id: uuid, label_ids: uuid[], link_count: int, name: string, priority: string, project_id: uuid, pz: {assignee: {display_name: string, id: uuid}|null, assignees: {display_name: string, id: uuid}[], can_take: boolean, cycle: int, department: {code: string, id: uuid, label: string}, group: string, number: string, requester: {display_name: string, id: uuid}, status: {label: string, phrase: string, standard: string}, step: any, target: {due_at: null, minutes: null, state: string}|null, team: {id: uuid, label: string}|null, type: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, label: string}, waiting_for: {display_name: string, id: uuid}[]}, ref: string, requester: {display_name: string, id: uuid}, sequence_id: int, start_date: date|null, state_id: uuid, status: {label: string, standard: string}, step: any, sub_issues_count: int, target: {due_at: null, minutes: null, state: string}|null, target_date: date|null, team: {id: uuid, label: string}|null, type: {category: string, id: uuid, label: string, logo_props: object}, type_id: uuid, updated_at: datetime}>`

`GET /portal/departments` قائمة الأقسام المتاحة كإجابة عن سؤال عن قسم.
- يلزم: requests:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{id: uuid, label: string}>`

`GET /portal/types` قائمة أنواع الطلبات المتاحة لك للإرسال.
- يلزم: requests:read
- المعاملات: `q?: string, limit?, cursor?`
  - `q`: كلمات موجودة في الاسم.
- الإجابة: 200 `Page<{department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}, types: {for_others: boolean, for_you: boolean, icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, name: {ar: string, en: string, label: string}, steps: int}[]}>`

`GET /portal/types/{type_id}` ما يسأل عنه نوع الطلب، مع أسئلته ومن يوافق عليه.
- يلزم: requests:read
- القسم أو السؤال أو الخطوة مع `only_when` لا يسري إلا عند تحقق الشرط. ويُكتب الشرط بـ `key` سؤال سابق و`key` خياراته، مثل `{"q2__in": "o1"}`، مع الربط بـ `and` و`or` و`not`. و`{"and": []}` متحقق دائمًا، و`{"or": []}` لا يتحقق أبدًا.
- المعاملات: `for?: uuid`
  - `for`: معرّف الشخص الذي سيُرسل الطلب من أجله، إن لم يكن لك.
- الإجابة: 200 `{department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}, file_limits: {bytes: int, most: int|null, refused: string[]}, for_others: boolean, for_you: boolean, form: {calendar: {timezone: string, today: date, week_starts: int}, sections: {key: string, questions: {config: object, field_id: uuid, help: {ar: string, en: string, label: string}, key: string, label: {ar: string, en: string, label: string}, only_when?: object, options: {id: uuid, key: string, label: {ar: string, en: string, label: string}}[], required: boolean, type: string}[], title: {ar: string, en: string, label: string}}[]}, help_links: {title_ar: string, title_en: string, url: string}[], icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, name: {ar: string, en: string, label: string}, readers: {admins_can_read: boolean, groups: {items: {count: int|null, id?: uuid, label: string, steps?: int[]}[], kind: string}[]}, steps: {approvers: {count: int|null, id?: uuid, label: string}[], name: {ar: string, en: string, label: string}, number: int, only_when?: object, rule: string}[], version: int}`

`GET /departments/{department_id}/requests` قائمة الطلبات المرسلة إلى القسم، المتأخرة أولًا ثم الأطول انتظارًا.
- يلزم: requests:read
- المعاملات: `filter?: "all"|"waiting_for_approval"|"open"|"in_progress"|"resolved"|"late", team?: uuid, type?: uuid, limit?, cursor?`
  - `filter`: أي منها.
  - `team`: ما لدى هذا الفريق فقط.
  - `type`: هذا النوع من الطلبات فقط.
- الإجابة: 200 `Page<{assignees: {display_name: string, id: uuid}[], can: string[], id: uuid, name: string, priority: string, ref: string, requester: {display_name: string, id: uuid}, status: {label: string, standard: string}, step: any, target: {due_at: null, minutes: null, state: string}|null, team: {id: uuid, label: string}|null, type: {category: string, id: uuid, label: string, logo_props: object}}> & {counts: {all: int, in_progress: int, late: int, open: int, resolved: int, waiting_for_approval: int}}`

`GET /departments/{department_id}/request-types` قائمة أنواع طلبات القسم، لمن يعدّها.
- يلزم: requests:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{department_id: uuid, icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, name: {ar: string, en: string, label: string}, state: string, unpublished_changes: boolean, updated_at: datetime, version: any}>`

`POST /departments/{department_id}/request-types` إنشاء نوع طلب في القسم، كمسودة.
- يلزم: requests:write
- المحتوى: `{name: {en: string, ar: string}, icon: {in_use: "icon"|"emoji", icon?: {name: string, color: string}, emoji?: {value: string}}, folder?: uuid|null}`
- مثال: `{"name": {"en": "New laptop", "ar": "حاسوب جديد"}, "icon": {"in_use": "icon", "icon": {"name": "laptop", "color": "#6d7b8a"}}}`
- الإجابة: 201 `RequestType`

`GET /departments/{department_id}/request-statuses` قائمة الحالات التي يستخدمها القسم أثناء العمل على الطلبات، من مفتوح إلى محلول.
- يلزم: requests:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{id: uuid, is_system: boolean, name: {ar: string, en: string, label: string}, standard: string}>`

`PUT /departments/{department_id}/request-statuses` استبدال حالات القسم الخاصة بطلباته.
- يلزم: requests:write
- `statuses` هي القائمة كلها بالترتيب: الحالة المتروكة تُحذف، و`id: null` ينشئ حالة جديدة. ولطلبات الحالة المحذوفة يُرسل `move` بصيغة `{"<deleted ID>": "<kept ID>"}`. ويلزم بقاء ما فيه `is_system`. الحد 30.
- المحتوى: `{statuses: {id: uuid|null, standard: "open"|"in_progress"|"waiting_for_requester"|"resolved", name: {en: string, ar: string}}[], move?: {[key]: uuid}}`
- الإجابة: 200 `Page<{id: uuid, is_system: boolean, name: {ar: string, en: string, label: string}, standard: string}>`

`GET /departments/{department_id}/working-days` أيام العمل والعطل التي تُحسب بها المدد المستهدفة وإغلاق الطلبات في القسم.
- يلزم: requests:read
- تكون `own` خطأ ما دام القسم يعمل بأيام المؤسسة، وعندها تكون أيامها في الإجابة. وفي `working_days` و`week_starts` يكون 0 يوم الاثنين و6 يوم الأحد.
- الإجابة: 200 `{holidays: {name: {ar: string, en: string}, on: date}[], own: boolean, week_starts: int, working_days: int[]}`

`PUT /departments/{department_id}/working-days` تحديد أيام عمل وعطل خاصة بالقسم، أو العودة إلى أيام المؤسسة.
- يلزم: requests:write
- `own: false` يعيد القسم إلى أيام المؤسسة ويحذف أيامه الخاصة. ومع `own: true` يستبدل `holidays` القائمة كلها. وفي `working_days` يكون 0 يوم الاثنين و6 يوم الأحد.
- المحتوى: `{own: boolean, working_days?: int[], holidays?: {on: date, name: {en?: string, ar?: string}}[]}`
- مثال: `{"own": true, "working_days": [6, 0, 1, 2, 3], "holidays": [{"on": "2026-09-23", "name": {"en": "National Day", "ar": "اليوم الوطني"}}]}`
- الإجابة: 200 `{holidays: {name: {ar: string, en: string}, on: date}[], own: boolean, week_starts: int, working_days: int[]}`

`GET /departments/{department_id}/purge` عدد الطلبات المغلقة في القسم التي انتهت قبل يوم معيّن، وهل طُلب حذفها.
- يلزم: requests:read
- المعاملات: `before?: date`
  - `before`: يوم مثل `2025-01-31`، فيشمل العدد الطلبات المغلقة التي انتهت قبله.
- الإجابة: 200 `{asked: {agreed: boolean, before: date, by: {display_name: string, id: uuid}, count: int}|null, count: int|null, may: string[]}`

`POST /departments/{department_id}/purge` طلب مدير القسم حذف طلباته المغلقة التي انتهت قبل يوم معيّن نهائيًا.
- يلزم: requests:write
- المحتوى: `{before: date}`
- الإجابة: 200 `{asked: {agreed: boolean, before: date, by: {display_name: string, id: uuid}, count: int}, count: int|null, may: string[]}`

`DELETE /departments/{department_id}/purge` الإبقاء على الطلبات المغلقة في القسم التي طُلب حذفها.
- يلزم: requests:write
- الإجابة: 204

`POST /departments/{department_id}/purge/agree` موافقة مدير آخر للقسم أو مسؤول المؤسسة على حذف طلباته المغلقة نهائيًا.
- يلزم: requests:write
- الإجابة: 204

`GET /request-types/{type_id}` نوع طلب مع مسودته، لمن يعدّه.
- يلزم: requests:read
- الإجابة: 200 `RequestType`

`PATCH /request-types/{type_id}` تعديل نوع الطلب: مسودته أو اسمه أو أيقونته أو روابط المساعدة فيه.
- يلزم: requests:write
- يُستبدل `draft` كاملًا ولا يسري إلا بعد النشر. وللأسئلة الجديدة `field_id: null` و`key` من اختيارك. وما عدا ذلك يسري فورًا.
- المحتوى: `{reason?: string, name?: {en: string, ar: string}, icon?: {in_use: "icon"|"emoji", icon?: {name: string, color: string}, emoji?: {value: string}}, draft?: {form: {sections: {key: string, only_when?: object, title: {en: string, ar: string}, questions: {key: string, only_when?: object, field_id: string|null, type: string, label: {en: string, ar: string}, help: {en: string, ar: string}, required: boolean, options: {key: string, id: string|null, label: {en: string, ar: string}}[], config?: {currency: string}}[]}[]}, chain: {only_when?: object, steps: {key: string, only_when?: object, name: {en: string, ar: string}, rule: "all"|"any", approvers: {kind: "person"|"team"|"role", id?: uuid, role?: "requester_manager"|"department_manager"}[], alternative?: {kind: "person"|"team", id?: uuid, role?: "requester_manager"|"department_manager"}[], target?: {minutes: int}|null, hand_over?: boolean, escalate_after?: int|null}[]}, targets?: object}, admins_can_read?: boolean, help_links?: {title_en?: string, title_ar?: string, url: string}[]}`
- الإجابة: 200 `RequestType`

`DELETE /request-types/{type_id}` حذف نوع طلب لم يُنشر قط.
- يلزم: requests:write
- الإجابة: 204

`POST /request-types/{type_id}/copy` إنشاء نسخة من نوع الطلب كمسودة جديدة.
- يلزم: requests:write
- المحتوى: `{name: {en: string, ar: string}, department: uuid, folder?: uuid|null}`
- الإجابة: 201 `RequestType`

`POST /request-types/{type_id}/publish` نشر مسودة نوع الطلب ليتاح إرساله.
- يلزم: requests:write
- يعيد أيضًا فتح نوع متوقف. وإذا نقص شيء توضحه `details.problems`.
- المحتوى: `{reason?: string}`
- الإجابة: 200 `RequestType`

`POST /request-types/{type_id}/retire` إيقاف إرسال نوع الطلب مع بقاء الطلبات الموجودة.
- يلزم: requests:write
- الإجابة: 200 `RequestType`

`POST /requests/{request_id}/link-task` ربط عنصر عمل من مشروع بطلب، لمن يحل هذه الطلبات أو يديرها.
- يلزم: requests:write + work:write
- المحتوى: `{task: uuid}`
- الإجابة: 200 `RequestRow`

`POST /requests/{request_id}/unlink-task` إزالة الربط بين طلب وعنصر عمل.
- يلزم: requests:write + work:write
- المحتوى: `{link: uuid}`
- الإجابة: 200 `RequestRow`

`GET /work-items/{work_item_id}/requests` الطلبات المرتبطة بعنصر عمل. لا يظهر رقم ولا عنوان لطلب لا يمكنك فتحه.
- يلزم: requests:read + work:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{id: uuid, request: {id: uuid, name: string, number: string}|null}>`

`POST /requests/{request_id}/files` معرفة المكان الذي يُرسل إليه ملف خاص بالطلب.
- يلزم: requests:write + files:write
- مع `field_id` يكون الملف لسؤال (ثم يوضع معرّفه في `answers`)، ومع `comment: true` لتعليق. ومن دونهما يكون للطلب نفسه، ويلزم أن يكون مرسلًا. الحد 25 ميغابايت للملف و20 ملفًا.
- المحتوى: `{name: string, size: int, field_id?: uuid|null, comment?: boolean}`
- مثال: `{"name": "offer.pdf", "size": 48213, "comment": false}`
- الإجابة: 201 `{file: {id: uuid, name: string, size: int}, upload: {fields: object, url: string}}`

`GET /requests/{request_id}/files/{file_id}` تنزيل ملف من الطلب.
- يلزم: requests:read + files:read
- الإجابة: 200 application/octet-stream

`POST /requests/{request_id}/files/{file_id}` الإبلاغ عن وصول ملف الطلب إلى التخزين.
- يلزم: requests:write + files:write
- الإجابة: 200 `{id: uuid, name: string, size: int}`

`DELETE /requests/{request_id}/files/{file_id}` حذف ملف أضفته إلى الطلب قبل أقل من 15 دقيقة.
- يلزم: requests:write + files:write
- الإجابة: 204

### الموافقات

`GET /me/approvals` قائمة الطلبات التي تنتظر قرارك، أو التي اتخذت قرارك فيها.
- يلزم: approvals:read
- المعرّف اللازم لـ `POST /approvals/{assignment_id}/decide` هو `pz.assignment.id`، وليس `id`.
- المعاملات: `decided?: boolean, limit?, cursor?`
  - `decided`: مع `true` ما اتخذت قرارًا فيه.
- الإجابة: 200 `Page<RequestRow>`

`POST /approvals/{assignment_id}/decide` الموافقة على طلب أو رفضه أو إعادته للتعديل.
- يلزم: approvals:write
- يلزم إرسال `comment` عند الرفض أو الإعادة. والقرار نهائي.
- المحتوى: `{decision: "approve"|"reject"|"send_back", comment?: string}`
- مثال: `{"decision": "approve"}`
- الإجابة: 200 `{next_assignment_id: uuid|null, recorded: {at: datetime, decision: string}, request: RequestRow}`

`GET /me/requests-overview` عدد الطلبات في كل قسم تعمل له، مع الطلب الأطول انتظارًا.
- يلزم: approvals:read + requests:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{code: string, id: uuid, in_progress: int, label: string, late: int, longest: {number: string, since: datetime}, older: int, open: int, resolved: int, waiting: int}>`

`GET /automation/approvals` قائمة أسئلة الأتمتة التي تنتظر إجابتك.
- يلزم: approvals:read + automations:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Approval>`

`GET /automation/approvals/{approval_id}` سؤال واحد من إحدى عمليات الأتمتة.
- يلزم: approvals:read + automations:read
- الإجابة: 200 `Approval`

`POST /automation/approvals/{approval_id}` الإجابة بنعم أو لا عن سؤال الأتمتة.
- يلزم: approvals:write + automations:write
- يُرسل `approve` بقيمة `true` أو `false`، ومعه `note` عند الحاجة. إجابة واحدة بلا تنهيه، و`need` توضح هل تلزم موافقة الجميع. ولا يمكن تغيير الإجابة.
- المحتوى: `{approve: boolean, note?: string}`
- الإجابة: 200 `Approval`

### النماذج

`GET /forms` قائمة النماذج التي تملكها أو يمكنك تعديلها أو قراءة إجاباتها.
- يلزم: forms:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{anonymous: boolean, answers: int, can_edit: boolean, color: string|null, drawing: {options: int, title: string, type: string}[], id: uuid, is_mine: boolean, is_shared: boolean, language: string, name: string, owner: {display_name: string, id: uuid}, owner_gone: boolean, state: string, updated_at: datetime, who: string}> & {without_owner: {id: uuid, name: string, updated_at: datetime}[]}`

`POST /forms` إنشاء نموذج فارغ أو من مثال.
- يلزم: forms:write
- المحتوى: `{example?: "event"|"satisfaction"|"feedback"|"quiz"|"order"|"holiday"|"onboarding"|"inventory"}`
- مثال: `{"example": "event"}`
- الإجابة: 201 `Form`

`GET /forms/examples` قائمة الأمثلة التي يمكن أن يبدأ منها نموذج.
- يلزم: forms:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{about: string, drawing: {options: int, title: string, type: string}[], icon: string, key: string, name: string, questions: int}> & {can_describe: boolean}`

`GET /forms/{form_id}` نموذج واحد مع أسئلته وإعداداته.
- يلزم: forms:read
- الإجابة: 200 `Form`

`PATCH /forms/{form_id}` تعديل مسودة النموذج أو إعداداته، وفتحه أو إغلاقه.
- يلزم: forms:write
- `is_open` يفتح النموذج أو يغلقه. ومع `draft` يُرسل `revision` كما قُرئ، وإلا فالإجابة `409` مع `changed_elsewhere`، ولا تسري المسودة إلا بعد النشر. و`audience` و`sharing` يستبدلان القائمتين كاملتين.
- المحتوى: `{draft?: object, revision?: int, settings?: {who?: "anybody"|"signed_in"|"chosen", anonymous?: boolean, once?: boolean, change?: boolean, opens_at?: datetime|null, closes_at?: datetime|null, most?: int|null, closed_text?: string, copy?: boolean, notify?: "off"|"each"|"daily"}, audience?: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], sharing?: {edit: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], read: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[]}, is_open?: boolean, new_address?: boolean, results_shown?: boolean, owner?: "me", reason?: string}`
- مثال: `{"is_open": false}`
- الإجابة: 200 `Form`

`DELETE /forms/{form_id}` حذف النموذج مع كل إجاباته.
- يلزم: forms:write
- الإجابة: 204

`GET /forms/{form_id}/answers` قائمة الإجابات الواردة على النموذج.
- يلزم: forms:read
- النموذج المجهول لا يعرض الإجابات حتى تبلغ 5 (تكون `hidden` هي `true`)، وتظهر الجديدة خمسًا خمسًا.
- المعاملات: `from?: date, q?: string, question?: string, to?: date, value?: string, limit?, cursor?`
  - `from`: من هذا اليوم فقط.
  - `q`: كلمات موجودة في إجابة.
  - `question`: معرّف سؤال. مع `value`.
  - `to`: حتى هذا اليوم فقط.
  - `value`: الإجابات التي فيها هذا للسؤال فقط: معرّف خيار أو رقم أو `true` أو `false`.
- الإجابة: 200 `Page<{changed_at: datetime|null, day: date, files: any[], id: uuid, person: {display_name: string, id: uuid}|null, score: int|null, seconds: int|null, sent_at: datetime|null, values: object, version: int}> & {count: int, hidden: boolean}`

`DELETE /forms/{form_id}/answers` حذف كل إجابات النموذج.
- يلزم: forms:write
- الإجابة: 204

`GET /forms/{form_id}/answers/{answer_id}` إجابة واحدة على النموذج.
- يلزم: forms:read
- الإجابة: 200 `{changed_at: datetime|null, day: date, files: any[], id: uuid, items: {end_if: any, help: string, high?: int, high_label?: string, id: string, longest?: {number: string, since: datetime}|null, low?: int, low_label?: string, options?: {id: string, label: string}[], other?: boolean, pattern?: any, points?: int, required: boolean, right?: any, shortest?: any, show_if: any, title: string, type: string}[], person: {display_name: string, id: uuid}|null, score: int|null, seconds: int|null, sent_at: datetime|null, values: object, version: int}`

`DELETE /forms/{form_id}/answers/{answer_id}` حذف إجابة واحدة من النموذج.
- يلزم: forms:write
- الإجابة: 204

`POST /forms/{form_id}/answers/export` إجابات النموذج في ملف لبرامج الجداول.
- يلزم: forms:read
- يلزم إرسال `format`: ‏`csv` أو `xlsx`، والأخير حتى 20,000 صف. والإجابة هي الملف نفسه.
- المحتوى: `{question?: string, value?: string, to?: date, q?: string, offset?: int, format?: "xlsx"|"csv", from?: date}`
- مثال: `{"format": "xlsx"}`
- الإجابة: 200 application/vnd.openxmlformats-officedocument.spreadsheetml.sheet / 200 text/csv

`POST /forms/{form_id}/copy` إنشاء نسخة من النموذج دون إجاباته.
- يلزم: forms:write
- الإجابة: 201 `Form`

`GET /forms/{form_id}/count` عدد إجابات النموذج.
- يلزم: forms:read
- الإجابة: 200 `{count: int}`

`POST /forms/{form_id}/invite` إبلاغ الأشخاص بالنموذج ودعوتهم إلى الإجابة عنه.
- يلزم: forms:write
- يلزم أن يكون النموذج مفتوحًا. ولا يمكن ترك `to` إلا إذا كانت الإجابة لأشخاص محددين، فيُدعى الجميع.
- المحتوى: `{to?: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], message?: string}`
- الإجابة: 200 `{told: int}`

`POST /forms/{form_id}/publish` نشر مسودة النموذج وفتحه لتلقي الإجابات.
- يلزم: forms:write
- الإجابة: 200 `Form`

`POST /forms/{form_id}/remind` تذكير من لم يجب عن النموذج بعد.
- يلزم: forms:write
- مرة في اليوم، ولنموذج مفتوح غير مجهول فقط.
- الإجابة: 200 `{reminded_at: datetime|null, told: int}`

`GET /forms/{form_id}/summary` ملخص إجابات النموذج، سؤالًا بعد سؤال.
- يلزم: forms:read
- النموذج المجهول لا يعرض الإجابات حتى تبلغ 5 (تكون `hidden` هي `true`)، وتظهر الجديدة خمسًا خمسًا.
- الإجابة: 200 `{count: int, first?: date, hidden: boolean, last?: date, questions: {answers: int, asked: boolean, average?: number, bars?: {count: int, from?: number, key: boolean|int|string, label?: string, to?: number}[], columns?: {key: string, label: string}[], id: string, least?: number, middle?: number, most?: int|null, nps?: {detractors: int, passives: int, promoters: int, score: int|null}, ranked?: {first: int, key: string, label: string, place: number}[], rows?: {counts: int[], key: string, label: string}[], sum?: number, texts?: string[], title: string, total?: int, type: string, unit?: string}[], score?: int|null, seconds?: int|null, waiting: int}`

`GET /forms/{form_id}/files/{file_id}` تنزيل ملف وصل مع إجابة.
- يلزم: forms:read + files:read
- الإجابة: 200 application/octet-stream

`POST /forms/{form_id}/pictures` إضافة صورة إلى النموذج.
- يلزم: forms:write + files:write
- بعد ذلك يوضع `id` في `picture` لسؤال داخل `draft`.
- المحتوى: multipart/form-data `{file: string}`
- الإجابة: 201 `{id: uuid}`

`GET /forms/{form_id}/pictures/{picture_id}` تنزيل صورة من النموذج.
- يلزم: forms:read + files:read
- الإجابة: 200 image/png

`POST /forms/import` إنشاء نموذج من ملف.
- يلزم: forms:write + files:write
- ملف CSV أو ‎.xlsx حتى 10 ميغابايت و5,000 صف و100 عمود. و`columns` نص بصيغة JSON: ‏`[{"at": 0, "type": "..."}]`. ومع `answers: true` تُحفظ الصفوف كإجابات.
- المحتوى: multipart/form-data `{file: string, sheet?: string, columns?: string, title?: string, answers?: boolean}`
- الإجابة: 201 `Form`

`POST /forms/import/look` عرض النموذج الذي سينتج عن الملف دون حفظ شيء.
- يلزم: forms:read + files:read
- ملف CSV أو ‎.xlsx حتى 10 ميغابايت و5,000 صف و100 عمود. ولا يُحفظ شيء.
- المحتوى: multipart/form-data `{file: string, sheet?: string, columns?: string, title?: string, answers?: boolean}`
- الإجابة: 200 `{columns: {at: int, examples: string[], filled: int, left_out: int, name: string, options: string[], order: string|null, type: string}[], layout: string, rows: int, sheet: any, sheets: string[], title: string}`

### اللوحات

`GET /dashboards` قائمة اللوحات المتاحة لك.
- يلزم: dashboards:read
- لا تظهر اللوحات الجاهزة إلا مع `tab=ready_made`.
- المعاملات: `tab?: "all"|"mine"|"shared"|"ready_made", limit?, cursor?`
  - `tab`: أي منها.
- الإجابة: 200 `Page<{can_edit: boolean, can_publish: boolean, card_count: int, description: string, drawing: {display: string|null, group: string|null, kind: string, layout: {h: int, w: int, x: int, y: int}, title: string}[], group?: string, id: uuid, is_mine: boolean, is_pinned: boolean, is_shared: boolean, name: {ar: string, en: string, label: string}, order?: int, owner: {display_name: string, id: uuid}|null, owner_gone: boolean, project: {id: uuid, label: string}|null, question?: string, ready_made: string|null, sharing: {edit: {id: uuid, kind: string, label: string}[], view: {id: uuid, kind: string, label: string}[]}, source_projects: {id: uuid, label: string}[], updated_at: datetime, version: int}>`

`POST /dashboards` إنشاء لوحة، فارغة أو من مثال.
- يلزم: dashboards:write
- المحتوى: `{name: {en?: string, ar?: string}, starter?: "work_items"|"requests"|null}`
- الإجابة: 201 `Dashboard`

`POST /dashboards/preview` حساب أرقام بطاقة لم تُحفظ بعد.
- يلزم: dashboards:read
- يُرسل `kind` و`spec` و`filters` كما للبطاقة. والبطاقة التي لا يمكن حسابها إجابتها `200` مع `error`.
- المعاملات: `compare?: "0"|"1", month?: string, period?: string, person?: string, project?: string`
  - `compare`: مع `1` تُضاف أرقام الفترة السابقة. فقط مع `period`.
  - `month`: الشهر الذي تعرضه بطاقة فيها تقويم، مثل `2026-05`.
  - `period`: الأيام المحسوبة بدلًا من أيام البطاقة: `this_week` أو `this_month` أو `this_quarter` أو `last_30_days`، أو تاريخان مثل `2026-05-01..2026-05-31`.
  - `person`: هؤلاء الأشخاص فقط: معرّفات تفصل بينها فواصل، أو `@me`.
  - `project`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
- المحتوى: `{kind: "number"|"bar"|"line"|"pie"|"table"|"progress"|"text"|"group"|"task_list"|"calendar"|"goal"|"timeline"|"workload", spec: object, filters?: object}`
- مثال: `{"kind": "number", "spec": {"source": "requests", "measures": [{"fn": "avg", "key": "time_to_resolve_hours"}]}, "filters": {}}`
- الإجابة: 200 `{bars?: {done: int, end: date, key: uuid, label: string, late: int, place?: string, project_id: uuid, ref?: string, sequence_id?: int, start: date|null, state_group?: string, total: int}[], columns?: string[], combined: {op: string, unit: string|null}|null, comparison?: {changes: {absolute: string, relative: string|null}[], current: {from: date, to: date}, date_key: string, days: int, previous: {from: date, to: date, total: {combined: any, count: int, empty_count: int, values: int[]}}}, computed_at: datetime, days?: {[key]: int}, error: {code: string, message: string|null}|null, from?: date, groups: Group[], ignored: string[], kind: string, measures: {fn: string, label: string, unit: string|null}[], more?: boolean, people?: {cells: {limit: string, over: boolean, value: string, week: date}[], key: uuid, label: string}[], period?: {date_key: string, from: date, to: date}, rows?: {assignee_ids: uuid[], assignees: string[], due: date|null, id: uuid, name: string, place: string, priority: string, project_id: uuid, project_identifier: string, ref: string, sequence_id: int, state_id: uuid, status: string, target_date: date|null}[], scope_notice: boolean, share?: number, to?: date, today?: date, total: {combined: any, count: int, empty_count: int, values: (int|string|null)[]}|null, trend?: {from: date, to: date, value: int}[], truncated: boolean, undated?: int, unestimated?: int, unit?: string, weeks?: {from: date, to: date}[]}`

`GET /dashboards/{dashboard_id}` لوحة واحدة مع بطاقاتها وعوامل تصفيتها.
- يلزم: dashboards:read
- الإجابة: 200 `Dashboard`

`PATCH /dashboards/{dashboard_id}` تعديل اللوحة: اسمها أو عوامل تصفيتها أو ترتيبها أو من تتم مشاركتها معهم.
- يلزم: dashboards:write
- يُستبدل `filters` و`sharing` كاملين، والمشاركة للمالك وحده. ومع `version` كما قُرئ تكون الإجابة `409` مع `changed_elsewhere` إذا عدّل أحد اللوحة في الأثناء.
- المحتوى: `{name?: {en?: string, ar?: string}, description?: string, filters?: object, sharing?: {view: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], edit: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[]}, layout?: {x: int, y: int, w: int, h: int, card: uuid}[], version?: int, owner?: "me"}`
- الإجابة: 200 `Dashboard`

`DELETE /dashboards/{dashboard_id}` حذف اللوحة مع بطاقاتها.
- يلزم: dashboards:write
- الإجابة: 204

`POST /dashboards/{dashboard_id}/copy` إنشاء نسخة من اللوحة تكون ملكًا لك.
- يلزم: dashboards:write
- المحتوى: `{name?: {en?: string, ar?: string}}`
- الإجابة: 201 `{can_edit: boolean, can_publish: boolean, cards: Card[], description: string, filters: object, id: uuid, is_mine: boolean, is_pinned: boolean, is_shared: boolean, name: {ar: string, en: string, label: string}, owner: {display_name: string, id: uuid}, owner_gone: boolean, project: uuid|null, ready_made: string|null, sharing: {edit: {id: uuid, kind: string, label: string}[], view: {id: uuid, kind: string, label: string}[]}, source_projects: {id: uuid, label: string}[], updated_at: datetime, version: int}`

`GET /dashboards/{dashboard_id}/pdf` تنزيل اللوحة كملف PDF بأرقامك.
- يلزم: dashboards:read
- المعاملات: `compare?: "0"|"1", filters?: string, months?: string, orientation?: "landscape"|"portrait", period?: string, person?: string, project?: string, size?: "A4"|"LETTER"`
  - `compare`: مع `1` تُضاف أرقام الفترة السابقة. فقط مع `period`.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `months`: للبطاقات التي فيها تقويم، شهر كل منها بصيغة JSON: ‏`{"<ID of the card>": "2026-05"}`.
  - `orientation`: اتجاه الورق.
  - `period`: الأيام المحسوبة بدلًا من أيام البطاقة: `this_week` أو `this_month` أو `this_quarter` أو `last_30_days`، أو تاريخان مثل `2026-05-01..2026-05-31`.
  - `person`: هؤلاء الأشخاص فقط: معرّفات تفصل بينها فواصل، أو `@me`.
  - `project`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
  - `size`: قياس الورق.
- الإجابة: 200 application/pdf

`PUT /dashboards/{dashboard_id}/pin` تثبيت اللوحة أعلى قائمتك.
- يلزم: dashboards:write
- الإجابة: 204

`DELETE /dashboards/{dashboard_id}/pin` إلغاء تثبيت اللوحة أعلى قائمتك.
- يلزم: dashboards:write
- الإجابة: 204

`POST /dashboards/{dashboard_id}/cards` إضافة بطاقة إلى اللوحة.
- يلزم: dashboards:write
- `spec` حسب `kind`: قراءة بطاقة موجودة توضح شكله، و`details.path` تحدد موضع الخطأ. و`layout` مكان في 12 عمودًا. الحد 30 بطاقة.
- المحتوى: `{kind: "number"|"bar"|"line"|"pie"|"table"|"progress"|"text"|"group"|"task_list"|"calendar"|"goal"|"timeline"|"workload", title?: string, spec: object, layout: {x: int, y: int, w: int, h: int}}`
- مثال: `{"kind": "bar", "title": "Open work by person", "layout": {"x": 0, "y": 0, "w": 6, "h": 4}, "spec": {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": "assignees__id"}, "filters": {"state_group__in": "unstarted,started"}}}`
- الإجابة: 201 `Card`

`PATCH /dashboards/{dashboard_id}/cards/{card_id}` تعديل بطاقة في اللوحة.
- يلزم: dashboards:write
- يُستبدل `spec` و`layout` كاملين.
- المحتوى: `{kind?: "number"|"bar"|"line"|"pie"|"table"|"progress"|"text"|"group"|"task_list"|"calendar"|"goal"|"timeline"|"workload", title?: string, spec?: object, layout?: {x: int, y: int, w: int, h: int}}`
- الإجابة: 200 `Card`

`DELETE /dashboards/{dashboard_id}/cards/{card_id}` حذف بطاقة من اللوحة.
- يلزم: dashboards:write
- الإجابة: 204

`POST /dashboards/{dashboard_id}/cards/{card_id}/data` حساب أرقام البطاقة لك، بعوامل التصفية المرسلة.
- يلزم: dashboards:read
- تُضاف `filters` إلى عوامل تصفية اللوحة والبطاقة. والبطاقة التي لا يمكن حسابها إجابتها `200` مع `error`.
- المعاملات: `compare?: "0"|"1", month?: string, period?: string, person?: string, project?: string`
  - `compare`: مع `1` تُضاف أرقام الفترة السابقة. فقط مع `period`.
  - `month`: الشهر الذي تعرضه بطاقة فيها تقويم، مثل `2026-05`.
  - `period`: الأيام المحسوبة بدلًا من أيام البطاقة: `this_week` أو `this_month` أو `this_quarter` أو `last_30_days`، أو تاريخان مثل `2026-05-01..2026-05-31`.
  - `person`: هؤلاء الأشخاص فقط: معرّفات تفصل بينها فواصل، أو `@me`.
  - `project`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
- المحتوى: `{filters?: object, refresh?: boolean}`
- الإجابة: 200 `{combined: {op: string, unit: string}|null, comparison?: {changes: {absolute: string, relative: string|null}[], current: {from: date, to: date}, date_key: string, days: int, previous: {from: date, to: date, total: {combined: any, count: int, empty_count: int, values: int[]}}}, computed_at: datetime, error: {code: string, message: string|null}|null, group_label?: string, groups: Group[], ignored: string[], kind: string, measures: {fn: string, label: string, unit: string|null}[], period?: {date_key: string, from: date, to: date}, scope_notice: boolean, total: {combined: string|null, count: int, empty_count: int, values: (int|string)[]}|null, trend?: {from: date, to: date, value: int}[], truncated: boolean}`

`GET /dashboards/{dashboard_id}/cards/{card_id}/data.csv` تنزيل أرقام البطاقة بصيغة CSV.
- يلزم: dashboards:read
- المعاملات: `compare?: "0"|"1", filters?: string, month?: string, period?: string, person?: string, project?: string`
  - `compare`: مع `1` تُضاف أرقام الفترة السابقة. فقط مع `period`.
  - `filters`: شروط بصيغة JSON، كما يصفها الدليل تحت «البحث عن عناصر العمل».
  - `month`: الشهر الذي تعرضه بطاقة فيها تقويم، مثل `2026-05`.
  - `period`: الأيام المحسوبة بدلًا من أيام البطاقة: `this_week` أو `this_month` أو `this_quarter` أو `last_30_days`، أو تاريخان مثل `2026-05-01..2026-05-31`.
  - `person`: هؤلاء الأشخاص فقط: معرّفات تفصل بينها فواصل، أو `@me`.
  - `project`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
- الإجابة: 200 text/csv

`POST /dashboards/{dashboard_id}/cards/{card_id}/work-items` قائمة ما وراء رقم البطاقة أو وراء إحدى مجموعاتها.
- يلزم: dashboards:read
- `group` بصيغة `{"key": ...}` مع مفتاح مجموعة من البيانات. ومن دونه يأتي كل ما وراء البطاقة.
- المعاملات: `compare?: "0"|"1", period?: string, person?: string, project?: string`
  - `compare`: مع `1` تُضاف أرقام الفترة السابقة. فقط مع `period`.
  - `period`: الأيام المحسوبة بدلًا من أيام البطاقة: `this_week` أو `this_month` أو `this_quarter` أو `last_30_days`، أو تاريخان مثل `2026-05-01..2026-05-31`.
  - `person`: هؤلاء الأشخاص فقط: معرّفات تفصل بينها فواصل، أو `@me`.
  - `project`: هذه المشاريع فقط: معرّفات تفصل بينها فواصل.
- المحتوى: `{filters?: object|null, group?: {key?: string|null, empty?: boolean}|null, cursor?: int|null, per_page?: int}`
- الإجابة: 200 `Page<{assignee_ids: uuid[], attachment_count?: int, created_at?: datetime, created_by?: uuid|null, id: uuid, label_ids?: uuid[], link_count?: int, name: string, priority: string, project_id: uuid, project_identifier?: string, pz?: {assignee: {display_name: string, id: uuid}|null, assignees: {display_name: string, id: uuid}[], cycle: int, department: {code: string, id: uuid, label: string}, group: string, number: string, requester: {display_name: string, id: uuid}, status: {label: string, phrase: string, standard: string}, step: Step|null, target: {due_at: null, minutes: null, state: string}|null, team: {id: uuid, label: string}|null, type: {icon: {icon: {color: string, name: string}, in_use: string}, id: uuid, label: string}, waiting_for: {display_name: string, id: uuid}[]}, sequence_id: int, start_date?: date|null, state_id: uuid, sub_issues_count?: int, target_date: date|null, type_id?: uuid, updated_at?: datetime}> & {computed_at: datetime, error: {code: string, message: string}|null, scope_notice: boolean, source: string}`

### الوقت وعبء العمل

`GET /work-items/{work_item_id}/time` قائمة سجلات الوقت لعنصر العمل مع مجموعها.
- يلزم: time:read; يعمل أيضًا مع الرموز المقيّدة
- في `entries` أحدث 200 سجل على الأكثر، و`total_minutes` يشمل الكل.
- الإجابة: 200 `{can_log: boolean, can_manage: boolean, cost: {amount: string, currency: string}|null, count: int, entries: Entry[], locked_until: date|null, on: boolean, total_minutes: int}`

`POST /work-items/{work_item_id}/time` إضافة وقت إلى عنصر العمل.
- يلزم: time:write; يعمل أيضًا مع الرموز المقيّدة
- لا يمكن أن يكون `entry_date` في المستقبل، و`minutes` من 1 إلى 1440. والوقت يُسجل لك دائمًا.
- المحتوى: `{entry_date: date, minutes: int, note?: string}`
- مثال: `{"entry_date": "2026-05-25", "minutes": 90, "note": "Compared the offers"}`
- الإجابة: 201 `Entry`

`POST /work-items/{work_item_id}/time/timer` بدء مؤقت على عنصر العمل.
- يلزم: time:write
- تستمر المؤقتات على عناصر العمل الأخرى. ويتوقف كل منها تلقائيًا بعد 12 ساعة.
- المحتوى: `{note?: string}`
- الإجابة: 201 `{entry: Entry, stopped: any}`

`PATCH /time/entries/{entry_id}` تعديل سجل وقت.
- يلزم: time:write
- المؤقت المفتوح إجابته `409` مع `running`.
- المحتوى: `{entry_date?: date, minutes?: int, note?: string}`
- الإجابة: 200 `Entry`

`DELETE /time/entries/{entry_id}` حذف سجل وقت.
- يلزم: time:write
- الإجابة: 204

`GET /time/timer` مؤقتاتك المفتوحة، الجارية والمتوقفة مؤقتًا، وتلك التي توقفت من تلقاء نفسها.
- يلزم: time:read
- الإجابة: 200 `{asks: Timer[], can_log: boolean, running: Timer|null, timers: Timer[]}`

`POST /time/timer/pause` إيقاف مؤقتك مؤقتًا.
- يلزم: time:write
- المحتوى: `{entry_id?: uuid}`
- الإجابة: 200 `Entry`

`POST /time/timer/resume` متابعة مؤقتك المتوقف.
- يلزم: time:write
- المحتوى: `{entry_id?: uuid}`
- الإجابة: 200 `Entry`

`POST /time/timer/stop` إيقاف مؤقتك وحفظ وقته في سجل.
- يلزم: time:write
- يُرسل `entry_id`، ومن دونه تكون الإجابة `409` مع `choose_timer` إذا كان المفتوح أكثر من واحد.
- المحتوى: `{entry_id?: uuid, note?: string}`
- الإجابة: 200 `Entry`

`GET /time/week` عدد دقائق عملك على كل عنصر عمل في كل يوم من أسبوع واحد.
- يلزم: time:read
- المعاملات: `start?: date`
  - `start`: أول أيام الأسبوع. ومن دونه هذا الأسبوع.
- الإجابة: 200 `{days: date[], rows: {item: {id: uuid, name: string|null, project_id: uuid, project_identifier: string|null, sequence_id: int|null}, minutes: int[], running: boolean, total: int}[], start: date|null, today: date, total: int, totals: int[]}`

`GET /projects/{project_id}/time/lock` اليوم الذي قُفل وقت المشروع حتى نهايته.
- يلزم: time:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 200 `{can_manage: boolean, locked_until: date|null}`

`PUT /projects/{project_id}/time/lock` قفل وقت المشروع حتى يوم محدد، أو إلغاء القفل.
- يلزم: time:write
- `locked_until` آخر يوم مقفل، اليوم أو قبله، و`null` يلغي القفل. وتكون الإجابة `409` مع `open_timers` ما دام مؤقت من تلك الأيام مفتوحًا.
- المحتوى: `{locked_until: date|null}`
- مثال: `{"locked_until": "2026-04-30"}`
- الإجابة: 200 `{can_manage: boolean, locked_until: date|null}`

`GET /projects/{project_id}/budget` ميزانية المشروع مع مصروفاتها وأسعارها وما أُنفق منها.
- يلزم: time:read
- الإجابة: 200 `Budget`

`PUT /projects/{project_id}/budget` تعديل ميزانية المشروع.
- يلزم: time:write
- `amount` نص مثل `"1250.50"`. ولا تتغير `currency` بعد وجود مصروفات أو أسعار.
- المحتوى: `{currency: string, amount: number|string}`
- مثال: `{"amount": "12500.00", "currency": "SAR"}`
- الإجابة: 200 `Budget`

`POST /projects/{project_id}/budget/expenses` إضافة مصروف إلى ميزانية المشروع.
- يلزم: time:write
- تلزم ميزانية أولًا بالعملة نفسها في `currency`. ولا يكون `spent_on` في المستقبل. والإجابة هي الميزانية كلها.
- المحتوى: `{currency: string, amount: number|string, spent_on: date, note?: string}`
- مثال: `{"amount": "450.00", "currency": "SAR", "spent_on": "2026-05-25", "note": "Samples"}`
- الإجابة: 201 `Budget`

`PUT /projects/{project_id}/budget/expenses/{expense_id}` تعديل مصروف في ميزانية المشروع.
- يلزم: time:write
- لا يكون `spent_on` في المستقبل. والإجابة هي الميزانية كلها.
- المحتوى: `{currency: string, amount: number|string, spent_on: date, note?: string}`
- الإجابة: 200 `Budget`

`POST /projects/{project_id}/budget/rates` إضافة سعر ساعة لشخص، بدءًا من يوم محدد، إلى ميزانية المشروع.
- يلزم: time:write
- تلزم ميزانية أولًا بالعملة نفسها في `currency`. وبعد السعر الأول لشخص يلزم أن يبدأ السعر الجديد اليوم أو بعده، وبعد كل ما سبقه. والإجابة هي الميزانية كلها.
- المحتوى: `{currency: string, amount: number|string, user_id: uuid, starts_on: date}`
- مثال: `{"user_id": "<ID>", "amount": "180.00", "currency": "SAR", "starts_on": "2026-05-01"}`
- الإجابة: 201 `Budget`

`PUT /projects/{project_id}/budget/rates/{rate_id}` تعديل سعر ساعة في ميزانية المشروع قبل اليوم الذي يبدأ فيه.
- يلزم: time:write
- يلزم أن يبقى `user_id` و`starts_on` كما هما. والإجابة هي الميزانية كلها.
- المحتوى: `{currency: string, amount: number|string, user_id: uuid, starts_on: date}`
- الإجابة: 200 `Budget`

`GET /departments/{department_id}/rate` سعر الساعة في القسم.
- يلزم: time:read
- الإجابة: 200 `{amount: string|null, currency: string}`

`PUT /departments/{department_id}/rate` تعديل سعر الساعة في القسم.
- يلزم: time:write
- `amount: null` يزيل السعر.
- المحتوى: `{currency: string, amount: number|string|null}`
- الإجابة: 200 `{amount: string|null, currency: string}`

`GET /workload` حجم العمل لدى الأشخاص في كل يوم أو كل أسبوع، مقارنة بساعاتهم.
- يلزم: time:read + work:read
- الأرقام في `cells` بالدقائق. وتتم المتابعة بـ `page` و`next`، وليس بـ `cursor`.
- المعاملات: `by?: "day"|"week", page?: int, period?: int, place?: string`
  - `by`: هل يمثل كل عمود يومًا أم أسبوعًا.
  - `page`: الرقم الموجود في `next` من الإجابة السابقة. الأول هو 0.
  - `period`: أي فترة: 0 تبدأ الآن، و1 هي التالية. والفترة 14 يومًا أو 8 أسابيع.
  - `place`: هذه فقط: `project:<ID>` أو `team:<ID>` أو `department:<ID>`، تفصل بينها فواصل.
- الإجابة: 200 `{count: int, from: date, minutes_a_week: int, next: int|null, people: {can_set_hours: boolean, cells: {available: int, date: date, other: int, planned: int}[], hours_per_week: number|null, person: {display_name: string, id: uuid}, undated: int, unestimated: int}[], to: date, today: date}`

`PUT /workload/work-items/{work_item_id}` نقل عنصر عمل في عبء العمل إلى تواريخ أخرى أو شخص آخر.
- يلزم: time:write + work:write
- في `previous` ما قُرئ من `assignee_ids` و`start_date` و`target_date`، وإلا فالإجابة `409` مع `stale`. و`assignee_ids` يستبدل الجميع.
- المحتوى: `{assignee_ids: uuid[], start_date: date|null, target_date: date|null, previous: {assignee_ids: uuid[], start_date: date|null, target_date: date|null}}`
- الإجابة: 200 `WorkloadWorkItemRow`

`GET /workload/people/{user_id}` قائمة عناصر العمل التي يتكون منها عبء عمل شخص في فترة ما.
- يلزم: time:read + work:read
- المعاملات: `from: date, place?: string, to: date`
  - `from`: أول يوم.
  - `place`: هذه فقط: `project:<ID>` أو `team:<ID>` أو `department:<ID>`، تفصل بينها فواصل.
  - `to`: آخر يوم، على ألا تزيد الفترة على 7 أيام.
- الإجابة: 200 `{other: int, tasks: {assignees: uuid[], can_change: boolean, estimate: int, id: uuid, logged: int, minutes: int, name: string, project_id: uuid, project_identifier: string, sequence_id: int, start_date: date|null, target_date: date|null}[]}`

`GET /workload/places` قائمة الأقسام والفرق والمشاريع التي يمكن تصفية عبء العمل حسبها.
- يلزم: time:read + work:read
- الإجابة: 200 `{departments: {id: uuid, label: string}[], projects: {id: uuid, label: string}[], teams: {id: uuid, label: string}[]}`

`GET /workload/without-dates` قائمة عناصر العمل المفتوحة التي لا تُحسب في عبء العمل لأنها بلا تاريخ استحقاق.
- يلزم: time:read + work:read
- تتم المتابعة بـ `page` و`next`، وليس بـ `cursor`.
- المعاملات: `page?: int, place?: string`
  - `page`: الرقم الموجود في `next` من الإجابة السابقة. الأول هو 0.
  - `place`: هذه فقط: `project:<ID>` أو `team:<ID>` أو `department:<ID>`، تفصل بينها فواصل.
- الإجابة: 200 `{count: int, next: int|null, tasks: WorkloadWorkItemRow[]}`

`GET /workload/without-estimate` قائمة عناصر العمل المفتوحة التي لا تزيد عبء العمل لأنها بلا جهد مقدّر.
- يلزم: time:read + work:read
- تتم المتابعة بـ `page` و`next`، وليس بـ `cursor`.
- المعاملات: `page?: int, place?: string`
  - `page`: الرقم الموجود في `next` من الإجابة السابقة. الأول هو 0.
  - `place`: هذه فقط: `project:<ID>` أو `team:<ID>` أو `department:<ID>`، تفصل بينها فواصل.
- الإجابة: 200 `{count: int, next: int|null, tasks: WorkloadWorkItemRow[]}`

### الاجتماعات

`GET /meetings/{meeting_id}/notes` ملاحظات الاجتماع مع ما يتبعه من أعمال.
- يلزم: meetings:read
- الإجابة: 200 `Note`

`PUT /meetings/{meeting_id}/notes` تعديل ملاحظات الاجتماع.
- يلزم: meetings:write
- يُرسل `revision` كما قُرئ، وإلا فالإجابة `409`. وتُستبدل كل النصوص و`actions`، ويُنشأ `id` لكل عمل جديد من جهتك. وهذا لمنظّم الاجتماع وحده.
- المحتوى: `{revision: int, description: string, agenda: string, outcomes: string, actions: {id: uuid, text: string}[]}`
- الإجابة: 200 `Note`

`GET /meetings/calendar` قائمة اجتماعاتك بين تاريخين، مع التقاويم التي تتم مشاركتها معك.
- يلزم: meetings:read
- المعاملات: `end: datetime, start: datetime, limit?, cursor?`
  - `end`: حتى هذه اللحظة، بعد `start` بـ 93 يومًا على الأكثر.
  - `start`: من هذه اللحظة، مع فارق التوقيت.
- الإجابة: 200 `Page<Calendar> & {open_tasks: {[key]: int}, shared_by: {id: uuid, name: string}[], shared_with: {id: uuid, name: string}[]}`

`POST /meetings/calendar` إضافة اجتماع شخصي إلى تقويمك.
- يلزم: meetings:write
- يُنشأ `id` (وهو UUID) من جهتك: عند الإرسال مرة أخرى بالمعرّف نفسه لا يُنشأ شيء وتكون الإجابة `200`.
- المحتوى: `{id: uuid, title: string, starts_at: string, ends_at: string, place?: string, join_url?: string, attendee_ids?: uuid[]}`
- مثال: `{"id": "5f0c3a52-6d1e-4c1e-9a53-0d2f6f8f7a11", "title": "Weekly", "starts_at": "2026-05-25T09:00:00+03:00", "ends_at": "2026-05-25T09:30:00+03:00"}`
- الإجابة: 200 `Calendar` / 201 `Calendar`

`PUT /meetings/calendar/{meeting_id}` تعديل اجتماع شخصي في تقويمك.
- يلزم: meetings:write
- المحتوى: `{id?: uuid, title: string, starts_at: string, ends_at: string, place?: string, join_url?: string, attendee_ids?: uuid[]}`
- الإجابة: 200 `Calendar`

`DELETE /meetings/calendar/{meeting_id}` حذف اجتماع شخصي من تقويمك.
- يلزم: meetings:write
- الإجابة: 204

`POST /meetings/calendly/read-now` قراءة حسابك في Calendly الآن بدل انتظار الموعد التالي.
- يلزم: meetings:write
- الإجابة: 200 `{account: string, connected: boolean, following: int, last_ok_at: datetime, problem: {code: string, message: string}|null, state: string}`

`GET /meetings/ended` قائمة اجتماعاتك التي انتهت خلال آخر 30 يومًا وما زالت مفتوحة.
- يلزم: meetings:read
- 10 على الأكثر، الأحدث أولًا. و`more` عدد الباقي.
- الإجابة: 200 `{meetings: {done_state_id: uuid, ends_at: datetime, item_id: uuid, name: string, no_show: string, not_held_state_id: uuid, project_id: uuid, project_identifier: string, sequence_id: int, starts_at: datetime}[], more: int}`

`POST /meetings/ended/{work_item_id}` الإبقاء على اجتماع منتهٍ مفتوحًا، أو تأجيل السؤال عنه.
- يلزم: meetings:write
- مع `later` يتكرر السؤال بعد يوم، ومع `keep_open` لا يتكرر. وللإغلاق تُعدّل حالة عنصر العمل.
- المحتوى: `{answer: "later"|"keep_open"}`
- الإجابة: 204

`GET /meetings/meta` معرفة إن كان هناك اجتماع في أي مشروع متاح لك.
- يلزم: meetings:read
- الإجابة: 200 `{in_use: boolean, type_id: uuid}`

`GET /meetings/people` البحث عن أشخاص لاجتماع، أو عمّن يشاركك تقويمه.
- يلزم: meetings:read
- 250 شخصًا على الأكثر.
- المعاملات: `calendars?: "1", q?: string, limit?, cursor?`
  - `calendars`: مع `1` أنت والأشخاص الذين يشاركون تقاويمهم معك.
  - `q`: كلمات موجودة في الاسم.
- الإجابة: 200 `Page<{id: uuid, name: string}>`

`POST /meetings/read` الوقت والمكان والمشاركون لعدة اجتماعات.
- يلزم: meetings:read
- في `ids` معرّفات عناصر عمل، حتى 200. وما ليس اجتماعًا غير موجود في الإجابة.
- المحتوى: `{ids: uuid[]}`
- الإجابة: 200 `{meetings: {[key]: Meeting}}`

`PUT /meetings/shares/{viewer_id}` مشاركة تقويمك مع شخص.
- يلزم: meetings:write
- الإجابة: 204

`DELETE /meetings/shares/{viewer_id}` إنهاء مشاركة تقويمك مع شخص.
- يلزم: meetings:write
- الإجابة: 204

`PUT /work-items/{work_item_id}/meeting` تحويل عنصر عمل إلى اجتماع، أو تعديل وقته ومكانه ورابطه والمشاركين فيه.
- يلزم: meetings:write + work:write
- يلزم في المرة الأولى إرسال `starts_at` و`ends_at`، وبينهما 7 أيام على الأكثر. وبعد ذلك يبقى ما يُترك. و`people` هي القائمة كلها، حتى 50. ويتبعهما `start_date` و`target_date` لعنصر العمل. والاجتماع القادم من Calendly إجابته `409` مع `set_in_calendly`.
- المحتوى: `{starts_at?: datetime, ends_at?: datetime, place?: string, join_url?: string, people?: {name: string, email?: string}[]}`
- مثال: `{"starts_at": "2026-05-25T09:00:00+03:00", "ends_at": "2026-05-25T09:30:00+03:00", "place": "Room 2", "people": [{"name": "Sara", "email": "sara@example.com"}]}`
- الإجابة: 200 `Meeting`

`GET /work-items/{work_item_id}/meeting/notes` ملاحظات الاجتماع الذي يمثله عنصر العمل.
- يلزم: meetings:read + work:read
- الإجابة: 200 `Note`

`POST /meetings/{meeting_id}/notes/actions/{action_id}/task` تحويل عمل تابع من ملاحظات الاجتماع إلى مهمة.
- يلزم: meetings:write + work:write
- يعمل مرة واحدة لكل عمل تابع. وعند التكرار تكون الإجابة `200` ولا يُنشأ شيء.
- المحتوى: `{project_id: uuid, title: string, description?: string}`
- الإجابة: 200 `Note` / 201 `Note`

`GET /meetings/assigned` قائمة اجتماعاتك والطلبات التي عليك حلّها، لعرضها في تقويم.
- يلزم: meetings:read + requests:read + work:read
- تتم المتابعة بـ `page` ما دامت `has_more` هي `true`، وليس بـ `cursor`.
- المعاملات: `end: datetime, page?: int, shared?: "0"|"1", start: datetime`
  - `end`: حتى هذه اللحظة، بعد `start` بـ 93 يومًا على الأكثر.
  - `page`: يبدأ من 1. إذا كانت `has_more` هي `true` تُطلب الصفحة التالية.
  - `shared`: مع `1` تُضاف التقاويم التي يشاركها الآخرون معك.
  - `start`: من هذه اللحظة، مع فارق التوقيت.
- الإجابة: 200 `{has_more: boolean, meetings: Calendar[], requests: {id: uuid, number: string, opened_at: datetime|null, start_date: date|null, target_date: date|null, title: string}[]}`

`GET /settings/meetings` إعداد الاجتماعات وCalendly في المؤسسة.
- يلزم: meetings:read + organization:read
- الإجابة: 200 `{calendly: {account: string, connected_at: datetime, following: int, state: string, status: {counts: {cancelled: int, changed: int, created: int, ended: int, left: int, moved: int|null, same: int, waiting: int}, last_ok_at: datetime, last_try_at: datetime, state: string}, token_set: boolean}, interval_minutes: int, window_days: int}`

`GET /settings/meetings/calendly/event-types` قائمة أنواع المواعيد في حساب Calendly الخاص بالمؤسسة.
- يلزم: meetings:read + organization:read
- إذا لم تكن `problem` هي `null` فقد تعذرت قراءة Calendly، ولا تظهر إلا الروابط المحفوظة.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<EventType> & {problem: {code: string, message: string}|null, projects: {id: uuid, label: string}[]}`

`PUT /settings/meetings/calendly/links` تحديد المشروع الذي تُضاف إليه اجتماعات نوع من المواعيد.
- يلزم: meetings:write + organization:write
- قيمة `event_type` هي `uri` من القائمة، و`project: null` يزيل الربط.
- المحتوى: `{event_type: string, project: uuid|null}`
- الإجابة: 200 `EventType`

`POST /settings/meetings/calendly/read-now` قراءة حساب Calendly الخاص بالمؤسسة الآن.
- يلزم: meetings:write + organization:write
- تقرأ مهمة خلفية بعد قليل، ويظهر ذلك في `calendly.status` من `GET /settings/meetings`. وخلال دقيقة من القراءة السابقة تكون الإجابة `429` مع `too_soon`.
- الإجابة: 202

### القوالب

`GET /templates` قائمة القوالب الظاهرة لك، ومعها مسوداتك.
- يلزم: templates:read
- القالب الذي لم يُنشر قط لا يمكن استخدامه: توضح ذلك `can.use`.
- المعاملات: `kind?: string, order?: "recent"|"name"|"uses", origin?: "mine"|"shared"|"examples"|"repeating", project?: uuid, q?: string, limit?, cursor?`
  - `kind`: هذا النوع فقط.
  - `order`: ما يأتي أولًا: المستخدمة حديثًا، أو حسب الاسم، أو الأكثر استخدامًا.
  - `origin`: أي منها: قوالبك، أو المشتركة معك، أو الأمثلة، أو ما أُعدّ للعمل المتكرر.
  - `project`: قوالب هذا المشروع تأتي أولًا.
  - `q`: كلمات موجودة في الاسم.
- الإجابة: 200 `Page<{can: {change: boolean, delete: boolean, hide: boolean, share: boolean, use: boolean}, counts: {cycles?: int, items?: int, links?: int, modules?: int, variables?: int}, created_at: datetime, description: {ar: string, en: string, label: string}, example: boolean, has_draft: boolean, hidden: boolean, id: uuid, kind: string, last_used_at: datetime|null, logo_props: object, mine: boolean, name: {ar: string, en: string, label: string}, owner: {display_name: string, id: uuid}|null, schedules: int, sharing: {audience: {id: uuid, kind: string, label: string}[], places: {id: uuid, kind: string, label: string}[], reach: {everyone: boolean, people: int, places: int}|null, state: string}, uses: int, version: {number: int, published_at: datetime}|null}>`

`POST /templates` إنشاء قالب، كمسودة.
- يلزم: templates:write
- يكون القالب فارغًا. ويُملأ بـ `PATCH /templates/{template_id}` ويُنشر قبل استخدامه.
- المحتوى: `{kind: "work_item"|"cycle"|"project", name: {en?: string, ar?: string}, description?: {en?: string, ar?: string}, logo_props?: object}`
- الإجابة: 201 `Template`

`GET /templates/orphans` قائمة القوالب المشتركة التي لم يعد مالكها يعمل هنا.
- يلزم: templates:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{audience: int, id: uuid, kind: string, last_used_at: datetime|null, name: {ar: string, en: string, label: string}, owner: {display_name: string, id: uuid}, places: int, uses: int}>`

`POST /templates/rules/check` التحقق من قاعدة واحدة لشرط أو تاريخ وبيان الخطأ فيها.
- يلزم: templates:read
- المحتوى: `{rule: string, variables?: {key: string, type: "text"|"long_text"|"number"|"money"|"date"|"person"|"choice"|"yes_no", currency?: string, name?: {en?: string, ar?: string}}[], items?: int[], cycles?: any[], sample?: {today?: date, start?: date, values?: object, dates?: {[key]: date}}, wants?: "date"|"any"}`
- الإجابة: 200 `{canonical: string|null, depends_on: {id: string, kind: string}[], errors: {code: string, from: int, message: string|null, to: int}[], ok: boolean, result: string|null, sentence: string|null}`

`GET /templates/{template_id}` قالب واحد مع كل ما ينشئه.
- يلزم: templates:read
- `payload` هو الإصدار المنشور. ولا يظهر `draft` و`draft_rev` إلا لمن يمكنه التعديل.
- المعاملات: `version?: int`
  - `version`: إصدار سابق برقمه. ومن دونه الأحدث.
- الإجابة: 200 `Template`

`PATCH /templates/{template_id}` تعديل اسم القالب أو وصفه أو أيقونته أو مسودته.
- يلزم: templates:write
- مع `draft` يُرسل `draft_rev` كما قُرئ، وإلا فالإجابة `409` مع `stale_draft`. ويُستبدل `draft` كاملًا ولا يسري إلا بعد النشر.
- المحتوى: `{name?: {en?: string, ar?: string}, description?: {en?: string, ar?: string}, logo_props?: object, draft?: object, draft_rev?: int}`
- الإجابة: 200 `Template`

`DELETE /templates/{template_id}` حذف القالب مع بقاء ما أُنشئ منه.
- يلزم: templates:write
- إذا كان عمل متكرر يستخدمه فالإجابة `409` مع `used_by_schedule`.
- المعاملات: `pause_schedules?: "1"`
  - `pause_schedules`: مع `1` يُحذف القالب حتى إذا كان عمل متكرر يستخدمه، ويتوقف ذلك العمل مؤقتًا.
- الإجابة: 204

`POST /templates/{template_id}/duplicate` إنشاء نسخة من القالب تكون ملكًا لك.
- يلزم: templates:write
- الإجابة: 201 `Template`

`PUT /templates/{template_id}/hidden` إخفاء قالب من الأمثلة عن الجميع، أو إظهاره من جديد.
- يلزم: templates:write
- المحتوى: `{hidden: boolean}`
- الإجابة: 200 `{hidden: boolean, id: uuid}`

`PUT /templates/{template_id}/owner` نقل ملكية قالب غادر مالكه إلى شخص آخر.
- يلزم: templates:write
- المحتوى: `{owner: uuid}`
- الإجابة: 200 `{id: uuid, owner: {display_name: string, id: uuid}}`

`POST /templates/{template_id}/publish` نشر مسودة القالب كإصداره التالي.
- يلزم: templates:write
- الإجابة: 201 `{version: {number: int, published_at: datetime}}`

`PUT /templates/{template_id}/sharing` تعديل الأشخاص والأماكن التي تتم مشاركة القالب معها.
- يلزم: templates:write
- `audience` و`places` قائمتان كاملتان. والفارغتان تنهيان المشاركة.
- المحتوى: `{audience: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[], places: {kind: "organization"|"department"|"folder"|"project", id?: uuid}[]}`
- الإجابة: 200 `Template`

`GET /templates/{template_id}/versions` قائمة إصدارات القالب، من الأحدث إلى الأقدم.
- يلزم: templates:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{counts: {cycles: int, items: int, links: int, modules: int, variables: int}, current: boolean, number: int, published_at: datetime, published_by: {display_name: string, id: uuid}}>`

`POST /templates/{template_id}/versions/{number}/restore` جعل إصدار سابق من القالب مسودته.
- يلزم: templates:write
- يستبدل المسودة الحالية، ولا تسري إلا بعد النشر.
- المحتوى: `{draft_rev?: int}`
- الإجابة: 200 `Template`

`POST /templates/from` إنشاء قالب من عنصر عمل أو دورة أو مشروع.
- يلزم: templates:write + work:write
- يكون القالب خاصًا ومنشورًا على الفور.
- المعاملات: `preview?: "1"`
  - `preview`: مع `1` يُعرض ما سيكون في القالب من دون إنشاء شيء.
- المحتوى: `{source: {kind: "work_item"|"cycle"|"project", id: uuid}, name?: {en?: string, ar?: string}, people_as_variables?: boolean, for_schedule?: boolean}`
- مثال: `{"source": {"kind": "project", "id": "<ID>"}, "name": {"en": "Client project", "ar": "مشروع عميل"}, "people_as_variables": true}`
- الإجابة: 200 `{counts: {cycles: int, items: int, links: int, modules: int, variables: int}, left_out: {count: int, label: string, what: string}[], never_saved: string}` / 201 `{can: {change: boolean, delete: boolean, hide: boolean, share: boolean, use: boolean}, counts: {cycles: int, items: int, links: int, modules: int, variables: int}, created_at: datetime, description: {ar: string, en: string, label: string}, draft: object|null, draft_rev: int, example: boolean, has_draft: boolean, hidden: boolean, id: uuid, kind: string, last_used_at: datetime|null, left_out: any[], logo_props: object, mine: boolean, name: {ar: string, en: string, label: string}, named_people: {id: uuid, display_name: string}[], never_saved: string, owner: {display_name: string, id: uuid}, payload: object, schedules: int, sharing: {audience: {kind: string, id: uuid, label: string}[], places: any[], reach: {everyone: boolean, people: int, places: int}, state: string}, source_project: {id: uuid, name: string}, uses: int, version: {number: int, published_at: datetime}}`

`POST /templates/{template_id}/preview` عرض ما سينشئه القالب دون إنشاء شيء.
- يلزم: templates:read + work:read
- يلزم إرسال `target.project` ما لم يكن القالب ينشئ مشروعًا. و`detail` رقم الصف، من 0، المطلوب عرضه كاملًا.
- المحتوى: `{version?: int|string, target: {project?: uuid, department?: uuid, folder?: uuid, kind?: "project"|"list"}, rows: {start?: date|null, values?: object, project?: TemplateProject}[], cells?: "values"|"text", detail?: int|null, create_labels?: boolean}`
- الإجابة: 200 `{plan: Plan|null, rows: {counts: {cycles: int, items: int, links: int, modules: int}, left_out: any[], ok: boolean, problems: any[], top: {due: date|null, kind: string, start: date|null, title: string}}[]}`

`POST /templates/{template_id}/runs` إنشاء العمل الذي يصفه القالب.
- يلزم: templates:write + work:write
- الإجابة `201` تعني الاكتمال. و`202` تعني أن مهمة خلفية تنشئه: يُقرأ `GET /template-runs/{run_id}` حتى لا تكون `state` هي `queued` أو `running`. ويلزم إرسال `target.project` ما لم يكن القالب ينشئ مشروعًا. الحد 100 صف لعناصر العمل، و50 للدورات، و20 للمشاريع، و5,000 عنصر عمل إجمالًا.
- الترويسات: `Idempotency-Key`. أي نص جديد لكل عمل مطلوب. الاستدعاء الثاني بالنص نفسه لا يغيّر شيئًا ويعطي إجابة الأول.
- المحتوى: `{version?: int|string, target: {project?: uuid, department?: uuid, folder?: uuid, kind?: "project"|"list"}, rows: {start?: date|null, values?: object, project?: TemplateProject}[], cells?: "values"|"text", create_labels?: boolean}`
- مثال: `{"target": {"project": "<ID>"}, "rows": [{"values": {"client": {"value": "North Trading"}}}]}`
- الإجابة: 201 `Run` / 202 `Run`

`GET /template-runs` قائمة عمليات تشغيل القوالب التي بدأتها خلال آخر 30 يومًا، الأحدث أولًا.
- يلزم: templates:read + work:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{can_undo: boolean, created_at: datetime, done: int, failed: int, finished_at: datetime|null, id: uuid, kind: string, state: string, template: {id: uuid, label: string}, total: int, undo_until: datetime|null, version: int}>`

`GET /template-runs/{run_id}` تقدّم تشغيل القالب وما أنشأه.
- يلزم: templates:read + work:read
- الإجابة: 200 `Run`

`POST /template-runs/{run_id}/retry` إعادة إنشاء الصفوف التي فشلت في تشغيل قالب.
- يلزم: templates:write + work:write
- في `rows` الصفوف التي فشلت حسب `position`، ومع كل صف قيمه كلها في `values`. ومعنى `202` كما في التشغيل الجديد.
- المحتوى: `{rows: {position: int, start?: date|null, values?: object, project?: TemplateProject}[], cells?: "values"|"text"}`
- الإجابة: 200 `Run`

`POST /template-runs/{run_id}/undo` حذف ما أنشأه تشغيل القالب، ما عدا ما غيّره أحد بعده.
- يلزم: templates:write + work:write
- ممكن حتى `undo_until`، أي 24 ساعة بعد الانتهاء، ثم تكون الإجابة `409` مع `undo_closed`.
- الإجابة: 200 `Run`

`GET /template-schedules` قائمة العمل المتكرر: الخاص بك، أو الخاص بمشروع.
- يلزم: templates:read + work:read
- المعاملات: `project?: uuid, work_item?: uuid, limit?, cursor?`
  - `project`: العمل المتكرر في هذا المشروع بدلًا من عملك.
  - `work_item`: العمل المتكرر الذي ينتمي إليه عنصر العمل هذا.
- الإجابة: 200 `Page<TemplateSchedule>`

`POST /template-schedules` إعداد عمل متكرر من قالب أو عنصر عمل.
- يلزم: templates:write + work:write
- يُرسل إما `template` أو `work_item`، وإما `repeat` أو `after_done_days`. وفي `repeat.days` يكون 0 يوم الاثنين. ولا يكون `start_on` في الماضي.
- المحتوى: `TemplateScheduleBody`
- مثال: `{"template": "<ID>", "project": "<ID>", "repeat": {"unit": "week"}, "values": {"client": {"value": "North Trading"}}}`
- الإجابة: 201 `TemplateSchedule`

`POST /template-schedules/preview` عرض ما ستنشئه الجولة الأولى من العمل المتكرر، دون إنشاء شيء.
- يلزم: templates:read + work:read
- المحتوى: `TemplateScheduleBody`
- الإجابة: 200 `{plan: Plan, rows: {counts: {cycles: int, items: int, links: int, modules: int}, left_out: any[], ok: boolean, problems: any[], top: {due: date|null, kind: string, start: date|null, title: string}}[]}`

`GET /template-schedules/{schedule_id}` خطة واحدة من العمل المتكرر.
- يلزم: templates:read + work:read
- الإجابة: 200 `TemplateSchedule`

`PATCH /template-schedules/{schedule_id}` تعديل العمل المتكرر أو إيقافه مؤقتًا أو متابعته.
- يلزم: templates:write + work:write
- قيمة `state` هي `on` أو `paused`. وقيمة `repeat` الجديدة تنهي `after_done_days`، والعكس.
- المحتوى: `{template?: uuid, work_item?: uuid|null, project?: uuid, repeat?: {unit: "day"|"week"|"month"|"year", every?: int, days?: int[]}|null, after_done_days?: int|null, ahead_days?: int, values?: {[key]: object}, start_on?: date|null, ends_on?: date|null, state?: "on"|"paused", resume_as_me?: boolean}`
- الإجابة: 200 `TemplateSchedule`

`DELETE /template-schedules/{schedule_id}` حذف خطة عمل متكرر مع بقاء العمل الذي أنشأته.
- يلزم: templates:write + work:write
- الإجابة: 204

`POST /template-schedules/{schedule_id}/run-now` إنشاء الجولة التالية من العمل المتكرر الآن.
- يلزم: templates:write + work:write
- لا تُنشأ الجولة مرة أخرى في موعدها.
- الإجابة: 200 `TemplateSchedule`

`POST /made-from/read` معرفة القوالب التي أُنشئت منها عناصر العمل والدورات والمشاريع.
- يلزم: templates:read + work:read
- 200 معرّف على الأكثر في القوائم الثلاث معًا.
- المحتوى: `{work_items?: uuid[], cycles?: uuid[], projects?: uuid[]}`
- الإجابة: 200 `{made: {[key]: {at: datetime, by: {display_name: string, id: uuid}, template: {id: uuid, label: string}|null, version: int|null}}}`

`GET /projects/{project_id}/imports` قائمة عمليات الاستيراد التي بدأتها إلى المشروع، الجارية أو المنتهية خلال يوم.
- يلزم: templates:read + work:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Import>`

`POST /projects/{project_id}/imports` إرسال ملف CSV أو Excel وعرض عناصر العمل التي ستنتج عنه.
- يلزم: templates:write + work:write
- حد الملف 10 ميغابايت و5,000 صف و100 عمود. لا تُنشأ عناصر عمل بعد، ويُحفظ الملف 24 ساعة.
- المحتوى: multipart/form-data `{file: string}`
- الإجابة: 201 `ProjectImport`

`GET /projects/{project_id}/imports/{import_id}` تقدّم عملية استيراد.
- يلزم: templates:read + work:read
- الإجابة: 200 `Import`

`GET /projects/{project_id}/imports/{import_id}/problems` تنزيل مشكلات الاستيراد بصيغة CSV.
- يلزم: templates:read + work:read
- الإجابة: 200 text/csv

`POST /projects/{project_id}/imports/{import_id}/review` عرض ما سينشئه الاستيراد باختيارات أخرى لأعمدته.
- يلزم: templates:write + work:write
- يكون `columns` بصيغة `{"0": "<key from fields>"}` حسب موضع العمود. وتُرسل كل الاختيارات في كل مرة. وبعد البدء تكون الإجابة `409` مع `import_started`.
- المحتوى: `{sheet?: string|null, encoding?: "utf-8"|"utf-16"|"windows-1256"|"windows-1252"|null, separator?: ","|";"|"\t"|"|"|null, columns?: {[key]: string}|null, dates?: {[key]: "dmy"|"mdy"}, values?: {[key]: {[key]: string}}}`
- الإجابة: 200 `ProjectImport`

`POST /projects/{project_id}/imports/{import_id}/start` بدء الاستيراد.
- يلزم: templates:write + work:write
- تُرسل `columns` و`dates` و`values` من جديد كما في آخر مراجعة. وإذا كانت في الصفوف مشكلات يلزم `leave_out: true`. ويستمر العمل في الخلفية: يُقرأ الاستيراد حتى تصبح `state` هي `done`. استيراد واحد لكل شخص في الوقت نفسه.
- المحتوى: `{sheet?: string|null, encoding?: "utf-8"|"utf-16"|"windows-1256"|"windows-1252"|null, separator?: ","|";"|"\t"|"|"|null, columns?: {[key]: string}|null, dates?: {[key]: "dmy"|"mdy"}, values?: {[key]: {[key]: string}}, leave_out?: boolean, automations?: boolean}`
- الإجابة: 200 `Import`

`POST /projects/{project_id}/imports/{import_id}/undo` حذف عناصر العمل التي أنشأها الاستيراد ولم يغيّرها أحد بعده.
- يلزم: templates:write + work:write
- ممكن حتى `undo_until` فقط، أي 24 ساعة بعد الانتهاء. ويستمر العمل في الخلفية: يُقرأ الاستيراد حتى تصبح `state` هي `undone`. وفي `kept` ما بقي.
- الإجابة: 200 `Import`

### الأتمتة

`GET /automation/examples` قائمة الأمثلة التي يمكن أن تبدأ منها أتمتة.
- يلزم: automations:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{graph: {edges: {from: string, port: string, to: string}[], nodes: Node[]}, group: string, key: string, needs: string[], places: string[], steps: string[], text: string, title: string}>`

`GET /automation/rules` قائمة عمليات الأتمتة في مكان ما، أو كل ما تديره منها.
- يلزم: automations:read
- الصفوف التي فيها `flow: true` تخص `/automation/flows/{flow_id}`، وغيرها أتمتة قصيرة تُعدّل في `/automation/rules/{rule_id}`.
- المعاملات: `department?: uuid, project?: uuid, limit?, cursor?`
  - `department`: القسم المقصود بعمليات الأتمتة. إما هذا أو `project`.
  - `project`: المشروع المقصود بعمليات الأتمتة.
- الإجابة: 200 `Page<Rule>`

`GET /automation/flows/{flow_id}` أتمتة واحدة مع خطواتها.
- يلزم: automations:read
- الإجابة: 200 `Flow`

`GET /automation/flows/{flow_id}/versions` قائمة إصدارات الأتمتة.
- يلزم: automations:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{at: datetime, by: {display_name: string, id: uuid}, live: boolean, number: int}>`

`GET /automation/catalogue` قائمة المشغِّلات والخطوات الممكنة في الأتمتة، مع حقولها.
- يلزم: automations:read + work:read + requests:read + forms:read
- من دون مكان يكون للمؤسسة كلها.
- المعاملات: `department?: uuid, project?: uuid`
  - `department`: القسم المقصود بعمليات الأتمتة. إما هذا أو `project`.
  - `project`: المشروع المقصود بعمليات الأتمتة.
- الإجابة: 200 `{groups: {key: string, label: string}[], steps: {about: string|null, available: boolean, effect: string, fields: {assignable: boolean, default: boolean|int|{amount?: int, day?: int, every?: string, everywhere?: boolean, step?: int, time?: string, unit?: string, weekdays?: int[], workdays_only?: boolean}|string|null, emails: boolean, help: string|null, item_fields: {assignable: boolean, default: string|null, emails: boolean, help: string|null, item_fields: {assignable: boolean, default: string|null, emails: boolean, help: string|null, item_fields: any[], key: string, label: string, max: int|null, min: null, options: {label: string, value: string}[], required: boolean, shown_if: null, source: null, templated: boolean, type: string}[], key: string, label: string, max: int|null, min: int|null, options: {label: string, value: string}[], required: boolean, shown_if: {about?: string[]|string, any_status?: boolean, body?: string, method?: string[], mode?: string[]|string}|null, source: any, templated: boolean, type: string}[], key: string, label: string, max: int|null, min: int|null, options: {label: string, value: string}[], required: boolean, shown_if: {about?: string[]|string, any_status?: boolean, body?: string, method?: string[], mode?: string[]|string}|null, source: string|null, templated: boolean, type: string}[], group: string, icon: string, kind: string, label: string, ports: {key: string, label: string}[], ports_from: string|null, sample: object, text: string, trigger: boolean, why: {code: string, message: string|null}|null}[]}`

`GET /automation/options` قائمة ما تتيحه حقول الخطوة، مثل الحالات والأشخاص وأنواع الطلبات.
- يلزم: automations:read + work:read + requests:read + forms:read
- من دون مكان تظهر فقط المشاريع والأقسام التي تدير أتمتتها. ومع مكان تظهر `triggers` و`actions` و`states` و`people` و`fields` الخاصة به.
- المعاملات: `department?: uuid, project?: uuid`
  - `department`: القسم المقصود بعمليات الأتمتة. إما هذا أو `project`.
  - `project`: المشروع المقصود بعمليات الأتمتة.
- الإجابة: 200 `{actions?: {kind: string, label: string, params: object}[], departments?: {id: uuid, name: string}[], fields?: {editable: boolean, id: uuid, key: string, name: string, options: {id: uuid, name: string}[], type: string}[], people?: {assignable: boolean, display_name: string, id: uuid}[], projects: {id: uuid, name: string}[], states?: {group: string, id: uuid, name: string}[], triggers?: {kind: string, label: string, params: object}[], types?: {id: uuid, name: string}[]}`

`GET /automation/flows/{flow_id}/examples` قائمة عناصر عمل أو طلبات حديثة لتجربة الأتمتة بها.
- يلزم: automations:read + work:read + requests:read + forms:read
- 10 على الأكثر، ولا شيء لمشغّل لا يخص عنصر عمل أو طلبًا.
- المعاملات: `trigger: string, limit?, cursor?`
  - `trigger`: قيمة `id` لمشغّل موجود في `nodes` من المسودة.
- الإجابة: 200 `Page<{code: string, id: uuid, title: string}>`

`GET /automation/flows/{flow_id}/runs` قائمة عمليات تشغيل الأتمتة، من الأحدث إلى الأقدم.
- يلزم: automations:read + work:read + requests:read + forms:read
- التجارب موجودة أيضًا مع `source: "test"`. وتُحفظ عمليات التشغيل 90 يومًا.
- المعاملات: `status?: "running"|"waiting"|"done"|"failed"|"stopped"|"cancelled", limit?, cursor?`
  - `status`: عمليات التشغيل بهذه الحالة فقط.
- الإجابة: 200 `Page<AutomationRun>`

`GET /automation/rules/{rule_id}/runs` قائمة عمليات تشغيل أتمتة كلاسيكية، من الأحدث إلى الأقدم.
- يلزم: automations:read + work:read + requests:read + forms:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{depth: int, error: {code: string, message: string}|null, id: uuid, item: {id: uuid, ref: string}|null, outcome: string, rule_id: uuid, started_at: datetime}>`

`GET /automation/runs/{run_id}` تشغيل واحد للأتمتة، خطوة بخطوة.
- يلزم: automations:read + work:read + requests:read + forms:read
- `private: true` يعني أن التشغيل كان بصلاحيات شخص آخر، فيكون `input` و`output` فارغين.
- الإجابة: 200 `AutomationRun2`

`POST /automation/rules` إنشاء أتمتة كلاسيكية: مشغِّل واحد وشروط وإجراءات.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- قيمة `place` هي `{"project": "<ID>"}` أو `{"department": "<ID>"}`، مع 1 إلى 10 في `actions`. تكون متوقفة ما لم تكن `state` هي `on`، وتعمل بصلاحياتك.
- المحتوى: `{place: {project?: uuid, department?: uuid}, name: string, trigger: object, conditions?: object, actions: object[], state?: "on"|"paused"|"off"}`
- مثال: `{"place": {"project": "<ID>"}, "name": "Urgent work", "trigger": {"kind": "created"}, "conditions": {"priority": "urgent"}, "actions": [{"kind": "notify", "to": ["assignees"], "text": "Urgent"}], "state": "on"}`
- الإجابة: 201 `Rule`

`PATCH /automation/rules/{rule_id}` تعديل أتمتة كلاسيكية، أو تشغيلها أو إيقافها.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- تعمل بعد ذلك بصلاحياتك، و`conditions` و`actions` يستبدلان ما كان. ومن دون `state` تعود للعمل إذا كانت متوقفة بسبب الفشل.
- المحتوى: `{updated_at?: datetime, name?: string, trigger?: object, conditions?: object, actions?: object[], state?: "on"|"paused"|"off"}`
- الإجابة: 200 `Rule`

`DELETE /automation/rules/{rule_id}` حذف أتمتة كلاسيكية.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- الإجابة: 204

`POST /automation/flows` إنشاء أتمتة من عدة خطوات، كمسودة.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- من دون `place` تكون للمؤسسة كلها. و`example` قيمة `key` من `GET /automation/examples`. ولا تعمل إلا بعد النشر.
- المحتوى: `{place?: {project?: uuid, department?: uuid}, name?: string, description?: string, graph?: {nodes: AutomationNode[], edges: {from: string, port: string, to: string}[]}, example?: string}`
- مثال: `{"place": {"project": "<ID>"}, "name": "Write when done", "graph": {"nodes": [{"id": "n1", "kind": "task_status_changed", "x": 0, "y": 0, "params": {"from": [], "to": ["group:completed"]}}, {"id": "n2", "kind": "send_email", "x": 260, "y": 0, "params": {"to": ["creator", {"person": "<ID>"}, "client@example.com"], "subject": "Done: {{ trigger.task.title }}", "text": "It was finished on {{ today }}."}}], "edges": [{"from": "n1", "port": "next", "to": "n2"}]}}`
- الإجابة: 201 `Flow`

`PATCH /automation/flows/{flow_id}` تعديل مسودة الأتمتة.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- يُرسل `updated_at` كما قُرئ آخر مرة، وإلا فالإجابة `409` مع `changed_meanwhile`. و`graph` يستبدل المسودة كلها. ويبقى العامل كما هو حتى النشر.
- المحتوى: `{updated_at: datetime, name?: string, description?: string, graph?: {nodes: AutomationNode[], edges: {from: string, port: string, to: string}[]}}`
- الإجابة: 200 `Flow`

`DELETE /automation/flows/{flow_id}` حذف الأتمتة.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- الإجابة: 204

`POST /automation/flows/{flow_id}/publish` نشر مسودة الأتمتة لتعمل من الآن فصاعدًا.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- يلزم `updated_at` كما قُرئ آخر مرة. وتعمل الأتمتة بعد ذلك ما لم تكن `state` هي `off`، وتكون بصلاحياتك. وإذا نقص شيء تأتي `has_problems` مع `problems`.
- المحتوى: `{updated_at: datetime, state?: "on"|"off"}`
- مثال: `{"updated_at": "2026-05-25T09:00:00.123456Z"}`
- الإجابة: 200 `Flow`

`POST /automation/flows/{flow_id}/run` تشغيل الأتمتة يدويًا.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- ممكن فقط ما دامت الأتمتة تعمل ولها مشغّل `manual`، وإلا فالإجابة `409` مع `not_by_hand`. وفي `input` قيم `inputs` لذلك المشغّل. وتتم المتابعة بـ `GET /automation/runs/{run_id}`.
- المحتوى: `{trigger?: string, input?: object}`
- مثال: `{"input": {"name": "Omar", "first_day": "2026-06-01"}}`
- الإجابة: 201 `AutomationRun`

`POST /automation/flows/{flow_id}/state` تشغيل الأتمتة أو إيقافها.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- قيمة `state` هي `on` أو `paused` أو `off`. ولا يمكن تشغيل أتمتة غير منشورة.
- المحتوى: `{state: "on"|"paused"|"off", updated_at?: datetime}`
- مثال: `{"state": "paused"}`
- الإجابة: 200 `Flow`

`POST /automation/flows/{flow_id}/test` تشغيل مسودة الأتمتة كتجربة، دون تغيير شيء ما لم يُطلب ذلك.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- يلزم `updated_at` كما قُرئ آخر مرة، و`item` من `GET /automation/flows/{flow_id}/examples` إذا كان المشغّل يخص عنصر عمل أو طلبًا. ومع `preview: false` تتغير الأشياء فعلًا. والنتيجة في `GET /automation/runs/{run_id}`.
- المحتوى: `{updated_at: datetime, preview?: boolean, trigger?: string, until?: string, item?: uuid, input?: object}`
- الإجابة: 201 `AutomationRun`

`POST /automation/flows/{flow_id}/versions/{number}/restore` جعل إصدار سابق من الأتمتة مسودتها.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- يلزم `updated_at` كما قُرئ آخر مرة. ولا يعمل الإصدار المستعاد إلا بعد النشر.
- المحتوى: `{updated_at: datetime}`
- الإجابة: 200 `Flow`

`POST /automation/runs/{run_id}/again` إعادة تشغيل الأتمتة بما شغّلها أول مرة.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- ينشئ تشغيلًا جديدًا له `id` خاص، بالإصدار المنشور الآن. فقط لعمليات التشغيل التي كانت بصلاحياتك.
- الإجابة: 201 `AutomationRun`

`POST /automation/runs/{run_id}/cancel` إيقاف تشغيل للأتمتة لم ينته بعد.
- يلزم: automations:write + work:write + requests:write + approvals:write + docs:write + forms:write + people:write
- الإجابة: 200 `AutomationRun2`

### العملاء

`GET /clients` قائمة العملاء المتاحين لك.
- يلزم: clients:read
- المعاملات: `archived?: "1", limit?, cursor?`
  - `archived`: مع `1` يُضاف العملاء الموجودون في الأرشيف.
- الإجابة: 200 `Page<{archived_at: datetime|null, contacts: int, id: uuid, logo_url: string|null, name: string, projects: int}> & {can: string[]}`

`POST /clients` إضافة عميل.
- يلزم: clients:write
- المحتوى: `{name: string, notes?: string, contacts?: {name: string, role?: string, email?: email, phone?: string, note?: string}[]}`
- مثال: `{"name": "North Trading", "contacts": [{"name": "Omar", "email": "omar@example.com"}]}`
- الإجابة: 201 `Client`

`GET /clients/choices` قائمة العملاء الذين يمكن ربطهم بمشروع.
- يلزم: clients:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{archived_at: datetime|null, id: uuid, logo_url: string|null, name: string}>`

`GET /clients/{client_id}` عميل واحد مع جهات الاتصال ومشاريعه.
- يلزم: clients:read
- الإجابة: 200 `Client`

`PATCH /clients/{client_id}` تعديل بيانات عميل.
- يلزم: clients:write
- `contacts` يستبدل القائمة كلها.
- المحتوى: `{name?: string, notes?: string, contacts?: {name: string, role?: string, email?: email, phone?: string, note?: string}[]}`
- الإجابة: 200 `Client`

`DELETE /clients/{client_id}` حذف عميل ليست له مشاريع.
- يلزم: clients:write
- وإلا فالإجابة `409` مع `client_has_projects`.
- الإجابة: 204

`POST /clients/{client_id}/archive` أرشفة عميل.
- يلزم: clients:write
- الإجابة: 200 `Client`

`POST /clients/{client_id}/restore` إعادة عميل من الأرشيف.
- يلزم: clients:write
- الإجابة: 200 `Client`

`GET /projects/{project_id}/clients` قائمة عملاء المشروع.
- يلزم: clients:read
- الإجابة: 200 `{can: string[], clients: {archived_at: datetime|null, id: uuid, logo_url: string|null, name: string}[]}`

`PUT /projects/{project_id}/clients` تعديل عملاء المشروع.
- يلزم: clients:write
- `clients` يستبدل القائمة كلها. ولا يمكن إضافة عميل مؤرشف.
- المحتوى: `{clients: uuid[]}`
- الإجابة: 200 `{can: string[], clients: {archived_at: datetime|null, id: uuid, logo_url: string|null, name: string}[]}`

`GET /clients/{client_id}/logo` تنزيل شعار العميل.
- يلزم: clients:read + files:read
- الإجابة: 200 image/png

`PUT /clients/{client_id}/logo` إضافة شعار للعميل.
- يلزم: clients:write + files:write
- صورة أو SVG حتى 1 ميغابايت.
- المحتوى: multipart/form-data `{logo: string}`
- الإجابة: 200 `Client`

`DELETE /clients/{client_id}/logo` حذف شعار العميل.
- يلزم: clients:write + files:write
- الإجابة: 200 `Client`

`GET /projects/{project_id}/reports` قائمة تقارير العملاء في المشروع.
- يلزم: clients:read + work:read + time:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Report> & {can: string[], clients?: {archived_at: datetime|null, id: uuid, logo_url: string|null, name: string}[], last?: {plan: ProjectPlan, progress: ProjectPlan}, phases?: {cycle: boolean, estimates: boolean, module: boolean}, project?: {ends: date, health: {chosen: {at: datetime, by: string|null, reason: string}|null, reasons: any[], status: string, suggested: string}, name: string, starts: date}, today?: date}`

`POST /projects/{project_id}/reports` إنشاء تقرير PDF عن المشروع لعميل.
- يلزم: clients:write + work:write + time:write
- يُنشأ في الخلفية: يُقرأ `GET /reports/{report_id}` حتى تصبح `state` هي `ready` أو `failed`. قيم `sections` للنوع `plan`: ‏`summary` و`milestones` و`timeline` و`tasks`، وللنوع `progress`: ‏`status` و`done` و`next` و`risks` و`milestones` و`cards` و`budget`. ويلزم أن يكون `client` من عملاء المشروع.
- المحتوى: `ReportBody`
- مثال: `{"kind": "progress", "title": "May", "locale": "en", "sections": ["status", "done", "next"]}`
- الإجابة: 202 `Report`

`POST /projects/{project_id}/reports/preview` عرض ما سيتضمنه تقرير العميل دون حفظ شيء.
- يلزم: clients:read + work:read + time:read
- الإجابة هي ملف PDF نفسه، وفيه 40 عنصر عمل على الأكثر.
- المحتوى: `ReportBody`
- الإجابة: 200 application/pdf

`GET /projects/{project_id}/reports/widgets` قائمة بطاقات لوحاتك التي يمكن أن يتضمنها تقرير العميل.
- يلزم: clients:read + work:read + time:read
- يوضع `id` لكل منها في `cards` لتقرير فيه القسم `cards`. وتكون القائمة فارغة إذا لم يكن للرمز مجال `dashboards`.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{name: string, widgets: {id: uuid, kind: string, title: string}[]}>`

`GET /reports/{report_id}` معرفة إن كان تقرير العميل جاهزًا.
- يلزم: clients:read + work:read + time:read
- الإجابة: 200 `Report`

`DELETE /reports/{report_id}` حذف تقرير عميل.
- يلزم: clients:write + work:write + time:write
- الإجابة: 204

`POST /reports/{report_id}/again` إنشاء تقرير العميل من جديد بأرقام اليوم.
- يلزم: clients:write + work:write + time:write
- ينشئ تقريرًا جديدًا له `id` خاص، ويبقى القديم.
- الإجابة: 202 `Report`

`GET /reports/{report_id}/file` تنزيل تقرير العميل كملف PDF.
- يلزم: clients:read + work:read + time:read
- الإجابة `404` حتى تصبح `state` هي `ready`.
- المعاملات: `open?: "1"`
  - `open`: مع `1` يعرضه المتصفح بدلًا من حفظه.
- الإجابة: 200 application/pdf

### الأشخاص والأقسام

`GET /members` قائمة الأشخاص الذين يعملون هنا.
- يلزم: people:read
- `id` معرّف العضوية، و`member.id` معرّف الشخص الذي تستخدمه العناوين الأخرى.
- المعاملات: `include_inactive?: string, search?: string, limit?, cursor?`
  - `include_inactive`: مع أي قيمة يُضاف من لم يعودوا يعملون هنا، إذا كانت لك إدارة الأشخاص.
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<Member2>`

`GET /invitations` قائمة الدعوات المفتوحة.
- يلزم: people:read
- الدعوات المنتهية موجودة أيضًا، وفيها `pz.expired`.
- المعاملات: `search?: string, limit?, cursor?`
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<{accepted: boolean, created_at: datetime, created_by: uuid|null, email: string, id: uuid, message: string|null, pz: {expired: boolean, expires_at: datetime|null}, responded_at: datetime|null, role: int, updated_at: datetime}>`

`DELETE /invitations/{invitation_id}` سحب دعوة.
- يلزم: people:write
- الإجابة: 204

`GET /me/project-roles` دورك في كل مشروع.
- يلزم: people:read
- الإجابة بصيغة `{"<ID of the project>": number}`: ‏20 مدير، و15 محرّر، و5 قارئ.
- الإجابة: 200 `{[key]: int}`

`GET /people/{user_id}` شخص واحد مع مديره المباشر ولغته وأقسامه وفرقه.
- يلزم: people:read
- لا يظهر `departments` و`teams` إلا إذا كانت لك إدارة الأشخاص.
- الإجابة: 200 `People`

`POST /people/{user_id}/deactivate` إنهاء وصول شخص، أو عرض ما يعتمد عليه أولًا.
- يلزم: people:write
- من دون `confirm: true` لا يتغير شيء وتكون الإجابة `200` مع `open_requests` و`pending_approvals`. ومعه تكون الإجابة `204`.
- المحتوى: `{confirm?: boolean}`
- الإجابة: 200 `{open_requests: int, pending_approvals: int}` / 204

`GET /people/{user_id}/hours` عدد ساعات عمل الشخص في الأسبوع.
- يلزم: people:read
- في `rows` الأحدث أولًا، وكل صف يسري من `starts_on`. و`hours_per_week: null` أو عدم وجود صف يعني ساعات المؤسسة.
- الإجابة: 200 `{rows: {hours_per_week: number|null, starts_on: date}[]}`

`PUT /people/{user_id}/hours` تعديل عدد ساعات عمل الشخص في الأسبوع.
- يلزم: people:write
- يسري من `starts_on`، ويُحذف المخطط لما بعده. و`null` يعني ساعات المؤسسة.
- المحتوى: `{hours_per_week: number|string|null, starts_on: date}`
- مثال: `{"hours_per_week": 30, "starts_on": "2026-06-01"}`
- الإجابة: 200 `{rows: {hours_per_week: number|null, starts_on: date}[]}`

`GET /people/{user_id}/leave` إجازة شخص ومن يتخذ القرارات خلالها.
- يلزم: people:read
- الإجابة: 200 `{leave: {decides: {display_name: string, id: uuid}, ends_on: date|null, now: boolean, stand_in: {display_name: string, id: uuid}, starts_on: date}}`

`PUT /people/{user_id}/leave` إدخال إجازة شخص أو تعديلها.
- يلزم: people:write
- توجد إجازة واحدة فقط لم تنته: الجديدة تحل محل الحالية أو القادمة. ومن دون `stand_in` لا يتخذ أحد القرارات خلالها.
- المحتوى: `{starts_on: date, ends_on: date, stand_in?: uuid|null, reason?: string}`
- الإجابة: 200 `{leave: {decides: {display_name: string, id: uuid}|null, ends_on: date|null, now: boolean, stand_in: {display_name: string, id: uuid}|null, starts_on: date}}`

`DELETE /people/{user_id}/leave` إنهاء إجازة شخص.
- يلزم: people:write
- يلغي أيضًا إجازة لم تبدأ.
- الإجابة: 200 `{leave: {decides: {display_name: string, id: uuid}|null, ends_on: date, now: boolean, stand_in: {display_name: string, id: uuid}|null, starts_on: date}|null}`

`GET /people/away` قائمة من هو في إجازة اليوم وحتى متى.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{id: uuid, until: date|null}>`

`GET /departments` قائمة الأقسام التي تنتمي إليها أو تديرها.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{code: string, id: uuid, member_count: int, name: {ar: string, en: string, label: string}}>`

`POST /departments` إنشاء قسم.
- يلزم: people:write
- لا يمكن تغيير `code` لاحقًا. ويحصل أعضاء القسم على دور قراءة مشاريعه.
- المحتوى: `{name: {en?: string, ar?: string}, code: string}`
- مثال: `{"name": {"en": "Marketing", "ar": "التسويق"}, "code": "MKT"}`
- الإجابة: 201 `{code: string, id: uuid, member_count: int, name: {ar: string, en: string, label: string}}`

`GET /departments/{department_id}` قسم واحد مع مجلداته.
- يلزم: people:read
- الإجابة: 200 `{can: string[], code: string, folders: {id: uuid, name: {en: string, ar: string, label: string}}[], id: uuid, member_count: int, name: {ar: string, en: string, label: string}}`

`PATCH /departments/{department_id}` تعديل اسمي القسم.
- يلزم: people:write
- `name` يستبدل الاسمين معًا: يلزم إرسال `en` و`ar`.
- المحتوى: `{name: {en?: string, ar?: string}}`
- الإجابة: 200 `{code: string, id: uuid, member_count: int, name: {ar: string, en: string, label: string}}`

`GET /departments/{department_id}/members` قائمة أعضاء القسم.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{display_name: string, id: uuid}>`

`GET /teams` قائمة الفرق التي تشارك في عضويتها أو قيادتها أو إدارتها.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{can_ask: boolean, department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}|null, id: uuid, leads: {display_name: string, id: uuid}[], member_count: int, name: {ar: string, en: string, label: string}, waiting?: int}>`

`POST /teams` إنشاء فريق.
- يلزم: people:write
- من دون `department` يكون الفريق للمؤسسة. و`can_ask` توضح إمكان طلب الانضمام: نعم عادةً لفريق قسم، ولا لفريق المؤسسة.
- المحتوى: `{name: {en?: string, ar?: string}, department?: uuid|null, can_ask?: boolean}`
- مثال: `{"name": {"en": "Design", "ar": "التصميم"}, "department": "<ID>"}`
- الإجابة: 201 `Team`

`GET /teams/joinable` قائمة الفرق التي يمكنك طلب الانضمام إليها.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{asked: boolean, can_ask: boolean, department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}, id: uuid, member_count: int, name: {ar: string, en: string, label: string}}>`

`GET /teams/{team_id}` فريق واحد: اسماه وقسمه وعدد أعضائه.
- يلزم: people:read
- `can_ask` توضح إمكان طلب الانضمام. و`waiting`، لمن يقرر، عدد طلبات الانضمام.
- الإجابة: 200 `Team`

`PATCH /teams/{team_id}` تعديل الفريق: اسميه أو قسمه أو إتاحة طلب الانضمام إليه.
- يلزم: people:write
- `name` يستبدل الاسمين معًا: يلزم إرسال `en` و`ar`.
- المحتوى: `{name?: {en?: string, ar?: string}, department?: uuid|null, can_ask?: boolean}`
- الإجابة: 200 `Team`

`DELETE /teams/{team_id}` حذف فريق لم يعد مستخدمًا في أي مكان.
- يلزم: people:write
- الإجابة: 204

`GET /teams/{team_id}/members` قائمة أعضاء الفريق ومن يقوده.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{display_name: string, id: uuid, is_lead: boolean}>`

`GET /teams/{team_id}/join-requests` قائمة من يطلب الانضمام إلى الفريق.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<JoinRequest>`

`POST /teams/{team_id}/join-requests` طلب الانضمام إلى فريق.
- يلزم: people:write
- الإجابة: 201 `JoinRequest`

`POST /teams/{team_id}/join-requests/{join_id}/decline` رفض انضمام شخص إلى الفريق.
- يلزم: people:write
- الإجابة: 200 `JoinRequest`

`GET /me/teams` قائمة الفرق التي تشارك في عضويتها.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{can_ask: boolean, department: {code: string, id: uuid, name: {ar: string, en: string, label: string}}, id: uuid, is_lead: boolean, member_count: int, name: {ar: string, en: string, label: string}, waiting?: int}>`

`GET /me/join-requests` قائمة الفرق التي طلبت الانضمام إليها ولم ترد بعد.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{asked_at: datetime, display_name: string, email: string, has_account: boolean, id: uuid, person: {display_name: string, email: string, id: uuid}, since: datetime, state: string, team: {id: uuid, name: {ar: string, en: string, label: string}}, via: string}>`

`GET /me/leave` إجازتك ومن يتخذ القرارات خلالها.
- يلزم: people:read
- الإجابة: 200 `{leave: {decides: {display_name: string, id: uuid}, ends_on: date|null, now: boolean, stand_in: {display_name: string, id: uuid}, starts_on: date}|null}`

`PUT /me/leave` إدخال إجازتك أو تعديلها.
- يلزم: people:write
- توجد إجازة واحدة فقط لم تنته: الجديدة تحل محل الحالية أو القادمة. ومن دون `stand_in` لا يتخذ أحد القرارات خلالها.
- المحتوى: `{starts_on: date, ends_on: date, stand_in?: uuid|null, reason?: string}`
- مثال: `{"starts_on": "2026-07-05", "ends_on": "2026-07-16", "stand_in": "<ID>"}`
- الإجابة: 200 `{leave: {decides: {display_name: string, id: uuid}|null, ends_on: date|null, now: boolean, stand_in: {display_name: string, id: uuid}|null, starts_on: date}}`

`DELETE /me/leave` إنهاء إجازتك.
- يلزم: people:write
- يلغي أيضًا إجازة لم تبدأ.
- الإجابة: 200 `{leave: {decides: {display_name: string, id: uuid}|null, ends_on: date, now: boolean, stand_in: {display_name: string, id: uuid}|null, starts_on: date}|null}`

`GET /audience-options` قائمة كل الفرق والأقسام مع معرّفات أعضائها، للمشاركة معها.
- يلزم: people:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{id: uuid, kind: string, label: string, members: uuid[]}>`

`GET /teams/{team_id}/usage` قائمة الأماكن التي يُستخدم فيها الفريق، مثل الأدوار والمستندات والنماذج.
- يلزم: people:read + work:read + docs:read + requests:read + forms:read + dashboards:read + templates:read
- المعاملات: `roles?: "1"`
  - `roles`: مع `1` الأدوار التي لدى الفريق فقط.
- الإجابة: 200 `{hidden: {project?: int}, uses: {kind: string, label: string, place: {department?: uuid, organization?: boolean, project?: uuid}, role: string}[]}`

`GET /departments/{department_id}/home` صفحة القسم الرئيسية: نصها ومشاريعها ومستنداتها وأنواع طلباتها.
- يلزم: people:read + docs:read + requests:read
- الإجابة: 200 `Home`

`PUT /departments/{department_id}/home` تعديل صفحة القسم الرئيسية.
- يلزم: people:write + docs:write + requests:write
- `about` و`links` و`pins` تستبدل ما كان. وفي `pins` معرّفات مستندات في مشاريع القسم.
- المحتوى: `{about: {en?: string, ar?: string}, links: {title_en?: string, title_ar?: string, url: string}[], pins: uuid[]}`
- الإجابة: 200 `Home`

### الأدوار والصلاحيات

`GET /roles` قائمة الأدوار وما تتيحه.
- يلزم: access:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Role> & {meta: {permissions: {acts_on: string[], direct: boolean, key: string, tier: int|null}[]}}`

`POST /roles` إنشاء دور.
- يلزم: access:write
- في `permissions` مفاتيح من `meta.permissions` في `GET /roles`.
- المحتوى: `{name: {en?: string, ar?: string}, permissions?: string[]}`
- مثال: `{"name": {"en": "Reviewer", "ar": "مراجع"}, "permissions": ["<key>"]}`
- الإجابة: 201 `Role`

`PATCH /roles/{role_id}` تعديل دور وما يتيحه.
- يلزم: access:write
- `permissions` يستبدل القائمة كلها. والأدوار المدمجة (`is_builtin`) إجابتها `409` مع `builtin_role`.
- المحتوى: `{name?: {en?: string, ar?: string}, permissions?: string[], reason?: string}`
- الإجابة: 200 `Role`

`GET /grants` قائمة من لديه أي دور في مكان ما، ومن أين جاء.
- يلزم: access:read
- في `roles` الأدوار التي يمكنك منحها هناك.
- المعاملات: `for?: "service_account", place: string, limit?, cursor?`
  - `for`: مع `service_account` لا تكون في `roles` إلا الأدوار التي يمكن منحها لحساب خدمة.
  - `place`: المكان بصيغة JSON: ‏`{"organization": true}` أو `{"department": "<ID>"}` أو `{"folder": "<ID>"}` أو `{"project": "<ID>"}` أو `{"type": "<ID>"}`.
- الإجابة: 200 `Page<Grant> & {can: string[], place: {above: {id: any, kind: string, label: string}[], id: uuid, kind: string, label: string|null}, roles: {id: uuid, key: string, meaning: string, name: {ar: string, en: string, label: string}}[]}`

`POST /grants` منح شخص أو فريق أو قسم أو الجميع دورًا في مكان ما.
- يلزم: access:write
- يُكتب `place` كما في `GET /grants`. و`audience` قائمة من `{"kind", "id"}` والنوع `person` أو `team` أو `department`، أو `{"kind": "everyone"}`.
- المحتوى: `{place: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}, reason?: string, role: uuid, audience: {kind: "everyone"|"person"|"team"|"department", id?: uuid}[]}`
- مثال: `{"role": "<ID>", "place": {"project": "<ID>"}, "audience": [{"kind": "team", "id": "<ID>"}]}`
- الإجابة: 201 `Grant`

`PATCH /grants/{grant_id}` تغيير الدور الممنوح.
- يلزم: access:write
- المحتوى: `{reason?: string, role: uuid}`
- الإجابة: 200 `Grant`

`DELETE /grants/{grant_id}` سحب دور ممنوح.
- يلزم: access:write
- يفقد كل من في `audience` هذا الدور.
- المحتوى: `{reason?: string}`
- الإجابة: 204

`GET /access/explain` بيان سبب وصول شخص إلى مكان ما.
- يلزم: access:read
- يُرسل إما `place` أو `item`. و`reasons` الفارغة تعني عدم الوصول.
- المعاملات: `item?: uuid, person: uuid, place?: string`
  - `item`: معرّف عنصر عمل. إما هذا أو `place`.
  - `person`: الشخص الذي يُسأل عنه.
  - `place`: المكان بصيغة JSON: ‏`{"organization": true}` أو `{"department": "<ID>"}` أو `{"folder": "<ID>"}` أو `{"project": "<ID>"}` أو `{"type": "<ID>"}`.
- الإجابة: 200 `{reasons: {by: {display_name: string, id: uuid}|null, grant: uuid, kind: string, label: string|null, place: {department?: uuid, organization?: boolean, project?: uuid}, role: {id: uuid, key: string|null, name: {ar: string, en: string, label: string}}, since: datetime, until: string|null, via: {id?: uuid, kind: string, label: string}}[]}`

`GET /places` أسماء كل الأقسام والمشاريع.
- يلزم: access:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{id: uuid, kind: string, label: string}>`

`POST /projects/{project_id}/members` إضافة أشخاص أو فرق إلى المشروع بدور محدد.
- يلزم: access:write
- يُرسل إما `members` ولكل عضو `member_id` و`role`، أو `audience` (‏`kind` و`id`) وإلى جانبها `role` لفريق أو قسم. ولا يمكن ترك `role`، وهو معرّف دور، أو 5 أو 15 أو 20 للقارئ والمحرّر والمدير.
- المحتوى: `{members?: {member_id: uuid, role: int|string}[], audience?: {kind: "person"|"team"|"department", id: uuid}, role?: int|string, reason?: string}`
- مثال: `{"members": [{"member_id": "<ID>", "role": 15}]}`
- الإجابة: 201 `Page<{created_at: datetime, id: uuid, member: uuid, original_role: int, project: uuid, pz: {name?: string, roles: {id: uuid, key: string, name: {ar: string, en: string, label: string}}[], via: {id: uuid, kind: string, label: string, role: uuid}[]}, role: int}>`

`PATCH /projects/{project_id}/members/{membership_id}` تغيير دور عضو في المشروع.
- يلزم: access:write
- `role` يستبدل كل أدوار الشخص هنا باسمه، وتبقى أدواره من فريق أو قسم. وهو معرّف دور، أو 5 أو 15 أو 20.
- المحتوى: `{reason?: string, role: int|string}`
- الإجابة: 200 `{comment: string|null, created_at: datetime, created_by: uuid|null, id: uuid, is_active: boolean, member: ActorDetail, project: ProjectDetail, pz: {name?: string, roles: {id: uuid, key: string, name: {ar: string, en: string, label: string}}[], via: {id: uuid, kind: string, label: string, role: uuid}[]}, role: int, sort_order: number, updated_at: datetime, updated_by: uuid|null}`

`DELETE /projects/{project_id}/members/{membership_id}` إزالة عضو من المشروع.
- يلزم: access:write
- يبقى الوصول الآتي من فريق أو قسم. وإذا لم يكن هناك غيره فالإجابة `409` مع `access_through_team`.
- الإجابة: 204

`PATCH /people/{user_id}` تعديل المدير المباشر للشخص أو أقسامه أو فرقه.
- يلزم: access:write + people:write
- `departments` و`teams` يستبدلان القائمتين كاملتين.
- المحتوى: `{manager?: uuid|null, locale?: "en"|"ar", departments?: uuid[], teams?: uuid[], reason?: string}`
- الإجابة: 200 `People`

`POST /people/{user_id}/reactivate` إعادة شخص غادر مع وصوله السابق.
- يلزم: access:write + people:write
- الإجابة: 204

`POST /departments/{department_id}/members` إضافة شخص إلى القسم.
- يلزم: access:write + people:write
- المحتوى: `{person: uuid, reason?: string}`
- مثال: `{"person": "<ID>"}`
- الإجابة: 204

`DELETE /departments/{department_id}/members` إزالة شخص من القسم.
- يلزم: access:write + people:write
- يكون `person` في المحتوى المرسل هنا أيضًا.
- المحتوى: `{person: uuid, reason?: string}`
- الإجابة: 204

`POST /teams/{team_id}/members` إضافة شخص إلى الفريق.
- يلزم: access:write + people:write
- المحتوى: `{person: uuid, reason?: string}`
- مثال: `{"person": "<ID>"}`
- الإجابة: 204

`PATCH /teams/{team_id}/members` جعل عضو قائدًا للفريق، أو إنهاء قيادته.
- يلزم: access:write + people:write
- المحتوى: `{person: uuid, is_lead: boolean}`
- الإجابة: 204

`DELETE /teams/{team_id}/members` إزالة شخص من الفريق.
- يلزم: access:write + people:write
- يكون `person` في المحتوى المرسل هنا أيضًا.
- المحتوى: `{person: uuid, reason?: string}`
- الإجابة: 204

`POST /teams/{team_id}/join-requests/{join_id}/approve` الموافقة على انضمام شخص إلى الفريق.
- يلزم: access:write + people:write
- من ليس له حساب تصله دعوة بدلًا من ذلك.
- الإجابة: 200 `JoinRequest`

`PATCH /members/{membership_id}` تغيير المدير المباشر لشخص.
- يلزم: access:write + people:write
- يُرسل `{"pz": {"manager": "<ID of the person>"}}`، أو `null` لعدم وجود مدير. ولإنهاء وصول شخص يُستخدم `POST /people/{user_id}/deactivate`.
- المحتوى: `{reason?: string, pz?: {manager?: uuid|null}}`
- الإجابة: 200 `Member2`

`PUT /places` نقل مشروع أو قائمة أو مجلد أو نوع طلب إلى مكان آخر في الشجرة.
- يلزم: access:write + work:write
- يلزم إرسال `department`، و`null` يخرجه من كل الأقسام. وإذا تغيّر الوصول أو الحالات أو الوسوم يلزم `token` من `GET /places/preview`، وإلا فالإجابة `409` مع `preview_changed` والمعاينة في `details`.
- المحتوى: `{department: uuid|null, folder?: uuid|null, kind: "folder"|"project"|"list"|"type", id: uuid, status_map?: {[key]: {[key]: uuid}}, token?: string, reason?: string, before?: uuid|null}`
- مثال: `{"kind": "project", "id": "<ID>", "department": "<ID>", "folder": null}`
- الإجابة: 204

`GET /places/preview` عرض من سيمكنه الوصول إلى ماذا بعد النقل، دون نقل شيء.
- يلزم: access:read + work:read
- من دون `department` يُعرض الإخراج من كل الأقسام. ويُرسل `token` مع `PUT /places`.
- المعاملات: `before?: uuid, department?: uuid, folder?: uuid, id: uuid, kind: "folder"|"project"|"list"|"type"`
  - `before`: الذي سيقع قبله.
  - `department`: القسم الذي سيكون فيه. ومن دونه: خارج كل الأقسام.
  - `folder`: المجلد الذي سيكون فيه.
  - `id`: معرّفه.
  - `kind`: ما سيُنقل.
- الإجابة: 200 `{gain: {role: {key: string, name: string}, source: {kind: string, place: string}, who: {id: uuid, kind: string, label: string, people: int}}[], gain_people: int, keep: {role: {key: string, name: string}, source: {kind: string, place: string}, who: {id: uuid, kind: string, label: string, people: int}}[], keep_people: int, labels: {arrive: {id: uuid, label: string, project: {id: uuid, label: string}}[], go: {id: uuid, label: string, project: {id: uuid, label: string}}[], stay: any[]}|null, lose: {role: {key: string, name: string}, source: {kind: string, place: string}, who: {id: uuid, kind: string, label: string, people: int}}[], lose_people: int, statuses: {map: {from: {group: string, id: uuid, label: string}, items: int, project: {id: uuid, label: string}, to: {group: string, id: uuid, label: string}|null}[], options: {group: string, id: uuid, label: string}[], set: {id: uuid, label: string}, tokens: {[key]: string}}|null, token: string, told: {id: uuid, kind: string, label: string}[]}`

### الشخصي

`GET /me/personal-tasks` قائمة مهامك الشخصية.
- يلزم: personal:read
- من المنجزة آخر 100 فقط.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<PersonalTask>`

`POST /me/personal-tasks` إنشاء مهمة شخصية لا تظهر لغيرك.
- يلزم: personal:write
- في `repeat.days` يكون 0 يوم الاثنين و6 يوم الأحد.
- المحتوى: `{title: string, notes?: string, due_on?: date|null, priority?: "urgent"|"high"|"medium"|"low"|"none", checklist?: {text: string, done?: boolean}[], remind_at?: datetime|null, repeat?: {unit: "day"|"week"|"month"|"year", every?: int, days?: int[]}|null, done?: boolean}`
- مثال: `{"title": "Call the print shop", "due_on": "2026-05-31"}`
- الإجابة: 201 `PersonalTask`

`PATCH /me/personal-tasks/{task_id}` تعديل مهمة شخصية أو وضع علامة الإنجاز عليها.
- يلزم: personal:write
- `done: true` يضع علامة الإنجاز، والمهمة التي فيها `repeat` تنشئ التالية. و`checklist` يستبدل القائمة كلها.
- المحتوى: `{title?: string, notes?: string, due_on?: date|null, priority?: "urgent"|"high"|"medium"|"low"|"none", checklist?: {text: string, done?: boolean}[], remind_at?: datetime|null, repeat?: {unit: "day"|"week"|"month"|"year", every?: int, days?: int[]}|null, done?: boolean}`
- الإجابة: 200 `PersonalTask`

`DELETE /me/personal-tasks/{task_id}` حذف مهمة شخصية.
- يلزم: personal:write
- الإجابة: 204

`GET /me/notification-preferences` ما يصلك عنه إشعار في التطبيق وبالبريد الإلكتروني.
- يلزم: personal:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<NotificationPreference>`

`PUT /me/notification-preferences` تعديل ما يصلك عنه إشعار في التطبيق وبالبريد الإلكتروني.
- يلزم: personal:write
- يكفي في `results` ما يتغير من الأنواع، ويبقى الباقي. وحيث تكون `in_app` هي `null` لا يمكن تغييرها، ولا `email` إلا حيث `email_state` هي `optional`.
- المحتوى: `{results: {kind: string, in_app?: boolean|null, email?: boolean}[]}`
- الإجابة: 200 `Page<NotificationPreference>`

`POST /me/personal-tasks/{task_id}/move` تحويل مهمة شخصية إلى عنصر عمل في مشروع.
- يلزم: personal:write + work:write
- تختفي المهمة الشخصية بعد ذلك ولا تعود. ولا تُقبل المهمة المنجزة.
- المحتوى: `{project_id: uuid}`
- الإجابة: 201 `{id: uuid, project_id: uuid, sequence_id: int}`

`GET /me/stickies` قائمة ملاحظاتك اللاصقة.
- يلزم: personal:read
- المعاملات: `pinned?: "true"|"false", query?: string, search?: string, limit?, cursor?`
  - `pinned`: المثبتة فقط، أو غيرها فقط.
  - `query`: كلمات موجودة في الملاحظة.
  - `search`: الكلمات المطلوب البحث عنها.
- الإجابة: 200 `Page<Sticky>`

`POST /me/stickies` إنشاء ملاحظة لاصقة.
- يلزم: personal:write
- المحتوى: `StickyBody`
- مثال: `{"description_html": "<p>Banner sizes</p>"}`
- الإجابة: 201 `Sticky`

`PATCH /me/stickies/{sticky_id}` تعديل ملاحظة لاصقة.
- يلزم: personal:write
- المحتوى: `StickyBody`
- الإجابة: 200 `Sticky`

`DELETE /me/stickies/{sticky_id}` حذف ملاحظة لاصقة.
- يلزم: personal:write
- الإجابة: 204

`GET /me/quick-links` قائمة روابطك السريعة.
- يلزم: personal:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<QuickLink>`

`POST /me/quick-links` إضافة رابط سريع.
- يلزم: personal:write
- المحتوى: `{title?: string|null, url: string}`
- الإجابة: 201 `QuickLink`

`PATCH /me/quick-links/{link_id}` تعديل رابط سريع.
- يلزم: personal:write
- المحتوى: `{title?: string|null, url?: string}`
- الإجابة: 200 `QuickLink`

`DELETE /me/quick-links/{link_id}` حذف رابط سريع.
- يلزم: personal:write
- الإجابة: 204

`GET /me/notifications` قائمة الإشعارات في صندوق الوارد، من دون إشعارات الإشارة إليك.
- يلزم: personal:read + work:read + requests:read
- المعاملات: `archived?: "true"|"false", mentioned?: "true", order_by?: string, read?: "true"|"false", snoozed?: "true"|"false", type?: string, limit?, cursor?`
  - `archived`: مع `true` الموجودة في الأرشيف.
  - `mentioned`: مع `true` ما فيه إشارة إليك فقط.
  - `order_by`: الحقل الذي يكون الترتيب حسبه، مع `-` قبله للاتجاه الآخر.
  - `read`: المقروءة فقط أو غير المقروءة فقط.
  - `snoozed`: مع `true` المؤجلة.
  - `type`: إشعارات من هذه الأنواع فقط، تفصل بينها فواصل: عن عناصر عمل مسندة إليك `assigned` أو أنشأتها `created` أو تتابعها `subscribed`، أو عن الطلبات `requests`.
- الإجابة: 200 `Page<{archived_at: datetime|null, created_at: datetime, created_by: uuid|null, data: {issue?: {id: uuid, identifier: string, name: string, sequence_id: int}, issue_activity?: {field: string|null, id: uuid, new_value: string|null, verb: string}, pz?: {kind: string, open: {id?: uuid, page?: string, type: string}|null, text: string, title: string, until_done?: boolean}}|null, entity_identifier: uuid|null, entity_name: string, id: uuid, is_inbox_issue?: boolean, is_intake_issue?: boolean, is_mentioned_notification?: boolean, message: string|null, message_html: string, message_stripped: string|null, project: uuid|null, read_at: datetime|null, receiver: uuid, sender: string, snoozed_till: datetime|null, title: string, triggered_by: uuid|null, triggered_by_details: ActorDetail|null, updated_at: datetime, updated_by: uuid|null}>`

`GET /me/notifications/unread` عدد إشعاراتك غير المقروءة.
- يلزم: personal:read + work:read + requests:read
- لا يشمل `total_unread_notifications_count` الإشارات، فعددها في `mention_unread_notifications_count`.
- الإجابة: 200 `{mention_unread_notifications_count: int, total_unread_notifications_count: int}`

`POST /me/notifications/mark-all-read` وضع علامة مقروء على إشعارات صندوق الوارد، ما عدا المؤرشفة.
- يلزم: personal:write + work:write + requests:write
- مع `type` (‏`assigned` أو `created` أو `watching` أو `requests`) تُعلَّم هذه فقط. ويلزم للمؤرشفة `archived: true`.
- المحتوى: `{type?: "all"|"assigned"|"created"|"watching"|"requests", archived?: boolean, snoozed?: boolean}`
- الإجابة: 200 `{message: string|null}`

`PATCH /me/notifications/{notification_id}` تأجيل إشعار إلى وقت لاحق.
- يلزم: personal:write + work:write + requests:write
- `snoozed_till: null` ينهي التأجيل.
- المحتوى: `{snoozed_till: datetime|null}`
- الإجابة: 200 `Notification`

`POST /me/notifications/{notification_id}/read` وضع علامة مقروء على إشعار.
- يلزم: personal:write + work:write + requests:write
- الإجابة: 200 `Notification`

`DELETE /me/notifications/{notification_id}/read` وضع علامة غير مقروء على إشعار.
- يلزم: personal:write + work:write + requests:write
- الإجابة: 200 `Notification`

`POST /me/notifications/{notification_id}/archive` أرشفة إشعار.
- يلزم: personal:write + work:write + requests:write
- الإجابة: 200 `Notification`

`DELETE /me/notifications/{notification_id}/archive` إعادة إشعار من الأرشيف.
- يلزم: personal:write + work:write + requests:write
- الإجابة: 200 `Notification`

`GET /me/recent` قائمة آخر المشاريع وعناصر العمل والمستندات التي فتحتها.
- يلزم: personal:read + work:read + docs:read
- 20 على الأكثر، مرتبة حسب أول فتح: للأحدث يلزم الترتيب حسب `visited_at`.
- المعاملات: `entity_name?: "issue"|"page"|"project", limit?, cursor?`
  - `entity_name`: هذا النوع فقط: `issue` عنصر عمل و`page` مستند.
- الإجابة: 200 `Page<{entity_data: {assignees?: uuid[], id: uuid, identifier?: string, logo_props?: object, name: string, owned_by?: uuid, priority?: string, project_id?: uuid, project_identifier?: string, project_members?: uuid[], sequence_id?: int, state?: uuid, type?: any}|null, entity_identifier: uuid|null, entity_name: string, id: uuid, visited_at: datetime}>`

`GET /me/favorites` قائمة المفضلة ومجلداتها، من دون محتوى المجلدات.
- يلزم: personal:read + work:read + docs:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Favorite>`

`POST /me/favorites` إضافة شيء إلى المفضلة، أو إنشاء مجلد فيها.
- يلزم: personal:write + work:write + docs:write
- قيمة `entity_type` هي `project` أو `cycle` أو `module` أو `view` أو `page` (مستند) أو `issue` (عنصر عمل)، مع `entity_identifier` و`project_id`. وللمجلد `entity_type: "folder"` و`is_folder: true` و`name`.
- المحتوى: `{entity_type: string, entity_identifier?: uuid|null, name?: string|null, is_folder?: boolean, sequence?: number, parent?: uuid|null, project_id?: uuid}`
- مثال: `{"entity_type": "project", "entity_identifier": "<ID>", "project_id": "<ID>"}`
- الإجابة: 200 `Favorite`

`PATCH /me/favorites/{favorite_id}` تعديل عنصر في المفضلة: اسمه أو مجلده أو ترتيبه.
- يلزم: personal:write + work:write + docs:write
- المحتوى: `{entity_type?: string, entity_identifier?: uuid|null, name?: string|null, is_folder?: boolean, sequence?: number, parent?: uuid|null}`
- الإجابة: 200 `Favorite`

`DELETE /me/favorites/{favorite_id}` إزالة شيء من المفضلة.
- يلزم: personal:write + work:write + docs:write
- يُزال مع المجلد كل ما فيه.
- الإجابة: 204

`GET /me/favorites/{favorite_id}/group` قائمة محتويات مجلد في المفضلة.
- يلزم: personal:read + work:read + docs:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Favorite>`

`GET /me/account` حسابك: الاسم والبريد الإلكتروني والصورة والمنطقة الزمنية.
- يلزم: personal:read
- الإجابة: 200 `{avatar: string, avatar_url: string|null, cover_image: string|null, cover_image_url: string|null, date_joined: datetime, display_name: string, email: string, first_name: string, id: uuid, is_active: boolean, is_bot: boolean, is_email_verified: boolean, is_password_autoset: boolean, last_login_medium: string, last_login_time: datetime|null, last_name: string, user_timezone: string, username: string}`

`PATCH /me/account` تعديل اسمك أو صورتك أو منطقتك الزمنية.
- يلزم: personal:write
- المحتوى: `{display_name?: string, first_name?: string, last_name?: string, avatar_asset?: uuid|null, cover_image_asset?: uuid|null, user_timezone?: string}`
- الإجابة: 200 `{avatar: string, avatar_asset: uuid|null, cover_image: string|null, cover_image_asset: uuid|null, created_at: datetime, date_joined: datetime, display_name: string, email: string, first_name: string, id: uuid, is_active: boolean, is_bot: boolean, is_email_verified: boolean, is_password_autoset: boolean, last_active: datetime, last_login: datetime, last_login_medium: string, last_login_time: datetime|null, last_name: string, mobile_number: string|null, updated_at: datetime, user_timezone: string, username: string}`

`GET /me/profile` إعداداتك، مثل اللغة والسمة.
- يلزم: personal:read
- في `start_of_the_week` يكون 0 يوم الأحد و6 يوم السبت.
- الإجابة: 200 `Profile`

`PATCH /me/profile` تعديل إعداداتك، مثل اللغة والسمة.
- يلزم: personal:write
- في `start_of_the_week` يكون 0 يوم الأحد و6 يوم السبت.
- المحتوى: `{theme?: object, is_app_rail_docked?: boolean, notification_view_mode?: "full"|"compact", is_smooth_cursor_enabled?: boolean, language?: string, start_of_the_week?: 0|1|2|3|4|5|6, background_color?: string}`
- الإجابة: 200 `Profile`

### الملفات

`GET /projects/{project_id}/work-items/{work_item_id}/attachments` قائمة مرفقات عنصر العمل.
- يلزم: files:read + work:read; يعمل أيضًا مع الرموز المقيّدة
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<Attachment>`

`POST /projects/{project_id}/work-items/{work_item_id}/attachments` معرفة المكان الذي يُرسل إليه ملف لإرفاقه بعنصر العمل.
- يلزم: files:write + work:write; يعمل أيضًا مع الرموز المقيّدة
- المحتوى: `{name: string, type: string, size: int}`
- مثال: `{"name": "plan.pdf", "type": "application/pdf", "size": 48213}`
- الإجابة: 200 `{asset_id: uuid, asset_url: string, attachment: Attachment, upload_data: {fields: object, url: string}}`

`GET /projects/{project_id}/work-items/{work_item_id}/attachments/{attachment_id}` الانتقال إلى تنزيل مرفق.
- يلزم: files:read + work:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 302 text/html

`PATCH /projects/{project_id}/work-items/{work_item_id}/attachments/{attachment_id}` الإبلاغ عن وصول ملف المرفق إلى التخزين.
- يلزم: files:write + work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`DELETE /projects/{project_id}/work-items/{work_item_id}/attachments/{attachment_id}` حذف مرفق.
- يلزم: files:write + work:write; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 204

`POST /projects/{project_id}/files` معرفة المكان الذي تُرسل إليه صورة لوصف أو تعليق أو مستند في المشروع.
- يلزم: files:write + work:write + docs:write
- قيمة `entity_identifier` معرّف عنصر العمل أو التعليق أو المستند. والأنواع المقبولة JPEG وPNG وWebP وGIF.
- المحتوى: `{name: string, type: "image/jpeg"|"image/png"|"image/webp"|"image/jpg"|"image/gif", size: int, entity_type: "ISSUE_DESCRIPTION"|"COMMENT_DESCRIPTION"|"PAGE_DESCRIPTION", entity_identifier?: uuid}`
- الإجابة: 200 `{asset_id: uuid, asset_url: string, upload_data: {fields: object, url: string}}`

`GET /projects/{project_id}/files/{file_id}` الانتقال إلى ملف في المشروع.
- يلزم: files:read + work:read + docs:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 302 text/html

`PATCH /projects/{project_id}/files/{file_id}` الإبلاغ عن وصول ملف المشروع إلى التخزين.
- يلزم: files:write + work:write + docs:write
- الإجابة: 204

`DELETE /projects/{project_id}/files/{file_id}` حذف ملف من المشروع.
- يلزم: files:write + work:write + docs:write
- الإجابة: 204

`GET /projects/{project_id}/files/download/{file_id}` الانتقال إلى تنزيل ملف من المشروع.
- يلزم: files:read + work:read + docs:read; يعمل أيضًا مع الرموز المقيّدة
- الإجابة: 302 text/html

`POST /files` معرفة المكان الذي تُرسل إليه صورة مثل شعار المؤسسة أو غلاف مشروع.
- يلزم: files:write + work:write + docs:write
- قيمة `entity_type` هي `WORKSPACE_LOGO` للشعار، أو `PROJECT_COVER` مع معرّف المشروع في `entity_identifier`. وتُستخدم الصورة بعد `PATCH /files/{file_id}`.
- المحتوى: `{name: string, type: "image/jpeg"|"image/png"|"image/webp"|"image/jpg"|"image/gif", size: int, entity_type: "WORKSPACE_LOGO"|"PROJECT_COVER"|"DRAFT_ISSUE_DESCRIPTION", entity_identifier?: uuid}`
- الإجابة: 200 `{asset_id: uuid, asset_url: string, upload_data: {fields: object, url: string}}`

`GET /files/{file_id}` الانتقال إلى ملف لا يخص مشروعًا بعينه.
- يلزم: files:read + work:read + docs:read
- الإجابة: 302 text/html

`PATCH /files/{file_id}` الإبلاغ عن وصول ملف إلى التخزين، وبدء استخدامه إذا كان شعارًا أو غلافًا.
- يلزم: files:write + work:write + docs:write
- الإجابة: 204

`DELETE /files/{file_id}` حذف ملف لا يخص مشروعًا بعينه.
- يلزم: files:write + work:write + docs:write
- الإجابة: 204

`GET /files/check/{file_id}` معرفة إن كان هناك ملف يمكنك فتحه.
- يلزم: files:read + work:read + docs:read
- تكون `exists` هي `true` حتى قبل وصول الملف.
- الإجابة: 200 `{exists: boolean}`

`GET /files/download/{file_id}` الانتقال إلى تنزيل ملف.
- يلزم: files:read + work:read + docs:read
- الإجابة: 302 text/html

`POST /me/files` معرفة المكان الذي تُرسل إليه صورتك أو صورة الغلاف.
- يلزم: files:write + personal:write
- المحتوى: `{name: string, type: "image/jpeg"|"image/png"|"image/webp"|"image/jpg"|"image/gif", size: int, entity_type: "USER_AVATAR"|"USER_COVER"}`
- الإجابة: 200 `{asset_id: uuid, asset_url: string, upload_data: {fields: object, url: string}}`

`PATCH /me/files/{file_id}` الإبلاغ عن وصول صورتك إلى التخزين واستخدامها.
- يلزم: files:write + personal:write
- الإجابة: 204

`DELETE /me/files/{file_id}` حذف صورتك أو صورة الغلاف.
- يلزم: files:write + personal:write
- الإجابة: 204

### إعدادات المؤسسة

`GET /organization` اسم المؤسسة وشعارها.
- يلزم: organization:read
- الإجابة: 200 `Organization`

`PATCH /organization` تعديل اسم المؤسسة وبياناتها الأخرى، ما عدا شعارها.
- يلزم: organization:write
- يُغيَّر الشعار بـ `POST /files` مع `entity_type` بقيمة `WORKSPACE_LOGO`.
- المحتوى: `{name?: string, organization_size?: string|null, timezone?: string, background_color?: string}`
- الإجابة: 200 `Organization`

`GET /settings/organization` إعدادات المؤسسة، مثل لغتها.
- يلزم: organization:read
- الإجابة: 200 `SettingOrganization`

`PUT /settings/organization` تعديل إعدادات المؤسسة.
- يلزم: organization:write
- ما يُترك يبقى كما هو.
- المحتوى: `{default_locale?: "en"|"ar", timezone?: string, currency?: string, source_url?: url, automation_scripts?: boolean, automation_web?: boolean, automation_email_outside?: boolean}`
- الإجابة: 200 `SettingOrganization`

`GET /settings/working-days` أيام العمل والعطل وأول أيام الأسبوع.
- يلزم: organization:read
- في `working_days` و`week_starts` يكون 0 يوم الاثنين و6 يوم الأحد.
- الإجابة: 200 `{confirmed: boolean, holidays: {name: {ar: string, en: string}, on: date}[], week_starts: int, working_days: int[]}`

`PUT /settings/working-days` تعديل أيام العمل والعطل وأول أيام الأسبوع.
- يلزم: organization:write
- `holidays` يستبدل القائمة كلها، ومن دونه تُحذف كل العطل. وفي `working_days` و`week_starts` يكون 0 يوم الاثنين و6 يوم الأحد.
- المحتوى: `{week_starts: int, working_days: int[], holidays?: {on: date, name: {en?: string, ar?: string}}[]}`
- مثال: `{"working_days": [6, 0, 1, 2, 3], "week_starts": 6, "holidays": [{"on": "2026-09-23", "name": {"en": "National Day", "ar": "اليوم الوطني"}}]}`
- الإجابة: 200 `{confirmed: boolean, holidays: {name: {ar: string, en: string}, on: date}[], week_starts: int, working_days: int[]}`

`GET /settings/forms` معرفة إن كان يُسمح بإتاحة النماذج لمن لا حساب له.
- يلزم: organization:read
- الإجابة: 200 `{public_forms: boolean}`

`PUT /settings/forms` تعديل السماح بإتاحة النماذج لمن لا حساب له.
- يلزم: organization:write
- المحتوى: `{public_forms: boolean}`
- الإجابة: 200 `{public_forms: boolean}`

`GET /settings/branding` الاسم والألوان والشعارات التي يعرضها التطبيق.
- يلزم: organization:read
- الإجابة: 200 `{favicon_url: string|null, help_links: {title_ar: string, title_en: string, url: string}[], home_shortcuts: {title_en: string, title_ar: string, url: string}[], logo_dark_url: string|null, logo_light_url: string|null, primary_color: string, product_name: string, suggested_color: string|null, support_label: string, support_target: string, tokens: {dark: Dark, light: Dark}, version: int, warning: string|null}`

`GET /settings/email/failures` قائمة الرسائل التي تعذّر إرسالها.
- يلزم: organization:read
- أحدث 100 فقط، و`total` يشمل الكل.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{attempts: int, created_at: datetime, id: uuid, kind: string, next_attempt_at: datetime|null, reason: string, recipient: string}> & {total: int}`

`POST /settings/email/failures/retry-all` إعادة إرسال كل الرسائل التي تعذّر إرسالها.
- يلزم: organization:write
- الإجابة: 200 `{queued: int}`

`POST /settings/email/failures/{email_id}/retry` إعادة إرسال رسالة واحدة تعذّر إرسالها.
- يلزم: organization:write
- الإجابة: 200 `{queued: int}`

`GET /settings/email/kinds` قائمة أنواع الإشعارات وما إذا كانت تُرسل بالبريد الإلكتروني.
- يلزم: organization:read
- الإجابة: 200 `{groups: {key: string, kinds: {kind: string, label: string, state: string|null}[], label: string}[]}`

`PUT /settings/email/kinds` تعديل أنواع الإشعارات التي تُرسل بالبريد الإلكتروني للجميع.
- يلزم: organization:write
- قيمة `state` هي `off` أو `optional` (الاختيار للأشخاص) أو `required`. الأنواع المتروكة تبقى، ولا يمكن تغيير ما فيه `state: null`.
- المحتوى: `{results: {kind: string, state: "off"|"optional"|"required"}[]}`
- الإجابة: 200 `{groups: {key: string, kinds: {kind: string, label: string, state: string|null}[], label: string}[]}`

`POST /fields` إنشاء حقل مخصص في مكان ما.
- يلزم: organization:write
- المكان في `scope`، مثل `{"project": "<ID>"}` أو `{"organization": true}`. ويلزم في `name` و`help` و`label` لكل خيار `en` و`ar`، ويمكن أن يكون أحدهما فارغًا.
- المحتوى: `{scope: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}, type: string, name: {en: string, ar: string}, help?: {en: string, ar: string}, required?: boolean, default?: any, config?: {currency?: string, source?: string}, options?: {id?: uuid|null, label: {en: string, ar: string}, color?: string}[], view_roles?: uuid[], edit_roles?: uuid[]}`
- مثال: `{"scope": {"project": "<ID>"}, "type": "dropdown", "name": {"en": "Supplier", "ar": "المورّد"}, "options": [{"label": {"en": "North", "ar": "الشمال"}}, {"label": {"en": "South", "ar": "الجنوب"}}]}`
- الإجابة: 201 `Field`

`PATCH /fields/{field_id}` تعديل حقل مخصص.
- يلزم: organization:write
- `options` يستبدل القائمة كلها: يلزم إرسال `id` لكل خيار باقٍ. والخيار المتروك يُؤرشف ولا يعود.
- المحتوى: `{type?: string, name?: {en: string, ar: string}, help?: {en: string, ar: string}, required?: boolean, default?: any, config?: {currency?: string, source?: string}, options?: {id?: uuid|null, label: {en: string, ar: string}, color?: string}[], view_roles?: uuid[], edit_roles?: uuid[]}`
- الإجابة: 200 `Field`

`DELETE /fields/{field_id}` حذف حقل مخصص بعد بيان عدد القيم فيه.
- يلزم: organization:write
- إذا كانت للحقل قيم فالإجابة `409` مع `field_has_values`، ثم يُعاد الاستدعاء مع `confirm=1`. وتمكن استعادته حتى `purge_at` بعد 30 يومًا.
- المعاملات: `confirm?: "1"`
  - `confirm`: مع `1` يُحذف الحقل. ومن دونه تكون الإجابة `409` مع عدد القيم إذا كانت للحقل قيم.
- الإجابة: 200 `Field`

`POST /fields/{field_id}/restore` استعادة حقل مخصص محذوف مع قيمه.
- يلزم: organization:write
- الإجابة: 200 `Field`

`POST /labels` إنشاء وسم مشترك بين عدة مشاريع.
- يلزم: organization:write
- قيمة `place` هي `{"organization": true}` أو `{"department": "<ID>"}`. ويحصل كل مشروع هناك على الوسم.
- المحتوى: `{name: {en?: string, ar?: string}, color: string, place?: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}}`
- مثال: `{"place": {"organization": true}, "name": {"en": "Print", "ar": "طباعة"}, "color": "#3366FF"}`
- الإجابة: 201 `Label2`

`PATCH /labels/{label_id}` تعديل وسم مشترك بين عدة مشاريع.
- يلزم: organization:write
- `name` يستبدل الاسمين معًا: يلزم إرسال `en` و`ar`. ويصل التغيير إلى كل مشروع فيه الوسم.
- المحتوى: `{name?: {en?: string, ar?: string}, color?: string}`
- الإجابة: 200 `Label2`

`DELETE /labels/{label_id}` حذف وسم مشترك بين عدة مشاريع.
- يلزم: organization:write
- إذا كان الوسم مستخدمًا فالإجابة `409` مع `label_in_use`. ومع `force=1` يُزال عن عناصر العمل أيضًا.
- المعاملات: `force?: "1"`
  - `force`: مع `1` يُحذف الوسم حتى إذا كان على عناصر عمل.
- الإجابة: 204

`POST /status-sets` إنشاء مجموعة حالات يمكن للمشاريع استخدامها.
- يلزم: organization:write
- قيمة `place` هي `{"organization": true}` أو `{"department": "<ID>"}`. تبدأ المجموعة بحالة واحدة لكل `group`، أو بحالات `copy_of`.
- المحتوى: `{name: {en?: string, ar?: string}, is_standard?: boolean, place: {organization?: true, department?: uuid, folder?: uuid, project?: uuid, type?: uuid}, copy_of?: uuid}`
- مثال: `{"place": {"department": "<ID>"}, "name": {"en": "Design work", "ar": "أعمال التصميم"}}`
- الإجابة: 201 `StatusSet`

`PATCH /status-sets/{set_id}` تعديل اسمي مجموعة حالات، أو جعلها المعتمدة في مكانها.
- يلزم: organization:write
- `name` يستبدل الاسمين معًا: يلزم إرسال `en` و`ar`. ويصل التغيير إلى كل مشروع يستخدم المجموعة.
- المحتوى: `{name?: {en?: string, ar?: string}, is_standard?: boolean}`
- الإجابة: 200 `StatusSet`

`DELETE /status-sets/{set_id}` حذف مجموعة حالات لا يستخدمها أي مشروع.
- يلزم: organization:write
- لا يمكن حذف المجموعة المعتمدة في مكانها.
- الإجابة: 204

`PUT /status-sets/{set_id}/order` تغيير ترتيب الحالات في المجموعة.
- يلزم: organization:write
- يلزم أن تكون في `statuses` معرّفات كل حالات المجموعة.
- المحتوى: `{statuses: uuid[]}`
- الإجابة: 200 `StatusSet`

`POST /status-sets/{set_id}/statuses` إضافة حالة إلى المجموعة.
- يلزم: organization:write
- المحتوى: `{name: {en?: string, ar?: string}, color: string, group: "backlog"|"unstarted"|"started"|"blocked"|"completed"|"cancelled", default?: boolean}`
- الإجابة: 201 `StatusSet`

`PATCH /status-sets/{set_id}/statuses/{status_id}` تعديل حالة في المجموعة.
- يلزم: organization:write
- `name` يستبدل الاسمين معًا: يلزم إرسال `en` و`ar`. ويصل التغيير إلى كل مشروع يستخدم المجموعة.
- المحتوى: `{name?: {en?: string, ar?: string}, color?: string, group?: "backlog"|"unstarted"|"started"|"blocked"|"completed"|"cancelled", default?: boolean}`
- الإجابة: 200 `StatusSet`

`DELETE /status-sets/{set_id}/statuses/{status_id}` حذف حالة من المجموعة ونقل عناصر عملها إلى حالة أخرى.
- يلزم: organization:write
- إذا كانت الحالة لعناصر عمل فالإجابة `409` مع `status_in_use` وعددها في `items`، ثم يُعاد الاستدعاء مع `move_to`. ولا يمكن حذف آخر حالة في المجموعتين `unstarted` و`completed`.
- المعاملات: `move_to?: uuid`
  - `move_to`: الحالة التي تنتقل إليها عناصر العمل من الحالة المحذوفة.
- الإجابة: 204

`GET /jobs/failed` قائمة المهام الخلفية التي فشلت.
- يلزم: organization:read
- أحدث 100 فقط، و`total` يشمل الكل.
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{attempts: int, can_retry: boolean, explanation: string, failed_at: datetime, id: uuid, kind: string, kind_label: string, source: string}> & {total: int}`

`POST /jobs/failed/{job_id}/retry` إعادة تشغيل مهمة خلفية فشلت.
- يلزم: organization:write
- فقط للصفوف التي فيها `can_retry: true` و`source` بقيمة `job`. وغيرها إجابته `404`.
- الإجابة: 200 `{queued: int}`

`GET /jobs/summary` عدد المهام الخلفية التي فشلت، وهل المهام متوقفة.
- يلزم: organization:read
- الإجابة: 200 `{failed: int, failing_repeatedly: boolean, oldest_failed_at: datetime|null, waiting_since: datetime|null}`

`GET /backups` مواعيد آخر النسخ الاحتياطية ونتائجها.
- يلزم: organization:read
- الإجابة: 200 `{last_backup: {age_hours: int, finished_at: datetime|null, ok: boolean}|null, last_restore_test: object|null, target_set: boolean, warning: string|null}`

`GET /overview` أرقام المؤسسة كلها.
- يلزم: organization:read + requests:read + work:read
- الإجابة: 200 `{projects: {id: uuid, managers: {display_name: string, id: uuid}[], member_count: int, name: string, task_count: int}[], requests: {department: string, in_progress: int, older: int, open: int, resolved: int, type: {id: uuid, label: string}, waiting: int}[]}`

### سجل التدقيق

`GET /audit` قائمة من غيّر ماذا، من الأحدث إلى الأقدم.
- يلزم: audit:read
- عند السؤال بـ `actor` أو `ip` أو `target` بمعرّفه لا تظهر السجلات الخاصة بما لا يمكنك فتحه.
- المعاملات: `action?: string, actor?: uuid, from?: datetime, ip?: string, place?: string, target?: string, to?: datetime, limit?, cursor?`
  - `action`: هذا النوع من السجلات فقط: قيمة `name` من `GET /audit/actions`.
  - `actor`: ما فعله هذا الشخص فقط.
  - `from`: من هذه اللحظة.
  - `ip`: من عنوان الشبكة هذا فقط.
  - `place`: ما حدث في هذا المكان وما تحته فقط، بصيغة JSON مثل `{"project": "<ID>"}`.
  - `target`: ما حدث لهذا فقط: رقم مثل `WEB-17`، أو نوع ومعرّف مثل `role:<ID>`.
  - `to`: إلى ما قبل هذه اللحظة.
- الإجابة: 200 `Page<{action: string, action_label: string, actor?: {display_name: string, id: uuid}|null, after?: {key: string, label: string, value: string[]|string|null}[]|null, ai_assisted?: boolean, at: datetime, before?: {key: string, label: string, value: string}[]|null, can_open?: boolean, id: int, ip?: string|null, place: {id: uuid, kind: string, label: string|null}|null, reason?: string, redacted: boolean, sentence?: string|null, target_ref: string, via?: any}>`

`GET /audit/actions` قائمة أنواع القيود في سجل التدقيق.
- يلزم: audit:read
- المعاملات: `limit?, cursor?`
- الإجابة: 200 `Page<{label: string, name: string}>`
