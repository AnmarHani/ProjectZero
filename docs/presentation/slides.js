// SPDX-License-Identifier: AGPL-3.0-only
// The slides in English and Arabic: what is shown, and what the person beside it may say.

const SLIDES = [
  {
    look: "title",
    en: [
      "Where a request becomes finished work",
      "Projects, requests and dashboards for one organization, on its own server.",
    ],
    ar: ["من الطلب إلى العمل المنجز", "المشاريع والطلبات ولوحات المعلومات لمؤسسة واحدة، على خادمها."],
    say: ["Two minutes for the idea, ten for the pictures.", "دقيقتان للفكرة وعشر للصور."],
  },
  {
    look: "statement",
    five: true,
    en: [
      "Today, one request travels through five tools",
      "",
      ["An email", "A chat", "A spreadsheet", "A task list", "And someone asks: where is it?"],
    ],
    ar: [
      "اليوم يمر الطلب الواحد بخمس أدوات",
      "",
      ["رسالة بريد", "محادثة", "جدول بيانات", "قائمة مهام", "ثم يسأل أحدهم: أين وصل؟"],
    ],
    say: ["Ask the room for their last example.", "سؤال الحاضرين عن آخر مثال مرّ بهم."],
  },
  {
    look: "statement",
    five: true,
    one: true,
    en: ["Here it travels through one", "", ["Asked", "Agreed", "Planned", "Done", "Everybody can see it"]],
    ar: ["وهنا يمر بأداة واحدة", "", ["طُلب", "وُوفق عليه", "خُطّط له", "أُنجز", "ويراه الجميع"]],
    say: ["The rest of the slides follow this line.", "تتبع بقية الشرائح هذا الخط."],
  },
  {
    picture: "request-form",
    en: ["Ask", "Each department has its own form. It asks only what it needs."],
    ar: ["الطلب", "لكل قسم نموذجه، ولا يسأل إلا عمّا يلزم."],
    say: ["Questions appear when an earlier answer calls for them.", "تظهر الأسئلة عندما تستدعيها إجابة سابقة."],
  },
  {
    picture: "decision",
    isFarSide: true,
    clip: "approve-a-request",
    en: ["Agree", "What waits for you, since when, and your answer in one click."],
    ar: ["الموافقة", "ما ينتظر قرارك ومنذ متى، والرد بنقرة واحدة."],
    say: ["If somebody is on leave, their stand-in decides.", "إذا كان أحدهم في إجازة قرّر بديله."],
  },
  {
    picture: "timeline",
    clip: "timeline",
    en: ["Do", "Move a date, and see what else moves with it."],
    ar: ["التنفيذ", "عند تحريك تاريخ يظهر ما يتحرك معه."],
    say: [
      "The same tasks are also a list, a board, a calendar and a table.",
      "المهام نفسها تظهر أيضًا كقائمة ولوحة وتقويم وجدول.",
    ],
  },
  {
    picture: "dashboard",
    clip: "build-a-dashboard",
    en: ["See", "Start with a question. The dashboard is the answer."],
    ar: ["المتابعة", "البداية سؤال، واللوحة هي الجواب."],
    say: ["Open a number to see the tasks behind it.", "فتح أي رقم يُظهر المهام التي وراءه."],
  },
  {
    picture: "automation",
    isFarSide: true,
    clip: "automations",
    en: ["Let it run", "Draw what should happen. Test it. Publish it."],
    ar: ["دعه يعمل", "رسم ما يجب أن يحدث، ثم تجربته، ثم نشره."],
    say: ["Every run can be opened, step by step.", "يمكن فتح كل تشغيل خطوة بخطوة."],
  },
  {
    picture: "form",
    en: ["Ask everybody", "Forms for your people or the public, with the answers as charts."],
    ar: ["سؤال الجميع", "استبيانات لموظفيك أو للعموم، وإجاباتها في رسوم بيانية."],
    say: ["Answers from Google Forms and Excel can come along.", "يمكن استيراد الإجابات من نماذج Google وExcel."],
  },
  {
    picture: "report",
    isFarSide: true,
    en: ["Show your clients", "A plan or a progress report as a PDF, with both logos."],
    ar: ["للعملاء", "خطة أو تقرير إنجاز بصيغة PDF يحمل الشعارين."],
    say: ["Names, hours and money stay out until you add them.", "الأسماء والساعات والمبالغ لا تظهر إلا إذا أُضيفت."],
  },
  {
    picture: "assistant",
    isFarSide: true,
    en: ["Or just say it", "The assistant prepares the change. You confirm it."],
    ar: ["أو قلها فحسب", "يُعدّ المساعد التغيير، وأنت تؤكده."],
    say: ["It works with an AI server of your own, or stays off.", "يعمل بخادم ذكاء اصطناعي خاص بك، أو يبقى متوقفًا."],
  },
  {
    picture: "programs",
    en: ["Or let your agent do it", "Claude, Cursor or a program of your own works through a token you control."],
    ar: ["أو دع وكيلك يتولاها", "يعمل Claude أو Cursor أو برنامجك الخاص عبر رمز وصول تتحكم فيه."],
    say: [
      "Each change carries the program's name, and an admin can switch it off.",
      "كل تغيير يحمل اسم البرنامج، ويستطيع المسؤول إيقافه.",
    ],
  },
  {
    look: "dark",
    en: [
      "It runs at your place, and tells nobody",
      "No usage data leaves the server. Private requests stay private, also for admins.",
    ],
    ar: ["يعمل عندك ولا يخبر أحدًا", "لا تغادر بيانات الاستخدام الخادم، والطلبات الخاصة تبقى خاصة حتى عن المسؤولين."],
    say: [
      "Emergency access needs a reason, ends by itself, and the department is told.",
      "وصول الطوارئ يتطلب سببًا وينتهي تلقائيًا ويُبلَّغ به القسم.",
    ],
  },
  {
    look: "start",
    en: ["Start this afternoon", "A guide asks for your name, logo, people and departments."],
    ar: ["ابدأ اليوم", "دليل يسأل عن الاسم والشعار والأشخاص والأقسام."],
    say: ["You need a computer with Docker.", "يلزم جهاز فيه Docker."],
  },
  {
    look: "dark",
    en: ["Free software, yours to keep", "github.com/AnmarHani/ProjectZero"],
    ar: ["برنامج حر، ويبقى لك", "github.com/AnmarHani/ProjectZero"],
    say: [
      "GNU Affero General Public License v3.0. A modified version of Plane Community Edition.",
      "رخصة GNU Affero General Public License v3.0، وهو نسخة معدّلة من Plane Community Edition.",
    ],
  },
];
const COMMANDS = `git clone https://github.com/AnmarHani/ProjectZero.git
cd ProjectZero
deployments/projectzero/prepare.sh https://desk.example.com
docker compose up -d --build`;
const WORDS = {
  en: {
    page: "ProjectZero in 15 pictures",
    back: "Back",
    next: "Next",
    say: "Notes",
    tongue: "العربية",
    all: "All features",
  },
  ar: {
    page: "ProjectZero في 15 صورة",
    back: "السابق",
    next: "التالي",
    say: "الملاحظات",
    tongue: "English",
    all: "جميع المزايا",
  },
};

