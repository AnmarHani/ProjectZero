// SPDX-License-Identifier: AGPL-3.0-only
// The texts of index.html in English and Arabic, and what moves on the page.

const PICTURES = "images/screens/";

const WORDS = {
  en: {
    page: "ProjectZero: projects, requests and dashboards on your own server",
    skip: "Go to the features",
    nav_features: "Features",
    nav_own: "Yours alone",
    nav_start: "Install",
    nav_guides: "Guides",
    title: "People ask. The right person agrees. It gets done.",
    lead: "ProjectZero keeps the projects, requests and dashboards of your organization in one place, on your own server. In English and Arabic.",
    install: "Install it",
    tour: "Look at the presentation",
    way: "One request on its way",
    features: "What is in it",
    own: "It runs at your place, and tells nobody",
    start: "Three commands and a code",
    guide: "The whole installation guide",
    license: "Free software under the GNU Affero General Public License v3.0.",
    origin: "A modified version of Plane Community Edition 1.5.2, copyright Plane Software, Inc. and contributors.",
    source: "Source code",
    everything: "Everything",
    close: "Close",
  },
  ar: {
    page: "ProjectZero: المشاريع والطلبات ولوحات المعلومات على خادمك",
    skip: "الانتقال إلى المزايا",
    nav_features: "المزايا",
    nav_own: "ملكك وحدك",
    nav_start: "التثبيت",
    nav_guides: "الأدلة",
    title: "طلبٌ يصل، وموافقة ممن يعنيه الأمر، وعملٌ يُنجز.",
    lead: "يجمع ProjectZero مشاريع مؤسستك وطلباتها ولوحات معلوماتها في مكان واحد، على خادمك أنت، وبالعربية والإنجليزية.",
    install: "تثبيت التطبيق",
    tour: "مشاهدة العرض التقديمي",
    way: "رحلة طلب واحد",
    features: "ماذا يقدّم؟",
    own: "يعمل عندك، ولا يخبر أحدًا",
    start: "ثلاثة أوامر ورمز واحد",
    guide: "دليل التثبيت الكامل",
    license: "برنامج حر بموجب رخصة GNU Affero General Public License v3.0.",
    origin: "نسخة معدّلة من Plane Community Edition 1.5.2، وحقوق النسخ لشركة Plane Software, Inc. والمساهمين.",
    source: "الشيفرة المصدرية",
    everything: "الكل",
    close: "إغلاق",
  },
};

// [picture, English name, English line, Arabic name, Arabic line]
const WAY = [
  [
    "request-form",
    "Ask",
    "Nour needs a new till printer. The form asks only what IT has to know.",
    "الطلب",
    "تحتاج نور إلى طابعة جديدة للصندوق، ولا يسأل النموذج إلا عمّا يلزم.",
  ],
  [
    "decision",
    "Agree",
    "Layla sees what waits for her, since when, and decides with a note.",
    "الموافقة",
    "ترى ليلى ما ينتظر قرارها ومنذ متى، وتقرر مع ملاحظة.",
  ],
  [
    "requests",
    "Do",
    "Dina takes it from the queue. Nour can see who has it.",
    "التنفيذ",
    "تأخذ دينا الطلب من القائمة، وتعرف نور من يعمل عليه.",
  ],
  [
    "dashboard",
    "See",
    "The numbers are there, and nobody had to write a report.",
    "المتابعة",
    "الأرقام حاضرة، ولم يكتب أحد تقريرًا.",
  ],
];

const AREAS = {
  plan: ["Plan", "التخطيط"],
  requests: ["Requests", "الطلبات"],
  automate: ["Automate", "الأتمتة"],
  understand: ["Understand", "المتابعة"],
  write: ["Meet and write", "الاجتماعات والكتابة"],
  control: ["Control", "الإدارة"],
};

