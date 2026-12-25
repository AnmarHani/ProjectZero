// SPDX-License-Identifier: AGPL-3.0-only

import { plain } from "./plain";

/**
 * Three words of Plane are not ours: "Workspace" is the organization, "Pages" are "Docs" and a "State" is a status. Its
 * messages also cheer, beg and shout, where ours say what happened, and its labels Capitalize Every Word. Plane's catalogues are rewritten when they are loaded, so that Plane's own
 * files stay as they are.
 */

/** Texts where "page" is a page of the app or of a list, and "workspace" or "page" is not ours to change. */
const KEEP = [
  /^literal:Page not found\.?$/,
  /^common:cloud_maintenance_message\./,
  /^common:you_do_not_have_the_permission_to_access_this_page$/,
  /^accessibility:aria_labels\.pagination\./,
  /^integration:integrations\.unauthorized$/,
  /^tour:product_tour\.(cycle|module)\.step_two\.description$/,
  /^project-settings:project_settings\.general\.archive_project\.description$/,
  /^workspace-settings:workspace_settings\.settings\.general\.delete_modal\.success_message$/,
  /^workspace:workspace_dashboard\.empty_state\.general\.description$/,
];

/** English texts that are better without the word, and one that names its page as the sidebar does. */
const ENGLISH: Record<string, string> = {
  "power-k:power_k.navigation_actions.open_workspace_setting": "Open a setting",
  "power-k:power_k.page_placeholders.open_workspace_setting": "Open a setting",
  "power-k:power_k.navigation_actions.nav_workspace_settings": "Go to settings",
  "power-k:power_k.navigation_actions.nav_workspace_analytics": "Go to analytics",
  "power-k:power_k.navigation_actions.nav_workspace_drafts": "Go to drafts",
  "power-k:power_k.navigation_actions.nav_workspace_archives": "Go to archives",
  "power-k:power_k.navigation_actions.nav_projects_list": "Go to all projects",
  "workspace-settings:workspace_settings.label": "Settings",
  "auth:auth.common.new_to_plane": "New here?",
  "common:common.workspace_level": "Whole organization",
  "common:common.no_of": "Number of {entity}",
  "common:congrats": "Done",
  "common:deactivate_your_account_description":
    "A deactivated account cannot be given work items. To use it again, you need an invitation to this email address.",
  "common:pi_chat": "Assistant",
  "home:home.empty.create_project.description": "Most things start with a project.",
  "home:home.empty.personalize_account.title": "Make it yours.",
  "home:home.new_at_plane.title": "What is new",
  "navigation:sidebar.pi_chat": "Assistant",
  "power-k:power_k.footer.workspace_level": "Whole organization",
  "project-settings:project_settings.automations.auto-archive.description":
    "Work items that are completed or cancelled are archived after some time.",
  "project-settings:project_settings.automations.auto-close.description":
    "Work items that are neither completed nor cancelled are closed after some time.",
  "project-settings:project_settings.estimates.validation.unsaved_changes": "Save your changes before you choose Done.",
  "settings:profile.empty_state.activity.description": "What you do in work items appears here.",
  "workspace:workspace_creation.subheading": "Create an organization or join one to start.",
  "workspace-settings:workspace_settings.settings.api_tokens.delete.description":
    "Apps that use this token lose their access. This cannot be undone.",
  "workspace-settings:workspace_settings.settings.exports.modal.toasts.error.message":
    "The export was not made. Try again.",
  "workspace-settings:workspace_settings.settings.exports.modal.toasts.success.title": "Export ready",
  "workspace-settings:workspace_settings.settings.general.delete_modal.error_message": "Try again.",
};

