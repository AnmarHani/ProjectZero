// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Sentences of Plane's that praise a part of the app. Ours say what it is and what somebody does there, in English and
 * in Arabic. The key is `namespace:key`.
 */

type TPair = readonly [english: string, arabic: string];

const CYCLES: TPair = [
  "A cycle is a period of one or more weeks with the work items planned for it.",
  "الدورة مدة من أسبوع أو أكثر تضم عناصر العمل المخطط لها فيها.",
];
const MODULES: TPair = [
  "A module holds the work items of one part of the project, with a lead and dates of its own.",
  "تضم الوحدة عناصر العمل في جزء من المشروع، ولها قائد وتواريخ خاصة بها.",
];
const VIEWS: TPair = [
  "A view keeps filters, sorting and layout under a name, for you or for everyone in the project.",
  "تحفظ طريقة العرض عوامل التصفية والترتيب والتخطيط باسم واحد، لك أو لكل من في المشروع.",
];
const DOCS: TPair = [
  "Docs hold notes, plans and instructions, next to the work items they are about.",
  "تضم المستندات الملاحظات والخطط والتعليمات إلى جانب عناصر العمل المتعلقة بها.",
];
const PROJECT: TPair = [
  "A project holds the work items, docs and dates of one piece of work.",
  "يضم المشروع عناصر العمل والمستندات والتواريخ لعمل واحد.",
];
const WORK_ITEMS: TPair = [
  "A work item has a title, somebody who does it, a status and dates.",
  "لعنصر العمل عنوان ومكلَّف وحالة وتواريخ.",
];
const STICKIES: TPair = ["Short notes that only you see.", "ملاحظات قصيرة لا يراها غيرك."];
const TOKENS: TPair = [
  "A token lets another program read and change what you can.",
  "يتيح الرمز لبرنامج آخر قراءة ما يمكنك الوصول إليه وتعديله.",
];
const ARCHIVED_ITEMS: TPair = [
  "Work items that are completed or cancelled can be archived. They stay here and can be restored.",
  "يمكن أرشفة عناصر العمل المكتملة أو الملغاة، وتبقى هنا مع إمكانية استعادتها.",
];
const ARCHIVED_CYCLES: TPair = [
  "Completed cycles can be archived. They stay here and can be restored.",
  "يمكن أرشفة الدورات المكتملة، وتبقى هنا مع إمكانية استعادتها.",
];
const ARCHIVED_MODULES: TPair = [
  "Modules that are completed or cancelled can be archived. They stay here and can be restored.",
  "يمكن أرشفة الوحدات المكتملة أو الملغاة، وتبقى هنا مع إمكانية استعادتها.",
];
const ARCHIVED_DOCS: TPair = [
  "Archived docs stay here and can be restored.",
  "تبقى المستندات المؤرشفة هنا مع إمكانية استعادتها.",
];
const FIRST_CYCLE: TPair = ["Create the first cycle", "إنشاء أول دورة"];
const FIRST_MODULE: TPair = ["Create the first module", "إنشاء أول وحدة"];
const FIRST_DOC: TPair = ["Create the first doc", "إنشاء أول مستند"];
const NO_CYCLES: TPair = ["No cycles yet", "لا توجد دورات حتى الآن"];
const NO_MODULES: TPair = ["No modules yet", "لا توجد وحدات حتى الآن"];
const NO_VIEWS: TPair = ["No views yet", "لا توجد طرق عرض حتى الآن"];
const NO_DOCS: TPair = ["No docs yet", "لا توجد مستندات حتى الآن"];
const NO_ITEMS: TPair = ["No work items yet", "لا توجد عناصر عمل حتى الآن"];
const NO_MATCH: TPair = ["No work item matches these filters", "لا يوجد عنصر عمل يطابق عوامل التصفية هذه"];
const NEW_ITEM: TPair = ["New work item", "عنصر عمل جديد"];
const NEW_MODULE: TPair = ["New module", "وحدة جديدة"];
const NEW_CYCLE: TPair = ["New cycle", "دورة جديدة"];
const NEW_PROJECT: TPair = ["New project", "مشروع جديد"];

const EMPTY = "empty-state:project_empty_state.";
const EVERYWHERE = "empty-state:workspace_empty_state.";
const SETTINGS = "empty-state:settings_empty_state.";
const PROJECT_SETTINGS = "project-settings:project_settings.";
const ORG_SETTINGS = "workspace-settings:workspace_settings.";