// `at` is the part of the picture that the card shows, on a page 1440 wide: its corner (from the right in Arabic), and
// how wide it is. An open card plays its `clip`.
const CARDS = [
  {
    area: "plan",
    picture: "timeline",
    clip: "timeline",
    at: [260, 140, 1180],
    en: [
      "A timeline that moves along",
      "Drag a date, and see what it pushes.",
      [
        "Link tasks that wait for each other",
        "Milestones and phases in one chart",
        "Nothing moves until you agree to it",
      ],
    ],
    ar: [
      "خط زمني يتحرك معك",
      "عند سحب تاريخ يظهر ما يتأثر به.",
      ["ربط المهام التي ينتظر بعضها بعضًا", "المعالم الرئيسية والمراحل في مخطط واحد", "لا يتغير شيء قبل موافقتك"],
    ],
  },
  {
    area: "plan",
    picture: "board",
    clip: "create-a-work-item",
    at: [275, 100, 700],
    en: [
      "Five ways to look at work",
      "List, board, calendar, table and timeline show the same tasks.",
      [
        "Group and sort by any field, your own included",
        "Save a view and share it with a team",
        "Works on a phone too",
      ],
    ],
    ar: [
      "خمس طرق لعرض العمل",
      "القائمة واللوحة والتقويم والجدول والخط الزمني تعرض المهام نفسها.",
      ["التجميع والترتيب حسب أي حقل، ومنها حقولك الخاصة", "حفظ طريقة العرض ومشاركتها مع فريق", "تعمل على الهاتف أيضًا"],
    ],
  },
  {
    area: "plan",
    picture: "table",
    at: [262, 88, 690],
    en: [
      "Your own fields and types",
      "Add prices, choices, ratings or formulas to any task.",
      [
        "Fields that calculate and stay up to date",
        "Say who may see a field and who may change it",
        "Statuses that fit how your teams work",
      ],
    ],
    ar: [
      "حقول وأنواع خاصة بك",
      "إضافة أسعار أو خيارات أو تقييمات أو صيغ حسابية إلى أي مهمة.",
      ["حقول تحسب قيمتها وتبقى محدّثة", "تحديد من يرى الحقل ومن يعدّله", "حالات تناسب طريقة عمل فرقك"],
    ],
  },
  {
    area: "plan",
    picture: "templates",
    at: [345, 270, 680],
    en: [
      "Templates with dates",
      "Create a whole project, planned around your working days.",
      [
        "One task, a cycle or a complete project",
        "Create many at once from a table",
        "Work that comes back every week or month",
      ],
    ],
    ar: [
      "قوالب بتواريخها",
      "إنشاء مشروع كامل مخطط وفق أيام عملكم.",
      ["مهمة واحدة أو دورة أو مشروع كامل", "إنشاء عدة نسخ دفعة واحدة من جدول", "عمل يتكرر كل أسبوع أو شهر"],
    ],
  },
  {
    area: "plan",
    picture: "workload",
    at: [275, 150, 690],
    en: [
      "Who has too much",
      "Compare planned hours with the hours each person has.",
      [
        "Holidays and leave are taken into account",
        "Move a task to another person or week",
        "Tasks without an estimate are listed, not hidden",
      ],
    ],
    ar: [
      "من لديه أكثر من طاقته",
      "مقارنة الساعات المخططة بالساعات المتاحة لكل شخص.",
      ["العطلات والإجازات محسوبة", "نقل مهمة إلى شخص آخر أو أسبوع آخر", "المهام بلا تقدير تظهر في قائمة ولا تُخفى"],
    ],
  },
  {
    area: "plan",
    picture: "import",
    at: [220, 125, 998],
    en: [
      "Bring your spreadsheet",
      "Import tasks from Excel or CSV, and take it back for a day.",
      [
        "Columns are matched by name in both languages",
        "See problems row by row before anything is created",
        "Undo within 24 hours",
      ],
    ],
    ar: [
      "استيراد جداولك",
      "استيراد المهام من Excel أو CSV مع إمكان التراجع ليوم كامل.",
      ["مطابقة الأعمدة بأسمائها في اللغتين", "عرض المشكلات صفًا بصف قبل إنشاء أي شيء", "التراجع خلال 24 ساعة"],
    ],
  },
  {
    area: "requests",
    picture: "requests",
    clip: "send-a-request",
    at: [262, 90, 1178],
    en: [
      "A front door for every department",
      "Leave, purchases, laptops, repairs: each with its own form.",
      [
        "Questions that appear only when they matter",
        "Time targets, with a warning before they pass",
        "The person who asked always sees who has it",
      ],
    ],
    ar: [
      "باب واحد لكل قسم",
      "إجازات ومشتريات وأجهزة وصيانة، ولكل منها نموذجه.",
      ["أسئلة لا تظهر إلا عند الحاجة", "مهل زمنية مع تنبيه قبل انقضائها", "يعرف صاحب الطلب دائمًا من يعمل عليه"],
    ],
  },
  {
    area: "requests",
    picture: "decision",
    clip: "approve-a-request",
    at: [655, 60, 770],
    en: [
      "Approvals in one place",
      "See what waits for you, since when, and decide with a note.",
      [
        "Steps by manager, role, team or amount",
        "A stand-in decides while somebody is on leave",
        "Nobody approves their own request",
      ],
    ],
    ar: [
      "الموافقات في مكان واحد",
      "عرض ما ينتظر قرارك ومنذ متى، والبت فيه مع ملاحظة.",
      ["خطوات حسب المدير أو الدور أو الفريق أو المبلغ", "بديل يقرر أثناء الإجازة", "لا أحد يوافق على طلبه بنفسه"],
    ],
  },
  {
    area: "requests",
    picture: "form",
    at: [285, 200, 565],
    en: [
      "Forms for everybody",
      "Ask your people or the public, and see the answers as charts.",
      [
        "Anonymous if you want, then nothing about the person is kept",
        "Take over Google Forms and Excel sheets",
        "Protection against robots without outside services",
      ],
    ],
    ar: [
      "استبيانات للجميع",
      "سؤال موظفيك أو العموم، وعرض الإجابات في رسوم بيانية.",
      [
        "مجهولة الهوية عند الرغبة، فلا يُحفظ شيء عن الشخص",
        "استيراد نماذج Google وجداول Excel",
        "حماية من البرامج الآلية دون خدمات خارجية",
      ],
    ],
  },
  {
    area: "automate",
    picture: "automation",
    clip: "automations",
    at: [285, 306, 1160],
    en: [
      "Automations you can see",
      "Draw what should happen on a canvas, test it, publish it.",
      [
        "Branches, loops, waiting and approvals",
        "Every run shows which way it went and why",
        "It can do only what the person who made it may do",
      ],
    ],
    ar: [
      "أتمتة تراها بعينك",
      "رسم ما يجب أن يحدث على مساحة مفتوحة، ثم تجربته ونشره.",
      ["تفرعات وتكرار وانتظار وموافقات", "يُظهر كل تشغيل المسار الذي سلكه وسببه", "لا تفعل إلا ما يحق لمن أنشأها"],
    ],
  },
  {
    area: "automate",
    picture: "connections",
    at: [320, 85, 798],
    en: [
      "Connected to the rest",
      "Slack, Teams, Google, Microsoft 365 or any web service.",
      [
        "Secrets are encrypted and never shown again",
        "Calls any API and goes on by its answer",
        "Admins decide what may leave the server",
      ],
    ],
    ar: [
      "متصل بما لديك",
      "Slack وTeams وGoogle وMicrosoft 365 أو أي خدمة ويب.",
      [
        "الأسرار مشفّرة ولا تُعرض مرة أخرى",
        "يستدعي أي واجهة API ويكمل حسب ردها",
        "المسؤولون يقررون ما يجوز أن يغادر الخادم",
      ],
    ],
  },
  {
    area: "automate",
    picture: "assistant",
    at: [1080, 90, 345],
    en: [
      "An assistant that asks first",
      "Ask in your own words, typed or spoken. Nothing happens until you confirm.",
      [
        "Finds work, explains the app, prepares changes",
        "Runs with your own AI server, or with none",
        "Sees only what you may see",
      ],
    ],
    ar: [
      "مساعد يسأل قبل أن يفعل",
      "الطلب بكلماتك، كتابةً أو صوتًا. ولا يحدث شيء قبل تأكيدك.",
      [
        "يعثر على العمل ويشرح التطبيق ويُعدّ التغييرات",
        "يعمل بخادم ذكاء اصطناعي خاص بك، أو بدونه",
        "لا يرى إلا ما يحق لك رؤيته",
      ],
    ],
  },
  {
    area: "automate",
    picture: "programs",
    at: [355, 95, 710],
    en: [
      "Your AI agent can work here too",
      "Connect Claude, Cursor or a program of your own. It works through a token you control.",
      [
        "A token reaches only the areas and projects you choose",
        "Every change carries the program's name",
        "Admins can switch it off for everyone",
      ],
    ],
    ar: [
      "وكيلك الذكي يعمل هنا أيضًا",
      "اربط Claude أو Cursor أو برنامجك الخاص، فيعمل عبر رمز وصول تتحكم فيه.",
      [
        "لا يصل الرمز إلا إلى المجالات والمشاريع التي تختارها",
        "كل تغيير يحمل اسم البرنامج",
        "يستطيع المسؤولون إيقافه للجميع",
      ],
    ],
  },
  {
    area: "understand",
    picture: "dashboard",
    clip: "build-a-dashboard",
    at: [278, 140, 1162],
    en: [
      "Dashboards that start with a question",
      "Who has too much? What is late? Pick one, and it is built.",
      [
        "Nine ready ones, and your own from a sentence",
        "Open any number to see what is behind it",
        "Everyone sees only what they may open",
      ],
    ],
    ar: [
      "لوحات تبدأ بسؤال",
      "من لديه عمل كثير؟ ما الذي تأخر؟ اختيار سؤال يكفي لبنائها.",
      ["تسع لوحات جاهزة، ولوحتك الخاصة من جملة واحدة", "فتح أي رقم لعرض ما وراءه", "كل شخص يرى ما يحق له فقط"],
    ],
  },
  {
    area: "understand",
    picture: "time",
    at: [745, 142, 690],
    en: [
      "Time and budgets",
      "Start a timer or log hours, and compare them with the plan.",
      ["Several timers at once", "Expenses and hourly rates in your currency", "A warning at 80% of the budget"],
    ],
    ar: [
      "الوقت والميزانيات",
      "تشغيل مؤقّت أو تسجيل الساعات ومقارنتها بالخطة.",
      ["عدة مؤقّتات في الوقت نفسه", "المصروفات وتكلفة الساعة بعملتك", "تنبيه عند بلوغ 80% من الميزانية"],
    ],
  },
  {
    area: "understand",
    picture: "report",
    at: [712, 112, 706],
    en: [
      "Clients and PDF reports",
      "Hand over a plan or a progress report with both logos on it.",
      [
        "See the pages while you choose what goes in",
        "Names, time and money stay out until you add them",
        "Clients never need an account",
      ],
    ],
    ar: [
      "العملاء وتقارير PDF",
      "تسليم خطة أو تقرير إنجاز يحمل الشعارين.",
      ["عرض الصفحات أثناء اختيار محتواها", "الأسماء والوقت والمال لا تظهر إلا إذا أضفتها", "لا يحتاج العميل إلى حساب"],
    ],
  },
  {
    area: "understand",
    picture: "projects",
    at: [280, 98, 560],
    en: [
      "All projects at a glance",
      "Health, dates, progress and money of every project in one table.",
      ["A suggested health with its reasons", "Save the table as a view", "Export it to Excel"],
    ],
    ar: [
      "جميع المشاريع في نظرة",
      "وضع كل مشروع ومواعيده وإنجازه وتكلفته في جدول واحد.",
      ["وضع مقترح مع أسبابه", "حفظ الجدول كطريقة عرض", "تصديره إلى Excel"],
    ],
  },
  {
    area: "write",
    picture: "meetings",
    at: [262, 195, 1178],
    en: [
      "Meetings that lead somewhere",
      "Notes and next steps stay with the project, not in a mailbox.",
      ["Turn an action item into a task", "Bring in bookings from Calendly", "Share your calendar with a colleague"],
    ],
    ar: [
      "اجتماعات لها نتيجة",
      "الملاحظات والخطوات التالية تبقى مع المشروع لا في صندوق البريد.",
      ["تحويل بند عمل إلى مهمة", "إحضار الحجوزات من Calendly", "مشاركة تقويمك مع زميل"],
    ],
  },
  {
    area: "write",
    picture: "doc",
    at: [280, 85, 800],
    en: [
      "Docs beside the work",
      "Write together, and choose who can read it.",
      [
        "Several people in one doc at the same time",
        "Share with people, teams or departments",
        "Sticky notes for what is only yours",
      ],
    ],
    ar: [
      "مستندات بجانب العمل",
      "الكتابة معًا وتحديد من يقرأ.",
      ["عدة أشخاص في مستند واحد في الوقت نفسه", "المشاركة مع أشخاص أو فرق أو أقسام", "ملاحظات لاصقة لما يخصك وحدك"],
    ],
  },
  {
    area: "control",
    picture: "roles",
    at: [300, 248, 1085],
    en: [
      "One set of permissions",
      "Give a role on a department, folder or project, and it counts for all inside.",
      [
        "Roles you can shape yourself",
        "Teams and departments get access like people do",
        "Guests see only what is shared with them",
      ],
    ],
    ar: [
      "صلاحيات في مكان واحد",
      "منح دور على قسم أو مجلد أو مشروع يشمل كل ما بداخله.",
      ["أدوار تشكّلها بنفسك", "تُمنح الصلاحيات للفرق والأقسام كما تُمنح للأشخاص", "لا يرى الضيوف إلا ما شورك معهم"],
    ],
  },
  {
    area: "control",
    picture: "audit",
    at: [305, 275, 780],
    en: [
      "Nobody looks in secret",
      "Private requests stay private, also for admins.",
      [
        "Emergency access needs a reason and ends by itself",
        "The department is told at once",
        "The audit log cannot be edited",
      ],
    ],
    ar: [
      "لا أحد يطّلع سرًا",
      "الطلبات الخاصة تبقى خاصة، حتى عن المسؤولين.",
      ["وصول الطوارئ يتطلب سببًا وينتهي تلقائيًا", "يُبلَّغ القسم فورًا", "سجل التدقيق لا يمكن تعديله"],
    ],
  },
  {
    area: "control",
    picture: "setup",
    at: [70, 255, 530],
    en: [
      "Set up in one sitting",
      "A guide asks for your name, logo, people and departments. Skip what can wait.",
      [
        "Your logo in the app, in emails and in the browser tab",
        "Sign-in with Google, GitHub, GitLab or a password",
        "Choose which emails people get",
      ],
    ],
    ar: [
      "إعداد في جلسة واحدة",
      "دليل يسأل عن الاسم والشعار والأشخاص والأقسام، ويمكن تأجيل أي خطوة.",
      [
        "شعارك في التطبيق والبريد وعلامة تبويب المتصفح",
        "تسجيل الدخول عبر Google أو GitHub أو GitLab أو بكلمة مرور",
        "تحديد الرسائل التي تصل بالبريد",
      ],
    ],
  },
  {
    area: "control",
    picture: "home",
    picture_language: "ar",
    at: [265, 95, 800],
    en: [
      "Arabic that reads right",
      "Every screen is mirrored and written in Arabic, not translated word by word.",
      [
        "Each person picks their own language",
        "Reports and emails follow the reader",
        "Week starts and holidays as your organization has them",
      ],
    ],
    ar: [
      "عربية كما تُقرأ",
      "كل شاشة معكوسة ومكتوبة بالعربية، لا مترجمة كلمة بكلمة.",
      ["يختار كل شخص لغته", "التقارير والرسائل بلغة قارئها", "بداية الأسبوع والعطلات كما في مؤسستك"],
    ],
  },
];