/** Arabic texts where a singular "doc" is masculine and needs a word that agrees with it. */
const ARABIC: Record<string, string> = {
  "power-k:power_k.navigation_actions.open_workspace_setting": "فتح إعداد",
  "power-k:power_k.page_placeholders.open_workspace_setting": "فتح إعداد",
  "power-k:power_k.navigation_actions.nav_workspace_settings": "الانتقال إلى الإعدادات",
  "power-k:power_k.navigation_actions.nav_workspace_analytics": "الانتقال إلى التحليلات",
  "power-k:power_k.navigation_actions.nav_workspace_drafts": "الانتقال إلى المسودات",
  "power-k:power_k.navigation_actions.nav_workspace_archives": "الانتقال إلى الأرشيف",
  "power-k:power_k.navigation_actions.nav_projects_list": "الانتقال إلى جميع المشاريع",
  "workspace-settings:workspace_settings.label": "الإعدادات",
  "auth:auth.common.new_to_plane": "الاستخدام لأول مرة؟",
  "common:common.workspace_level": "المؤسسة كلها",
  "common:congrats": "تم",
  "common:deactivate_your_account_description":
    "لا يمكن إسناد عناصر عمل إلى حساب معطّل. وتتطلب إعادة تفعيله دعوة إلى عنوان البريد الإلكتروني هذا.",
  "common:pi_chat": "المساعد",
  "home:home.empty.create_project.description": "تبدأ معظم الأعمال بمشروع.",
  "home:home.empty.personalize_account.title": "التخصيص حسب الرغبة.",
  "home:home.new_at_plane.title": "الجديد",
  "navigation:sidebar.pi_chat": "المساعد",
  "power-k:power_k.footer.workspace_level": "المؤسسة كلها",
  "project-settings:project_settings.automations.auto-archive.description":
    "أرشفة عناصر العمل المكتملة أو الملغاة بعد مدة محددة.",
  "project-settings:project_settings.automations.auto-close.description":
    "إغلاق عناصر العمل التي لم تكتمل ولم تُلغَ بعد مدة محددة.",
  "settings:profile.empty_state.activity.description": "يظهر هنا ما يُنجز في عناصر العمل.",
  "workspace:workspace_creation.subheading": "البدء بإنشاء مؤسسة أو بالانضمام إلى مؤسسة.",
  "workspace-settings:workspace_settings.settings.api_tokens.delete.description":
    "تفقد التطبيقات التي تستخدم هذا الرمز إمكانية الوصول. ولا يمكن التراجع عن ذلك.",
  "empty-state:project_empty_state.pages.cta_primary": "إنشاء أول مستند",
  "empty-state:workspace_empty_state.wiki.cta_primary": "إنشاء مستندك",
  "page:page_content_limit_banner.message":
    "تم بلوغ حد المحتوى وتوقفت المزامنة المباشرة. يمكنك إنشاء مستند جديد أو استخدام المستندات المتداخلة لمواصلة المزامنة.",
  "power-k:power_k.contextual_actions.page.make_private": "جعل المستند خاصًا",
  "power-k:power_k.contextual_actions.page.make_public": "جعل المستند عامًا",
  "power-k:power_k.creation_actions.create_page": "مستند جديد",
  "power-k:power_k.miscellaneous_actions.copy_current_page_url": "نسخ رابط المستند الحالي",
  "power-k:power_k.miscellaneous_actions.copy_current_page_url_toast_success":
    "تم نسخ رابط المستند الحالي إلى الحافظة.",
  "power-k:power_k.miscellaneous_actions.copy_current_page_url_toast_error":
    "حدث خطأ أثناء نسخ رابط المستند الحالي إلى الحافظة.",
  "project:project_views.empty_state.public.primary_button.text": "إنشاء أول مستند",
  "project:project_page.empty_state.general.primary_button.text": "إنشاء أول مستند",
  "project:project_page.empty_state.private.primary_button.text": "إنشاء أول مستند",
  "project:project_page.empty_state.public.primary_button.text": "إنشاء أول مستند",
  "template:templates.settings.form.page.name.placeholder": "مستند بلا عنوان",
  "tour:product_tour.page.step_one.title": "جعل المستند عامًا أو خاصًا",
  "tour:product_tour.page.step_one.description":
    "يمكن جعل المستند عامًا فيراه كل من في المؤسسة، أو خاصًا فلا يصل إليه غيرك.",
  "tour:product_tour.page.step_four.description":
    "يمكن الاطلاع على نظرة شاملة للمستند بالنقر على أيقونة اللوحة لعرض جميع العناوين.",
  "work-item:issue.pages.no_description": "هذا مستند فارغ. يمكنك كتابة شيء فيه ليظهر هنا مكان هذا النص التوضيحي",
  "workspace:workspace_pages.empty_state.general.primary_button.text": "إنشاء مستندك الأول",
  "workspace:workspace_pages.empty_state.private.primary_button.text": "إنشاء مستندك الأول",
  "workspace:workspace_pages.empty_state.public.primary_button.text": "إنشاء مستندك الأول",
  "workspace:workspace_analytics.created_vs_resolved": "المُنشأة مقابل المُنجزة",
  "workspace:workspace_analytics.empty_state.created_vs_resolved.description":
    "تظهر هنا عناصر العمل المُنشأة والمُنجزة عبر الزمن.",
  "workspace:workspace_analytics.workitem_resolved_vs_pending": "عناصر العمل المُنجزة مقابل المعلّقة",
  "page:page_actions.move_page.toasts.collection_error.message":
    "تم نقل المستند إلى الويكي، لكن تعذّرت إضافته إلى المجموعة المحددة. وهو باقٍ في «عامة».",
  "wiki:wiki_collections.menu.create_new_page": "إنشاء مستند جديد",
  "wiki:wiki_collections.menu.add_existing_page": "إضافة مستند موجود",
  "wiki:wiki_collections.toasts.create_page_in_collection_error":
    "تعذّر إنشاء المستند أو إضافته إلى المجموعة. يمكنك المحاولة مرة أخرى.",
  "wiki:wiki_collections.add_existing_page_modal.success_message":
    "{count, plural, zero {لم تتم إضافة أي مستند} one {تمت إضافة مستند واحد} two {تمت إضافة مستندين} few {تمت إضافة {count} مستندات} many {تمت إضافة {count} مستندًا} other {تمت إضافة {count} مستند}} إلى المجموعة.",
  "wiki:wiki_collections.delete_modal.page_count":
    "تحتوي هذه المجموعة على {pageCount, plural, zero {لا مستندات} one {مستند واحد} two {مستندين} few {{pageCount} مستندات} many {{pageCount} مستندًا} other {{pageCount} مستند}}. يمكن تحديد ما سيحدث لها.",
};