const $ = (id) => document.getElementById(id);
const make = (tag, fields = {}, ...inside) => {
  const element = Object.assign(document.createElement(tag), fields);
  element.append(...inside);
  return element;
};
const asked = new URLSearchParams(location.search).get("lang") ?? navigator.language.slice(0, 2);
let language = asked === "ar" ? "ar" : "en";
let now = Math.min(Math.max(Number(location.hash.slice(1)) || 1, 1), SLIDES.length) - 1;

const isStill = matchMedia("(prefers-reduced-motion: reduce)").matches;
const still = (slide) => `../images/screens/${slide.picture}-${language}-light.webp`;
/** The slide that is shown plays its recording from the start. On paper, and for those who mind, it is a picture. */
function play(slide, isNow) {
  const image = $("slides").children[SLIDES.indexOf(slide)].querySelector(".beside img");
  image.classList.toggle("moves", isNow);
  image.src = isNow ? `../images/clips/${slide.clip}-${language}.gif` : still(slide);
}

function drawn(slide) {
  const [title, line, points] = slide[language];
  const text = [make("h2", { textContent: title }), line && make("p", { textContent: line })].filter(Boolean);
  if (slide.picture) {
    const image = make("img", {
      src: still(slide),
      alt: `${title}: ${line}`,
      // What the slide is about stands at the far side of the picture.
      className: slide.isFarSide ? "far" : "",
    });
    return make("section", { className: "slide beside" }, make("div", {}, make("div", {}, ...text), image));
  }
  if (slide.look === "title") text.unshift(make("img", { src: "../images/logo.svg", alt: "ProjectZero" }));
  if (points)
    text.push(make("ul", { className: "five" }, ...points.map((point) => make("li", { textContent: point }))));
  if (slide.look === "start") text.push(make("code", { textContent: COMMANDS }));
  return make("section", { className: `slide ${slide.look} ${slide.one ? "one" : ""}` }, make("div", {}, ...text));
}