const FACTS = {
  en: [
    [
      "The data is on your server.",
      "Database, files and backups are where you put them. The app sends no usage data to anybody, and a test fails if that ever changes.",
    ],
    [
      "Nothing goes out unless you connect it.",
      "Your email server, a sign-in provider, an AI server, Calendly: each is off until an admin sets it up.",
    ],
    [
      "AI is your choice.",
      "Use a model on your own server, a provider you trust, or leave it off. The rest works without it.",
    ],
    [
      "You can read every line.",
      "It is free software. Look at it, change it, and keep it, whatever happens to anybody else.",
    ],
  ],
  ar: [
    [
      "البيانات على خادمك.",
      "قاعدة البيانات والملفات والنسخ الاحتياطية حيث تضعها. ولا يرسل التطبيق بيانات استخدام إلى أحد، وهناك اختبار يفشل إن تغيّر ذلك.",
    ],
    [
      "لا يخرج شيء ما لم تصله بنفسك.",
      "خادم البريد ومزود تسجيل الدخول وخادم الذكاء الاصطناعي وCalendly: كلها متوقفة إلى أن يعدّها أحد المسؤولين.",
    ],
    ["الذكاء الاصطناعي اختيارك.", "نموذج على خادمك، أو مزود تثق به، أو بلا ذكاء اصطناعي. وما عداه يعمل بدونه."],
    ["يمكنك قراءة كل سطر.", "إنه برنامج حر، لك أن تطّلع عليه وتعدّله وتحتفظ به أيًا كان ما يحدث لغيرك."],
  ],
};