// A placeholder such as {page}, but not the branch of a plural such as "one {page}".
const PLACEHOLDER = /(?<!\b(?:zero|one|two|few|many|other|=\d+)\s)\{\w+\}/g;
const MARK = /\uE000(\d+)\uE001/g;

const caps = (word: string, to: string) => (word[0] === word[0].toUpperCase() ? to[0].toUpperCase() + to.slice(1) : to);
const sentenceStart = (text: string, at: number) => at === 0 || /[.!?]\s$/.test(text.slice(0, at));

/** A message without cheering, begging and shouting. */
function calm(text: string): string {
  return text
    .replace(/^Success!?$/, "Done")
    .replace(/^[Ee]rror!$/, "That did not work")
    .replace(/\bSome error occurred\b/g, "Something went wrong")
    .replace(/ successfully\b/g, "")
    .replace(/[,.]? please try again\b/g, ". Try again")
    .replace(/(^|[.!?,] )Please ([a-z])/g, (_, before: string, letter: string) => before + letter.toUpperCase())
    .replace(/\bplease /g, "")
    .replace(/([Tt])imezone/g, "$1ime zone")
    .replace(/(?<=\S )Time zone\b/g, "time zone");
}

/** One short line needs no end, and a sentence ends with a full stop. */
const quiet = (text: string) => (/^[^.!?؟]*!$/.test(text) ? text.slice(0, -1) : text.replace(/!(?=\s|$)/g, "."));