const PLAIN: Record<string, TPair> = {
  "common:add_project": NEW_PROJECT,
  "common:add_work_item": NEW_ITEM,
  "common:stay_in_the_loop_on_issues_you_are_subscribed_to_enable_this_to_get_notified": [
    "Choose what you are told about the work items that you follow.",
    "تحديد ما يصلك من إشعارات عن عناصر العمل التي تتابعها.",
  ],
  "common:select_or_customize_your_interface_color_scheme": [
    "Light, dark, or like your device.",
    "فاتح أو داكن أو مثل جهازك.",
  ],
  "common:timezone_setting": ["All times are shown in it.", "تُعرض جميع الأوقات بها."],
  "common:language_setting": ["Of the app and of your emails.", "لغة التطبيق ورسائل البريد التي تصلك."],
  "common:exporter.excel.description": ["Work items as an Excel file.", "عناصر العمل في ملف Excel."],
  "common:exporter.xlsx.description": ["Work items as an Excel file.", "عناصر العمل في ملف Excel."],

  [`${EMPTY}no_access.title`]: ["You have no access to this project", "ليس لديك وصول إلى هذا المشروع"],
  [`${EMPTY}no_access.restricted_description`]: [
    "Somebody who manages the project can give you access.",
    "يمكن لمن يدير المشروع منحك الوصول.",
  ],
  [`${EMPTY}work_items.title`]: NO_ITEMS,
  [`${EMPTY}work_items.description`]: WORK_ITEMS,
  [`${EMPTY}work_items.cta_primary`]: ["Create the first work item", "إنشاء أول عنصر عمل"],
  [`${EMPTY}cycles.title`]: NO_CYCLES,
  [`${EMPTY}cycles.description`]: CYCLES,
  [`${EMPTY}cycles.cta_primary`]: FIRST_CYCLE,
  [`${EMPTY}cycle_work_items.title`]: ["No work items in this cycle", "لا توجد عناصر عمل في هذه الدورة"],
  [`${EMPTY}cycle_work_items.description`]: [
    "Create a work item, or add some that exist.",
    "يمكنك إنشاء عنصر عمل أو إضافة عناصر موجودة.",
  ],
  [`${EMPTY}modules.title`]: NO_MODULES,
  [`${EMPTY}modules.description`]: MODULES,
  [`${EMPTY}modules.cta_primary`]: FIRST_MODULE,
  [`${EMPTY}module_work_items.title`]: ["No work items in this module", "لا توجد عناصر عمل في هذه الوحدة"],
  [`${EMPTY}module_work_items.description`]: [
    "Create a work item, or add some that exist.",
    "يمكنك إنشاء عنصر عمل أو إضافة عناصر موجودة.",
  ],
  [`${EMPTY}views.title`]: NO_VIEWS,
  [`${EMPTY}views.description`]: VIEWS,
  [`${EMPTY}no_work_items_in_project.description`]: WORK_ITEMS,
  [`${EMPTY}no_work_items_in_project.cta_primary`]: NEW_ITEM,
  [`${EMPTY}work_item_filter.title`]: NO_MATCH,
  [`${EMPTY}work_item_filter.description`]: ["Change or clear the filters.", "يمكنك تغيير عوامل التصفية أو مسحها."],
  [`${EMPTY}work_item_filter.cta_primary`]: NEW_ITEM,
  [`${EMPTY}pages.title`]: NO_DOCS,
  [`${EMPTY}pages.description`]: DOCS,
  [`${EMPTY}pages.cta_primary`]: FIRST_DOC,
  [`${EMPTY}archive_pages.description`]: ARCHIVED_DOCS,
  [`${EMPTY}intake_sidebar.title`]: ["Nothing in Intake", "لا شيء في الاستقبال"],
  [`${EMPTY}intake_sidebar.description`]: [
    "What people suggest waits here until somebody accepts or declines it.",
    "تنتظر الاقتراحات هنا إلى أن تُقبل أو تُرفض.",
  ],
  [`${EMPTY}intake_sidebar.cta_primary`]: ["New suggestion", "اقتراح جديد"],
  [`${EMPTY}intake_main.title`]: ["Select one to read it", "يمكنك تحديد أحدها لقراءته"],

  [`${EVERYWHERE}archive_work_items.description`]: ARCHIVED_ITEMS,
  [`${EVERYWHERE}archive_cycles.description`]: ARCHIVED_CYCLES,
  [`${EVERYWHERE}archive_modules.description`]: ARCHIVED_MODULES,
  [`${EVERYWHERE}home_widget_quick_links.title`]: [
    "Links that you open often can stand here.",
    "يمكن وضع الروابط التي تفتحها كثيرًا هنا.",
  ],
  [`${EVERYWHERE}inbox_sidebar_all.title`]: [
    "Changes to the work items you follow appear here",
    "تظهر هنا التغييرات في عناصر العمل التي تتابعها",
  ],
  [`${EVERYWHERE}inbox_sidebar_mentions.title`]: [
    "Comments that mention you appear here",
    "تظهر هنا التعليقات التي تشير إليك",
  ],
  [`${EVERYWHERE}views.description`]: VIEWS,
  [`${EVERYWHERE}views.cta_primary`]: NEW_ITEM,
  [`${EVERYWHERE}drafts.title`]: ["No drafts", "لا توجد مسودات"],
  [`${EVERYWHERE}drafts.description`]: [
    "A work item that you begin and do not finish can be kept here.",
    "يمكن الاحتفاظ هنا بعنصر عمل بدأته ولم تكمله.",
  ],
  [`${EVERYWHERE}projects_archived.title`]: ["No archived projects", "لا توجد مشاريع مؤرشفة"],
  [`${EVERYWHERE}projects_archived.description`]: [
    "Archived projects stay here and can be restored.",
    "تبقى المشاريع المؤرشفة هنا مع إمكانية استعادتها.",
  ],
  [`${EVERYWHERE}analytics_projects.title`]: ["No projects to show", "لا توجد مشاريع لعرضها"],
  [`${EVERYWHERE}analytics_work_items.title`]: ["No work items to show", "لا توجد عناصر عمل لعرضها"],
  [`${EVERYWHERE}analytics_no_cycle.title`]: ["No cycles to show", "لا توجد دورات لعرضها"],
  [`${EVERYWHERE}analytics_no_module.title`]: ["No modules to show", "لا توجد وحدات لعرضها"],
  [`${EVERYWHERE}analytics_no_intake.title`]: ["Nothing from Intake to show", "لا شيء من الاستقبال لعرضه"],
  [`${EVERYWHERE}home_widget_stickies.title`]: STICKIES,
  [`${EVERYWHERE}stickies.title`]: ["No stickies yet", "لا توجد ملاحظات لاصقة حتى الآن"],
  [`${EVERYWHERE}stickies.description`]: STICKIES,
  [`${EVERYWHERE}active_cycles.description`]: [
    "A cycle is active when today is between its two dates.",
    "تكون الدورة نشطة عندما يقع اليوم بين تاريخيها.",
  ],

  [`${SETTINGS}estimates.description`]: [
    "Estimates say how big a work item is, in points or in sizes.",
    "توضح التقديرات حجم عنصر العمل بالنقاط أو بالمقاسات.",
  ],
  [`${SETTINGS}labels.description`]: [
    "Labels group work items by a word and a color.",
    "تجمع الوسوم عناصر العمل بكلمة ولون.",
  ],
  [`${SETTINGS}exports.description`]: ["Files that you export are listed here.", "تُدرج هنا الملفات التي تصدّرها."],
  [`${SETTINGS}tokens.title`]: ["No tokens yet", "لا توجد رموز حتى الآن"],
  [`${SETTINGS}tokens.description`]: TOKENS,
  [`${SETTINGS}workspace_tokens.title`]: ["No tokens yet", "لا توجد رموز حتى الآن"],
  [`${SETTINGS}workspace_tokens.description`]: TOKENS,
  [`${SETTINGS}webhooks.title`]: ["No webhooks yet", "لا توجد Webhooks حتى الآن"],

  "home:home.empty.widgets.title": ["No widgets on this page", "لا توجد أدوات في هذه الصفحة"],

  "module:module.select": ["Add to modules", "إضافة إلى وحدات"],

  "project:project_cycles.add_cycle": NEW_CYCLE,
  "project:project_cycles.empty_state.general.title": NO_CYCLES,
  "project:project_cycles.empty_state.general.description": CYCLES,
  "project:project_cycles.empty_state.no_issues.description": [
    "Create a work item, or add some that exist.",
    "يمكنك إنشاء عنصر عمل أو إضافة عناصر موجودة.",
  ],
  "project:project_cycles.empty_state.active.description": [
    "A cycle is active when today is between its two dates.",
    "تكون الدورة نشطة عندما يقع اليوم بين تاريخيها.",
  ],
  "project:project_cycles.empty_state.archived.description": ARCHIVED_CYCLES,
  "project:project_views.empty_state.general.title": NO_VIEWS,
  "project:project_views.empty_state.general.description": VIEWS,
  "project:project_views.empty_state.archived.description": ARCHIVED_DOCS,
  "project:project_views.empty_state.no_archived_issues.description": ARCHIVED_ITEMS,
  "project:project_issues.empty_state.no_issues.title": NO_ITEMS,
  "project:project_issues.empty_state.no_issues.description": WORK_ITEMS,
  "project:project_issues.empty_state.no_archived_issues.description": ARCHIVED_ITEMS,
  "project:project_issues.empty_state.issues_empty_filter.title": NO_MATCH,
  "project:project_module.add_module": NEW_MODULE,
  "project:project_module.empty_state.general.title": NO_MODULES,
  "project:project_module.empty_state.general.description": MODULES,
  "project:project_module.empty_state.no_issues.description": [
    "Create a work item, or add some that exist.",
    "يمكنك إنشاء عنصر عمل أو إضافة عناصر موجودة.",
  ],
  "project:project_module.empty_state.archived.description": ARCHIVED_MODULES,
  "project:project_page.empty_state.general.title": NO_DOCS,
  "project:project_page.empty_state.general.description": DOCS,
  "project:project_page.empty_state.private.description": [
    "Private docs are read only by you, until you share them.",
    "لا يقرأ المستندات الخاصة غيرك إلى أن تشاركها.",
  ],
  "project:project_page.empty_state.archived.description": ARCHIVED_DOCS,

  [`${PROJECT_SETTINGS}general.archive_project.description`]: [
    "An archived project leaves the sidebar. It can still be found under Projects, restored or deleted.",
    "يختفي المشروع المؤرشف من الشريط الجانبي، ويبقى ضمن المشاريع مع إمكانية استعادته أو حذفه.",
  ],
  [`${PROJECT_SETTINGS}members.guest_super_permissions.title`]: [
    "Guests see all work items",
    "يرى الضيوف جميع عناصر العمل",
  ],
  [`${PROJECT_SETTINGS}members.guest_super_permissions.sub_heading`]: [
    "Otherwise they see only those that they created.",
    "وإلا فلا يرون إلا ما أنشؤوه.",
  ],
  [`${PROJECT_SETTINGS}states.description`]: [
    "The steps that a work item goes through, from new to done.",
    "الخطوات التي يمر بها عنصر العمل، من الجديد إلى المنجز.",
  ],
  [`${PROJECT_SETTINGS}labels.description`]: [
    "Words with a color that group work items.",
    "كلمات ملوّنة تجمع عناصر العمل.",
  ],
  [`${PROJECT_SETTINGS}estimates.description`]: [
    "How big a work item is, in points or in sizes.",
    "حجم عنصر العمل بالنقاط أو بالمقاسات.",
  ],
  [`${PROJECT_SETTINGS}estimates.enable_description`]: [
    "Each work item gets a field for its estimate.",
    "يحصل كل عنصر عمل على حقل لتقديره.",
  ],
  [`${PROJECT_SETTINGS}automations.description`]: [
    "What happens in this project by itself.",
    "ما يحدث في هذا المشروع تلقائيًا.",
  ],
  [`${PROJECT_SETTINGS}features.cycles.description`]: [
    "Periods of one or more weeks with the work planned for them.",
    "مدد من أسبوع أو أكثر مع العمل المخطط لها.",
  ],
  [`${PROJECT_SETTINGS}features.cycles.toggle_description`]: [
    "Members can create and edit cycles.",
    "يمكن للأعضاء إنشاء الدورات وتعديلها.",
  ],
  [`${PROJECT_SETTINGS}members.project_lead_description`]: ["Who runs the project.", "من يدير المشروع."],
  [`${PROJECT_SETTINGS}members.default_assignee_description`]: [
    "Who gets a new work item that names nobody.",
    "من يُكلَّف بعنصر العمل الجديد عندما لا يُحدَّد أحد.",
  ],
  [`${PROJECT_SETTINGS}features.modules.description`]: [
    "Parts of the project, each with a lead and dates.",
    "أجزاء من المشروع، لكل منها قائد وتواريخ.",
  ],
  [`${PROJECT_SETTINGS}features.modules.toggle_description`]: [
    "Members can create and edit modules.",
    "يمكن للأعضاء إنشاء الوحدات وتعديلها.",
  ],
  [`${PROJECT_SETTINGS}features.views.description`]: [
    "Filters, sorting and layout, kept under a name.",
    "عوامل التصفية والترتيب والتخطيط محفوظة باسم.",
  ],
  [`${PROJECT_SETTINGS}features.views.toggle_description`]: [
    "Members can create and edit views.",
    "يمكن للأعضاء إنشاء طرق العرض وتعديلها.",
  ],
  [`${PROJECT_SETTINGS}features.pages.description`]: [
    "Notes, plans and instructions next to the work.",
    "ملاحظات وخطط وتعليمات إلى جانب العمل.",
  ],
  [`${PROJECT_SETTINGS}features.pages.toggle_description`]: [
    "Members can create and edit docs.",
    "يمكن للأعضاء إنشاء المستندات وتعديلها.",
  ],
  [`${PROJECT_SETTINGS}features.intake.description`]: [
    "Suggestions wait here until somebody accepts or declines them.",
    "تنتظر الاقتراحات هنا إلى أن تُقبل أو تُرفض.",
  ],
  [`${PROJECT_SETTINGS}features.intake.toggle_description`]: [
    "Everyone in the project can suggest work.",
    "يمكن لكل من في المشروع اقتراح عمل.",
  ],
  [`${PROJECT_SETTINGS}features.time_tracking.toggle_description`]: [
    "Members can record how long they worked.",
    "يمكن للأعضاء تسجيل مدة عملهم.",
  ],
  [`${PROJECT_SETTINGS}empty_state.labels.description`]: [
    "Labels group work items by a word and a color.",
    "تجمع الوسوم عناصر العمل بكلمة ولون.",
  ],

  "settings:account_settings.preferences.description": [
    "Language, colors, time zone and the first day of the week.",
    "اللغة والألوان والمنطقة الزمنية وأول أيام الأسبوع.",
  ],
  "settings:account_settings.notifications.description": [
    "Choose what you are told about.",
    "تحديد ما يصلك من إشعارات.",
  ],
  "settings:account_settings.api_tokens.description": TOKENS,
  "settings:account_settings.activity.description": [
    "What you did in projects and work items.",
    "ما أنجزته في المشاريع وعناصر العمل.",
  ],
  "settings:profile.empty_state.assigned.description": [
    "Work items that somebody gives you appear here.",
    "تظهر هنا عناصر العمل المكلَّف بها.",
  ],
  "settings:profile.empty_state.created.description": [
    "Work items that you create appear here.",
    "تظهر هنا عناصر العمل التي تنشئها.",
  ],
  "settings:profile.empty_state.subscribed.description": [
    "Work items that you follow appear here.",
    "تظهر هنا عناصر العمل التي تتابعها.",
  ],
  "settings:profile.stats.state_distribution.empty": ["No work items yet.", "لا توجد عناصر عمل حتى الآن."],

  "work-item:issue.add.label": NEW_ITEM,

  [`${ORG_SETTINGS}settings.exports.description`]: [
    "Export work items as a file. Finished files are listed below.",
    "تصدير عناصر العمل في ملف. وتُدرج الملفات الجاهزة أدناه.",
  ],
  [`${ORG_SETTINGS}settings.api_tokens.description`]: TOKENS,
  [`${ORG_SETTINGS}settings.members.modal.description`]: [
    "They get an email with a link.",
    "تصلهم رسالة بريد إلكتروني فيها رابط.",
  ],

  "workspace:workspace_analytics.tabs.scope_and_demand": ["Scope and demand", "النطاق والطلب"],
  "workspace:workspace_projects.create.label": NEW_PROJECT,
  "workspace:workspace_projects.empty_state.general.title": ["No projects yet", "لا توجد مشاريع حتى الآن"],
  "workspace:workspace_projects.empty_state.general.description": PROJECT,
  "workspace:workspace_projects.empty_state.no_projects.description": PROJECT,
  "workspace:workspace_views.add_view": ["New view", "طريقة عرض جديدة"],
  "workspace:workspace_pages.empty_state.general.title": NO_DOCS,
  "workspace:workspace_pages.empty_state.general.description": DOCS,
};

export const plain = (language: string, id: string): string | undefined =>
  language === "en" ? PLAIN[id]?.[0] : language === "ar" ? PLAIN[id]?.[1] : undefined;

/** Every key above, for the test that they exist. */
export const PLAIN_KEYS = Object.keys(PLAIN);