const STEPS = {
  en: [
    "Get the code on a computer with Docker and 8 GB of memory.",
    "Run <code>deployments/projectzero/prepare.sh</code> with the address people will open and that of your load balancer, if there is one. It writes the settings with fresh passwords.",
    "Start it, open the address and enter the setup code from the log. A guide does the rest with you.",
  ],
  ar: [
    "تنزيل الشيفرة على جهاز فيه Docker وذاكرة 8 غيغابايت.",
    'تشغيل <code dir="ltr">deployments/projectzero/prepare.sh</code> مع العنوان الذي سيفتحه الناس وعنوان موازن الحمل إن وُجد، فيكتب الإعدادات بكلمات مرور جديدة.',
    "تشغيل التطبيق وفتح العنوان وإدخال رمز الإعداد من السجل، ثم يكمل الدليل معك.",
  ],
};

const $ = (id) => document.getElementById(id);
const make = (tag, fields = {}, ...inside) => {
  const element = Object.assign(document.createElement(tag), fields);
  element.append(...inside);
  return element;
};
let language = "en";
let area = null;
let stop = 0;
const picture = (name, spoken = language) => `${PICTURES}${name}-${spoken}-light.webp`;
/** A recording of the app, for those who do not mind what moves. */
const moving = (name) =>
  name && !matchMedia("(prefers-reduced-motion: reduce)").matches && `images/clips/${name}-${language}.gif`;