/** What keeps its capital inside a text: names, and what follows a full stop. */
const NAMES = new Set(
  (
    "Plane GitHub Git GitLab Slack Google Docs Drive YouTube Figma Excel Docker Sentry Bitbucket Okta Galileo Javascript " +
    "Forum Marketplace Microsoft Calendly Zoom Teams Webhook Webhooks Markdown " +
    "January February March April May June July August September October November December"
  ).split(" ")
);
/** Things of the app, which are written small also inside a sentence. */
const THINGS =
  /(?<=[a-z0-9"“] )(?<!Google )(Admins?|Completed|Users?|Types?|Alphanumeric|Cycles?|Modules?|Views?|Projects?|Work items?|Labels?|Epics?|Intake|Guests?|Members?|Docs?|Pages?|States?|Access|Personal|Webhooks?|Workspaces?|Layout)\b/g;

/** "Total Work Items" is "Total work items". A sentence keeps its capitals, except for things of the app. */
function small(text: string): string {
  const isLabel = !/[.!?:;{\n]/.test(text) && text.split(" ").length <= 6;
  if (!isLabel) return text.replace(THINGS, (word) => word.toLowerCase());
  return text.replace(/(?<=[\w&,')] )[A-Z][a-z]+(?![a-zA-Z])/g, (word) =>
    NAMES.has(word) ? word : word.toLowerCase()
  );
}

function english(text: string): string {
  return small(quiet(calm(text)))
    .replace(/\b([Cc])anceled\b/g, "$1ancelled")
    .replace(
      /\b(State|state)(s?)\b(?! of)/g,
      (_, word: string, plural: string) => caps(word, "status") + (plural ? "es" : "")
    )
    .replace(/\b([Ww]orkspace) [Aa]dmins?\b/g, (all, word: string, at: number) =>
      sentenceStart(text, at)
        ? "Org admin" + (all.endsWith("s") ? "s" : "")
        : "org admin" + (all.endsWith("s") ? "s" : "")
    )
    .replace(
      /(?<![-/\w])(Workspace|workspace)(s?)(?![-\w])/g,
      (all, word: string, plural: string, at: number, whole: string) =>
        /(Slack|Sentry)\s$/.test(whole.slice(0, at)) ? all : caps(word, "organization") + plural
    )
    .replace(/\b([Aa]) (?=[Oo]rganization)/g, "$1n ")
    .replace(/(?<![-/\w])(Pages?|pages?)(?![-\w])/g, (_, word: string) =>
      caps(word, word.toLowerCase().endsWith("s") ? "docs" : "doc")
    );
}

function arabic(text: string): string {
  return quiet(text)
    .replace(/([وفبكل]?)مساحات العمل/g, (_, p: string) => (p === "ل" ? "لل" : p + "ال") + "مؤسسات")
    .replace(/([وفبكل]?)مساحة العمل/g, (_, p: string) => (p === "ل" ? "لل" : p + "ال") + "مؤسسة")
    .replace(/مساحة عملك/g, "مؤسستك")
    .replace(/مساحات عملك/g, "مؤسساتك")
    .replace(/مساحة عمل(?! (?:Slack|Sentry))/g, "مؤسسة")
    .replace(/مساحات عمل(?! (?:Slack|Sentry))/g, "مؤسسات")
    .replace(/صفحات/g, "مستندات")
    .replace(/صفحتين/g, "مستندين")
    .replace(/صفحة/g, "مستند")
    .replace(/صفحت(?=[كيه])/g, "مستند")
    .replace(/هذه المستند/g, "هذا المستند");
}

/** The text of one key, in the words of this product. `id` is `namespace:key` and tells which texts stay as they are. */
export function reword(language: string, text: string, id = ""): string {
  if (KEEP.some((rule) => rule.test(id))) return text;
  const sentence = plain(language, id);
  if (sentence) return sentence;
  if (language === "ar" && ARABIC[id]) return ARABIC[id];
  if (language === "en" && ENGLISH[id]) return ENGLISH[id];
  const held: string[] = [];
  const hide = text.replace(PLACEHOLDER, (placeholder) => `\uE000${held.push(placeholder) - 1}\uE001`);
  const changed = language === "ar" ? arabic(hide) : language === "en" ? english(hide) : hide;
  return changed.replace(MARK, (_, index: string) => held[Number(index)]);
}

type TTexts = { [key: string]: string | TTexts };

/** A whole catalogue file of Plane's, `namespace` being the file name without `.json`. */
export function rewordCatalogue(language: string, namespace: string, texts: TTexts, path = ""): TTexts {
  const result: TTexts = {};
  for (const [key, value] of Object.entries(texts)) {
    result[key] =
      typeof value === "string"
        ? reword(language, value, `${namespace}:${path}${key}`)
        : rewordCatalogue(language, namespace, value, `${path}${key}.`);
  }
  return result;
}