function go(to) {
  now = Math.min(Math.max(to, 0), SLIDES.length - 1);
  for (const [number, slide] of [...$("slides").children].entries()) slide.classList.toggle("now", number === now);
  if (!isStill) for (const slide of SLIDES) if (slide.clip) play(slide, slide === SLIDES[now]);
  $("where").textContent = `${now + 1} / ${SLIDES.length}`;
  $("notes").textContent = SLIDES[now].say[language === "ar" ? 1 : 0];
  history.replaceState(null, "", `?lang=${language}#${now + 1}`);
}

function show(wanted) {
  language = wanted;
  document.documentElement.lang = language;
  document.documentElement.dir = language === "ar" ? "rtl" : "ltr";
  document.title = WORDS[language].page;
  for (const id of ["back", "next", "say", "tongue", "all"]) $(id).textContent = WORDS[language][id];
  $("all").href = `../index.html?lang=${language}`;
  $("paper").href = `ProjectZero-${language}.pdf`;
  $("slides").replaceChildren(...SLIDES.map(drawn));
  go(now);
}

addEventListener("beforeprint", () => SLIDES.forEach((slide) => slide.clip && play(slide, false)));
const forward = () => (language === "ar" ? "ArrowLeft" : "ArrowRight");
addEventListener("keydown", (event) => {
  if (event.target.closest?.("button, a") && event.key === " ") return;
  if ([forward(), "PageDown", " ", "ArrowDown"].includes(event.key)) go(now + 1);
  else if (["ArrowLeft", "ArrowRight", "PageUp", "ArrowUp"].includes(event.key)) go(now - 1);
  else if (event.key === "Home") go(0);
  else if (event.key === "End") go(SLIDES.length - 1);
  else if (event.key === "n") $("say").click();
});
let from = 0;
addEventListener("touchstart", (event) => (from = event.touches[0].clientX), { passive: true });
addEventListener("touchend", (event) => {
  const way = event.changedTouches[0].clientX - from;
  if (Math.abs(way) > 50) go(now + (way < 0 === (language === "en") ? 1 : -1));
});
$("back").addEventListener("click", () => go(now - 1));
$("next").addEventListener("click", () => go(now + 1));
$("say").addEventListener("click", () => ($("notes").hidden = !$("notes").hidden));
$("tongue").addEventListener("click", () => show(language === "ar" ? "en" : "ar"));
show(language);