function showStop(at) {
  stop = at;
  $("stops").style.setProperty("--at", at);
  for (const [number, tab] of [...$("stops").querySelectorAll("button")].entries()) {
    tab.setAttribute("aria-selected", number === at);
    tab.tabIndex = number === at ? 0 : -1;
  }
  const [name, title, line, titleAr, lineAr] = WAY[at];
  const image = $("stage").firstElementChild;
  image.src = picture(name);
  image.alt = language === "ar" ? `${titleAr}: ${lineAr}` : `${title}: ${line}`;
}

function openCard(card) {
  const [title, line, facts] = card[language];
  const image = $("open").querySelector("img");
  image.src = moving(card.clip) || picture(card.picture, card.picture_language);
  image.alt = title;
  $("open-title").textContent = title;
  $("open-line").textContent = line;
  $("open-facts").replaceChildren(...facts.map((fact) => make("li", { textContent: fact })));
  $("open").showModal();
}

function showCards() {
  const names = [
    [null, WORDS[language].everything],
    ...Object.entries(AREAS).map(([key, both]) => [key, both[language === "ar" ? 1 : 0]]),
  ];
  $("areas").replaceChildren(
    ...names.map(([key, name]) => {
      const button = make("button", { type: "button", textContent: name, onclick: () => ((area = key), showCards()) });
      button.setAttribute("aria-pressed", key === area);
      return button;
    })
  );
  const shown = CARDS.filter((card) => !area || card.area === area);
  $("cards").replaceChildren(
    ...shown.map((card, at) => {
      const [title, line] = card[language];
      const [x, y, width] = card.at;
      const part = make("img", { src: picture(card.picture, card.picture_language), alt: "", loading: "lazy" });
      part.style.cssText = `width:${144000 / width}%;margin-block-start:${(-100 * y) / width}%;margin-inline-start:${(-100 * x) / width}%`;
      const crop = make(
        "span",
        { className: "crop", dir: (card.picture_language ?? language) === "ar" ? "rtl" : "ltr" },
        part
      );
      const isFirst = at === 0 || shown[at - 1].area !== card.area;
      return make(
        "li",
        { className: isFirst ? "first" : "" },
        make(
          "button",
          { type: "button", onclick: () => openCard(card) },
          crop,
          make("h3", { textContent: title }),
          make("p", { textContent: line })
        )
      );
    })
  );
}

function show(wanted) {
  language = wanted;
  const words = WORDS[language],
    isArabic = language === "ar";
  document.documentElement.lang = language;
  document.documentElement.dir = isArabic ? "rtl" : "ltr";
  document.title = words.page;
  for (const element of document.querySelectorAll("[data-t]")) element.textContent = words[element.dataset.t];
  for (const element of document.querySelectorAll("[data-label]"))
    element.setAttribute("aria-label", words[element.dataset.label]);
  document.querySelector("[data-guides]").href =
    `https://github.com/AnmarHani/ProjectZero/blob/main/docs/guides/${language}/README.md`;
  document.querySelector("[data-tour]").href = `presentation/index.html?lang=${language}`;
  $("tongue").textContent = isArabic ? "English" : "العربية";
  $("tongue").lang = isArabic ? "en" : "ar";
  $("stops").replaceChildren(
    ...WAY.map(([, title, line, titleAr, lineAr], at) => {
      const tab = make(
        "button",
        { type: "button", onclick: () => showStop(at) },
        make("strong", { textContent: isArabic ? titleAr : title }),
        make("span", { textContent: isArabic ? lineAr : line })
      );
      tab.setAttribute("role", "tab");
      tab.setAttribute("aria-controls", "stage");
      return make("li", { role: "presentation" }, tab);
    })
  );
  $("facts").replaceChildren(
    ...FACTS[language].map(([title, line]) =>
      make("div", {}, make("dt", { textContent: title }), make("dd", { textContent: line }))
    )
  );
  $("steps").replaceChildren(...STEPS[language].map((step) => make("li", { innerHTML: step })));
  showStop(stop);
  showCards();
}

$("tongue").addEventListener("click", () => {
  show(language === "ar" ? "en" : "ar");
  history.replaceState(null, "", `?lang=${language}${location.hash}`);
});
$("stops").addEventListener("keydown", (event) => {
  const forward = document.documentElement.dir === "rtl" ? "ArrowLeft" : "ArrowRight";
  const step = {
    ArrowDown: 1,
    ArrowUp: -1,
    ArrowLeft: forward === "ArrowLeft" ? 1 : -1,
    ArrowRight: forward === "ArrowRight" ? 1 : -1,
  }[event.key];
  if (!step) return;
  event.preventDefault();
  showStop((stop + step + WAY.length) % WAY.length);
  $("stops").querySelectorAll("button")[stop].focus();
});
$("open").addEventListener("click", (event) => event.target === $("open") && $("open").close());

const asked = new URLSearchParams(location.search).get("lang") ?? navigator.language.slice(0, 2);
show(asked === "ar" ? "ar" : "en");
