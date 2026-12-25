// SPDX-License-Identifier: AGPL-3.0-only

// One thing after the other, as a person would do it.
// oxlint-disable no-await-in-loop

import { readFileSync } from "node:fs";
import type { Locator, Page } from "playwright-core";
import { addresses } from "./shots.ts";
import type { Shot } from "./shots.ts";
import { settle, SPACE } from "./studio.ts";
import type { Studio } from "./studio.ts";
import type { Say } from "./words.ts";
import { words } from "./words.ts";

/** A still of the screen that an article of Help explains, for each article that has no clip. */
export type HelpShot = Omit<Shot, "path" | "isDark" | "isPhone"> & { path: (at: HelpAddresses) => string };
export type HelpAddresses = Awaited<ReturnType<typeof helpAddresses>>;

type Row = { pz: { number: string; status: { standard: string } } };

/** Where the things of the company are, and one request of each kind that an article speaks of. */
export async function helpAddresses(studio: Studio) {
  const at = await addresses(studio);
  const me = { ...at.me };
  for (const who of ["dina", "hana", "salma"]) me[who] = `/profile/${(await studio.ask(who, "/api/users/me/")).id}`;
  const sent = async (who: string, standard: string) => {
    const rows = (await studio.ask(who, "/api/pz/me/requests/?limit=100")).results as Row[];
    const found = rows.find((row) => row.pz.status.standard === standard);
    if (!found) throw new Error(`${who} has sent no request that is ${standard}`);
    return `/browse/${found.pz.number}/`;
  };
  const toResolve = async (who: string, standard: string) => {
    const rows = (await studio.ask(who, "/api/pz/me/to-resolve/?limit=100")).results as Row[];
    const found = rows.find((row) => row.pz.status.standard === standard) ?? rows[0];
    return `/browse/${found.pz.number}/`;
  };
  const teams = (await studio.ask("nour", "/api/pz/teams/")).results as { id: string }[];
  const theirs = (await studio.ask("dina", "/api/pz/teams/")).results as { id: string; name: { en: string } }[];
  const desk = theirs.find((each) => each.name.en === "Support desk")!.id;
  await prepare(studio, at.project.CAFE.split("/").pop()!, teams[0].id, desk);
  const departments = (await studio.ask("omar", "/api/pz/tree/")).departments as { id: string; code: string }[];
  return {
    ...at,
    me,
    settings: (project: string) => `/settings${at.project[project]}`,
    request: {
      returned: await sent("nour", "changes_requested"),
      working: await sent("nour", "in_progress"),
      open: await sent("nour", "open"),
      approving: await sent("nour", "waiting_for_approval"),
      resolved: await sent("hana", "resolved"),
      takenByDina: await toResolve("dina", "in_progress"),
      openForDina: await toResolve("dina", "open"),
    },
    team: `/teams/${teams[0].id}`,
    desk: `/teams/${desk}`,
    department: (code: string) => `/settings/departments/${departments.find((each) => each.code === code)!.id}`,
  };
}

type Item = { id: string; name: string; state__group: string };
let prepared: Promise<unknown> | undefined;

/** What the made-up company lacks for some pictures: an address for questions, drafts, work that repeats and work of a
 * team. Made once, and looked for first, so that a second run finds it there. */
function prepare(studio: Studio, cafe: string, baristas: string, desk: string) {
  prepared ??= (async () => {
    const brand = await studio.ask("layla", "/api/pz/settings/branding/");
    if (!brand.support_target)
      await studio.send("layla", "PUT", "/api/pz/settings/branding/", {
        ...brand,
        support_label: say(["Office help desk", "مكتب المساعدة"]),
        support_target: "help@marsa.example",
      });
    const listed = await studio.ask("nour", `/api/workspaces${SPACE}/projects/${cafe}/issues/?per_page=100`);
    const items = listed.results as Item[];
    // Work of the team: the team edits in the project, and two open tasks are given to it.
    const options = (await studio.ask("nour", `/api/pz/items/team-options/?project=${cafe}`)) as { id: string }[];
    if (!options.some((each) => each.id === baristas)) {
      const place = JSON.stringify({ project: cafe });
      const { roles } = await studio.ask("layla", `/api/pz/grants/?place=${encodeURIComponent(place)}`);
      const editor = (roles as { id: string; key: string }[]).find((each) => each.key === "editor")!;
      await studio.send("layla", "POST", "/api/pz/grants/", {
        role: editor.id,
        place: { project: cafe },
        audience: [{ kind: "team", id: baristas }],
      });
    }
    const open = items.filter((each) => ["backlog", "unstarted", "started"].includes(each.state__group)).slice(0, 2);
    for (const each of open) await studio.send("nour", "PUT", `/api/pz/items/${each.id}/team/`, { team: baristas });
    const schedules = (await studio.ask("nour", "/api/pz/template-schedules/")).results as unknown[];
    if (schedules.length === 0)
      await studio.send("nour", "POST", "/api/pz/template-schedules/", {
        work_item: items[0].id,
        project: cafe,
        repeat: { unit: "week" },
      });
    const drafts = await studio.ask("nour", `/api/workspaces${SPACE}/draft-issues/`);
    if ((drafts.results ?? drafts).length === 0)
      await studio.send("nour", "POST", `/api/workspaces${SPACE}/draft-issues/`, {
        name: say(["Order the opening flowers", "طلب ورود الافتتاح"]),
        project_id: cafe,
      });
    const asked = (await studio.ask("hana", "/api/pz/me/join-requests/")).results as unknown[];
    if (asked.length === 0) await studio.send("hana", "POST", `/api/pz/teams/${desk}/join-requests/`, {});
    const mine = (await studio.ask("nour", "/api/pz/me/requests/?limit=100")).results as Row[];
    if (!mine.some((row) => row.pz.status.standard === "draft")) {
      const { results } = await studio.ask("nour", "/api/pz/portal/types/");
      const type = results.flatMap((each: { types: { id: string }[] }) => each.types)[0];
      await studio.send("nour", "POST", "/api/pz/requests/", {
        type: type.id,
        title: say(["Taxi to the supplier", "سيارة أجرة إلى المورّد"]),
      });
    }
  })();
  return prepared;
}

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true }).first();

/** Scrolls until a text is in view, as a person who looks for it. */
async function show(page: Page, text: string) {
  await page.getByText(text, { exact: true }).first().scrollIntoViewIfNeeded();
  await settle(page);
}

async function openAssistant(page: Page) {
  await page.locator("[data-assistant-button] button").click();
  await settle(page);
}

async function chooseType(page: Page, say: Say) {
  await page.getByPlaceholder(say("pz-new-request:search_types")).fill(say(["New equipment", "معدات جديدة"]));
  await page
    .getByRole("option")
    .filter({ hasText: say(["New equipment", "معدات جديدة"]) })
    .click();
}

const ITEM = "/browse/CAFE-7/";
const say = words(process.argv[2] === "ar" ? "ar" : "en");

/** A text of the server, as `server("flows", "field.shown_as")`. */
function server(file: string, key: string): string {
  const all = JSON.parse(
    readFileSync(new URL(`../../../apps/api/projectzero/locale/${language}/${file}.json`, import.meta.url), "utf8")
  );
  return all[key];
}

/** Opens one of the fields at the top of a work item. */
const field = (testid: string) => async (page: Page) => {
  await page.getByTestId(testid).first().click();
  await settle(page);
};

/** Opens the menu of the first row whose text holds this, with the button of three dots at its end. */
async function rowMenu(page: Page, text: string) {
  const row = page.locator("main tr, main [role=row]").filter({ hasText: text }).first();
  await row.hover();
  await row.locator("button").last().click();
  await settle(page);
}

/** Scrolls the page under the middle of the screen, where its content is. */
async function scroll(page: Page, by: number) {
  await page.mouse.move(760, 420);
  await page.mouse.wheel(0, by);
  await settle(page);
}

/** Clicks the value beside a label in the properties of a work item. */
async function beside(page: Page, label: string) {
  const box = (await page.getByText(label, { exact: true }).first().boundingBox())!;
  await page.mouse.click(box.x + (language === "ar" ? -150 : box.width + 150), box.y + box.height / 2);
  await settle(page);
}

/** Opens the menu at the end of the row of this text: the last button on its line, on the left in Arabic. */
async function menuAtEnd(page: Page, text: string) {
  const name = page.getByText(text, { exact: true }).first();
  await name.hover();
  const line = (await name.boundingBox())!;
  const middle = line.y + line.height / 2;
  let end: { button: Locator; x: number } | undefined;
  for (const each of await page.locator("button:visible").all()) {
    const box = await each.boundingBox();
    if (!box || Math.abs(box.y + box.height / 2 - middle) > 12) continue;
    const x = box.x + box.width / 2;
    if (!end || (language === "ar" ? x < end.x : x > end.x)) end = { button: each, x };
  }
  await end!.button.click();
  await settle(page);
}

async function openPersonalTask(page: Page) {
  await page
    .getByText(say(["Call the health office", "الاتصال بإدارة الصحة"]), { exact: true })
    .first()
    .click();
  await settle(page);
}

async function openStep(page: Page) {
  // The second card on the canvas: a step, not what starts the automation.
  await page
    .locator(".react-flow__node")
    .filter({ hasText: say(["Comment", "تعليق"]) })
    .first()
    .click();
  await settle(page);
  await page.getByText(server("flows", "field.shown_as")).first().hover();
}

const language = process.argv[2] === "ar" ? "ar" : "en";
// A click on these would keep, send or end something, which a picture never does.
const LASTING =
  language === "ar"
    ? /حفظ|إرسال|أرسل|حذف|احذف|إزالة|تعطيل|نشر|تأكيد|موافقة|رفض|إلغاء|إغلاق|خروج|مغادرة|إعادة فتح|أعد فتح|تولّ|انضم|أرشفة|استعادة|تقييم|تراجع|بدء|إيقاف|مساعدة|تثبيت|ثبّت/
    : /save|send|delete|remove|deactivate|publish|confirm|submit|approve|reject|cancel|close|sign out|leave|resolve|reopen|take|join|agree|mark|archive|restore|rate|undo|turn|start|stop|pause|switch|help|pin/i;

/** The names that an article sets in bold: the buttons, tabs and headings that a person looks for, in their order. */
function namesIn(key: string): string[] {
  const text = readFileSync(
    new URL(`../../../apps/api/projectzero/ai/assistant/help/${language}/${key}.md`, import.meta.url),
    "utf8"
  );
  const body = text.slice(text.indexOf("\n---\n") + 5);
  return [...new Set([...body.matchAll(/\*\*(.+?)\*\*/g)].map((each) => each[1].trim()))];
}

async function firstSeen(...found: Locator[]) {
  for (const each of found) {
    const one = each.first();
    if (await one.isVisible().catch(() => false)) return one;
  }
  return undefined;
}

/** Does what the article says, as far as a picture may: opens a tab, a dialog or a menu that the article names, and
 * shows the last name that the page holds. Never a link, which leads away, and never a click that keeps something. */
export async function follow(page: Page, key: string) {
  let shown: Locator | undefined;
  let clicks = 0;
  for (const name of namesIn(key)) {
    if (
      await page
        .getByRole("dialog")
        .first()
        .isVisible()
        .catch(() => false)
    )
      break;
    const tab = await firstSeen(page.getByRole("tab", { name, exact: true }), page.getByRole("tab", { name }));
    const pressable = await firstSeen(page.getByRole("button", { name, exact: true }));
    const text = await firstSeen(page.getByText(name, { exact: true }));
    const clickable = tab ?? (pressable && !LASTING.test(name) ? pressable : undefined);
    if (clickable && clicks < 2) {
      await clickable.click().catch(() => undefined);
      clicks += 1;
      await settle(page);
      shown = undefined;
      continue;
    }
    shown = tab ?? pressable ?? text ?? shown;
  }
  if (shown) {
    await shown.scrollIntoViewIfNeeded().catch(() => undefined);
    await shown.hover().catch(() => undefined);
    await settle(page);
  }
}

export const helpShots: HelpShot[] = [
  // Getting started
  { name: "take-the-tour", who: "nour", path: () => "/welcome/" },
  { name: "your-work", who: "nour", path: (at) => `${at.me.nour}/assigned/`, act: settle },
  { name: "inbox", who: "nour", path: () => "/notifications/" },
  {
    name: "contact-support",
    who: "nour",
    path: () => "/help/",
    act: (page) => button(page, say("pz-help:contact")).click(),
  },
  // Work
  { name: "assign-someone", who: "nour", path: () => ITEM, act: field("work-item-assignee-select") },
  { name: "set-dates", who: "nour", path: () => ITEM, act: field("work-item-due-date-select") },
  { name: "change-status", who: "nour", path: () => ITEM, act: field("work-item-state-select") },
  { name: "blocked-status", who: "nour", path: (at) => `${at.project.CAFE}/issues/`, layout: "kanban" },
  {
    name: "comments-and-mentions",
    who: "nour",
    path: () => ITEM,
    act: async (page) => {
      await page
        .getByRole("tab", { name: say("common:comments"), exact: true })
        .first()
        .click();
      await scroll(page, 2000);
    },
  },
  {
    name: "sub-work-items",
    who: "nour",
    path: () => ITEM,
    act: async (page) => {
      await page.getByText(say("work-item:issue.add.sub_issue"), { exact: true }).first().click();
      await page.getByRole("menuitem").first().waitFor();
      await page.waitForTimeout(300);
    },
  },
  { name: "labels", who: "omar", path: () => "/browse/SHOP-1/" },
  { name: "views-and-filters", who: "nour", path: () => "/workspace-views/all-issues/" },
  { name: "cycles", who: "salma", path: (at) => `${at.project.MENU}/cycles/` },
  { name: "modules", who: "nour", path: (at) => `${at.project.CAFE}/modules/` },
  { name: "create-a-place", who: "layla", path: () => "/projects/" },
  { name: "clients", who: "layla", path: () => "/clients/" },
  { name: "pdf-reports", who: "nour", path: (at) => `${at.project.CAFE}/reports/` },
  { name: "projects-overview", who: "layla", path: () => "/projects/overview/" },
  { name: "give-a-role", who: "layla", path: (at) => `${at.settings("CAFE")}/members/` },
  { name: "templates", who: "nour", path: () => "/templates/" },
  { name: "custom-fields", who: "layla", path: (at) => `${at.settings("CAFE")}/custom-fields/` },
  { name: "work-item-types", who: "layla", path: (at) => `${at.settings("CAFE")}/work-item-types/` },
  { name: "manage-status-sets", who: "layla", path: () => "/settings/statuses/" },
  { name: "budgets", who: "layla", path: (at) => `${at.settings("CAFE")}/` },
  {
    name: "time-estimates",
    who: "nour",
    path: () => ITEM,
    act: async (page) => {
      await beside(page, say("pz-effort:estimate"));
      await page.locator("input:focus").fill("1d 2h", { timeout: 3000 });
    },
  },
  { name: "workload", who: "nour", path: (at) => `${at.project.CAFE}/issues/?show=workload`, act: settle },
  { name: "take-team-work", who: "hana", path: (at) => `${at.me.hana}/my-teams/` },
  {
    name: "drafts",
    who: "nour",
    path: (at) => `${at.me.nour}/drafts/`,
    act: async (page) => {
      await menuAtEnd(page, say(["Order the opening flowers", "طلب ورود الافتتاح"]));
      await page
        .getByRole("menuitem", { name: say("common:edit") })
        .first()
        .click();
      await page.getByRole("dialog").first().waitFor();
      await settle(page);
    },
  },
  { name: "personal-tasks", who: "nour", path: (at) => `${at.me.nour}/personal-tasks/` },
  {
    name: "reminders-and-repeating-tasks",
    who: "nour",
    path: (at) => `${at.me.nour}/personal-tasks/`,
    act: async (page) => {
      await openPersonalTask(page);
      await show(page, say("pz-personal:reminder.title"));
    },
  },
  {
    name: "move-a-personal-task-into-a-project",
    who: "nour",
    path: (at) => `${at.me.nour}/personal-tasks/`,
    act: async (page) => {
      await openPersonalTask(page);
      await page.getByRole("button", { name: say("pz-personal:move.title") }).click();
      await settle(page);
    },
  },
  {
    name: "why-an-item-cannot-change-project",
    who: "nour",
    path: () => ITEM,
    act: async (page) => {
      const link = page.getByRole("button", { name: say("common:common.actions.copy_link") }).first();
      await link.locator("xpath=following::button[1]").click();
      await settle(page);
    },
  },
  {
    name: "import-work-items",
    who: "nour",
    path: (at) => `${at.project.CAFE}/issues/`,
    act: async (page) => {
      await button(page, say("pz-imports:import")).click();
      await page.getByRole("dialog").waitFor();
    },
  },
  { name: "export-work-items", who: "layla", path: () => "/settings/exports/" },
  // Requests
  {
    name: "send-for-somebody-else",
    who: "nour",
    path: () => "/",
    act: (page) => chooseType(page, say),
  },
  { name: "where-is-my-request", who: "nour", path: (at) => at.request.working },
  { name: "changes-were-asked-for", who: "nour", path: (at) => at.request.returned },
  {
    name: "request-drafts",
    who: "nour",
    path: (at) => `${at.me.nour}/drafts/`,
    act: async (page) => {
      await page
        .getByText(say(["Taxi to the supplier", "سيارة أجرة إلى المورّد"]))
        .first()
        .click();
      await settle(page);
    },
  },
  { name: "add-a-file-to-a-request", who: "nour", path: (at) => at.request.open },
  { name: "cancel-a-request", who: "nour", path: (at) => at.request.approving },
  { name: "confirm-or-reopen", who: "hana", path: (at) => at.request.resolved },
  {
    name: "who-can-read-a-request",
    who: "nour",
    path: (at) => at.request.working,
    act: (page) => page.getByText(say("pz-request-readers:why"), { exact: true }).first().click(),
  },
  { name: "leave-and-stand-in", who: "nour", path: () => "/settings/profile/preferences/" },
  { name: "resolve-a-request", who: "dina", path: (at) => `${at.me.dina}/to-resolve/` },
  { name: "link-tasks-to-a-request", who: "dina", path: (at) => at.request.takenByDina },
  { name: "see-how-long-requests-wait", who: "layla", path: () => "/analytics/overview/" },
  { name: "private-notes", who: "dina", path: (at) => at.request.openForDina },
  // Forms
  { name: "make-a-form", who: "salma", path: () => "/forms/" },
  {
    name: "import-a-form",
    who: "salma",
    path: () => "/forms/",
    act: async (page) => {
      await button(page, say("pz-questionnaires:new")).click();
      await page
        .getByRole("button", { name: say("pz-questionnaires:import.title") })
        .first()
        .click();
      await settle(page);
    },
  },
  { name: "share-a-form", who: "salma", path: (at) => `${at.form}/` },
  { name: "read-form-answers", who: "salma", path: (at) => `${at.form}/?tab=answers` },
  { name: "anonymous-forms", who: "salma", path: (at) => `${at.form}/` },
  // Docs
  { name: "pages", who: "nour", path: () => "/docs/" },
  {
    name: "pin-a-sticky",
    who: "nour",
    path: () => "/stickies/",
    // Pointed at, not pressed: a pinned note would stay on the screen in every later picture.
    act: async (page) => {
      await page
        .getByRole("button", { name: say("pz-stickies:pin") })
        .first()
        .hover();
      await page.waitForTimeout(600);
    },
  },
  { name: "quick-links", who: "nour", path: () => "/" },
  // Dashboards
  { name: "read-a-dashboard", who: "layla", path: (at) => at.dashboard["leadership"] },
  // Automations
  { name: "who-an-automation-writes-as", who: "omar", path: (at) => `${at.automation}/`, act: openStep },
  { name: "see-what-an-automation-did", who: "omar", path: () => "/automations/" },
  {
    name: "connect-another-service",
    who: "omar",
    path: () => "/automations/connections/",
    act: (page) => button(page, say("pz-automation:connections.add")).click(),
  },
  { name: "repeating-work", who: "nour", path: () => "/automations/repeating/", act: settle },
  // Time
  { name: "meetings", who: "nour", path: () => "/meetings/" },
  { name: "time-tracking", who: "nour", path: (at) => `${at.me.nour}/time/` },
  // The assistant
  { name: "what-the-assistant-does", who: "layla", path: () => "/", act: openAssistant },
  {
    name: "writing-help",
    who: "nour",
    path: () => "/docs/",
    act: async (page) => {
      await page.getByText(say(["Training week, day by day", "أسبوع التدريب يومًا بيوم"])).click();
      await page.getByText(say(["Six new baristas, two trainers.", "ستة من معدّي القهوة الجدد ومدربان."])).hover();
      await page.locator("#ai-handle").click();
      await settle(page);
    },
  },
  {
    name: "speak-instead-of-typing",
    who: "layla",
    path: () => "/",
    act: async (page) => {
      await openAssistant(page);
      await page
        .getByRole("button", { name: say("pz-ai:dictation.open") })
        .last()
        .click();
      await settle(page);
    },
  },
  {
    name: "what-the-assistant-does-not-do",
    who: "layla",
    path: () => "/",
    act: async (page) => {
      await openAssistant(page);
      await page
        .getByRole("textbox")
        .last()
        .fill(say(["Make Hana an admin", "اجعل هناء مسؤولة"]));
    },
  },
  { name: "what-is-sent-to-the-ai-server", who: "layla", path: () => "/settings/ai/" },
  // Your account
  { name: "language", who: "nour", path: () => "/settings/profile/preferences/", act: settle },
  {
    name: "theme",
    who: "nour",
    path: () => "/settings/profile/preferences/",
    act: async (page) => {
      await page
        .locator("button, [role=combobox]")
        .filter({ hasText: new RegExp(`^(${say("common:light")}|${say("common:dark")})$`) })
        .first()
        .click();
      await page.getByRole("option").first().waitFor();
      await page.waitForTimeout(300);
      await settle(page);
    },
  },
  { name: "notices", who: "nour", path: () => "/settings/profile/notifications/" },
  {
    name: "keyboard-shortcuts",
    who: "nour",
    path: () => "/",
    act: async (page) => {
      await button(page, say("power-k:power_k.group_titles.help")).click();
      await page
        .getByRole("button", { name: say("common:keyboard_shortcuts") })
        .first()
        .click();
      await page.getByRole("dialog").first().waitFor();
      await settle(page);
    },
  },
  { name: "ask-to-join-a-team", who: "hana", path: () => "/teams/" },
  {
    name: "review-team-join-requests",
    who: "dina",
    path: (at) => at.desk,
    act: settle,
  },
  { name: "invite-link-for-a-team", who: "nour", path: (at) => `${at.team}/` },
  { name: "connected-apps", who: "nour", path: () => "/settings/profile/connected-apps/" },
  { name: "connect-an-ai-agent", who: "nour", path: () => "/settings/profile/api-tokens/" },
  { name: "write-a-program", who: "omar", path: () => "/settings/api-reference/" },
  // For admins
  { name: "setup-guide", who: "layla", path: () => "/setup/" },
  { name: "name-and-logo", who: "layla", path: () => "/settings/" },
  { name: "invite-people", who: "omar", path: () => "/settings/members/" },
  { name: "change-a-manager", who: "omar", path: () => "/settings/members/" },
  {
    name: "deactivate-a-person",
    who: "omar",
    path: () => "/settings/members/",
    act: (page) => rowMenu(page, "adam@marsa.example"),
  },
  {
    name: "create-a-team",
    who: "omar",
    path: () => "/settings/departments/",
    act: async (page) => {
      await page
        .getByRole("tab", { name: say("pz-units:teams.title") })
        .first()
        .click();
      await settle(page);
      await button(page, say("pz-units:teams.add")).click();
      await settle(page);
    },
  },
  { name: "roles", who: "layla", path: () => "/settings/roles/" },
  { name: "create-a-department", who: "omar", path: () => "/settings/departments/" },
  { name: "departments-and-teams", who: "omar", path: () => "/settings/departments/", act: settle },
  {
    name: "copy-a-request-type",
    who: "omar",
    path: () => "/departments/IT/request-types/",
    act: (page) => rowMenu(page, say(["New equipment", "معدات جديدة"])),
  },
  {
    name: "ask-only-when-it-matters",
    who: "omar",
    path: () => "/departments/IT/request-types/",
    act: async (page) => {
      await page
        .getByText(say(["New equipment", "معدات جديدة"]), { exact: true })
        .last()
        .click();
      await settle(page);
    },
  },
  {
    name: "set-approval-handover",
    who: "omar",
    path: () => "/departments/IT/request-types/",
    act: async (page) => {
      await page
        .getByText(say(["New equipment", "معدات جديدة"]), { exact: true })
        .last()
        .click();
      await settle(page);
      await page
        .getByRole("tab", { name: say("pz-request-types:tab.approval") })
        .first()
        .click();
      await settle(page);
    },
  },
  { name: "name-request-statuses", who: "omar", path: (at) => `${at.department("IT")}/statuses/` },
  {
    name: "delete-closed-requests",
    who: "omar",
    path: (at) => `${at.department("IT")}/general/`,
    act: (page) => show(page, say("pz-requests:purge.title")),
  },
  {
    name: "move-a-place",
    who: "layla",
    path: (at) => `${at.project.CAFE}/issues/`,
    act: async (page) => {
      const name = say(["Open the Corniche café", "افتتاح مقهى الكورنيش"]);
      // The menu button on the line of the project: it is named after its menu, not after the project.
      const place = page.locator("#main-sidebar").getByText(name).first();
      await place.hover();
      const line = (await place.boundingBox())!;
      for (const each of await page.locator('#main-sidebar button[aria-haspopup="menu"]').all()) {
        const box = await each.boundingBox();
        if (box && Math.abs(box.y + box.height / 2 - (line.y + line.height / 2)) <= 12) {
          await each.click();
          break;
        }
      }
      await page.getByRole("menuitem").first().waitFor();
      await settle(page);
    },
  },
  { name: "email-server", who: "omar", path: () => "/settings/email/" },
  { name: "sign-in-with-google", who: "omar", path: () => "/settings/sign-in/" },
  { name: "ai-server", who: "omar", path: () => "/settings/ai/" },
  { name: "what-automations-may-do", who: "omar", path: () => "/settings/automations/" },
  { name: "backups", who: "omar", path: () => "/settings/jobs/" },
  // The article names a button that asks another server, and nobody presses it here.
  { name: "updates", who: "omar", path: () => "/settings/server/", act: async () => {} },
  {
    name: "address-and-https",
    who: "omar",
    path: () => "/settings/server/",
    act: (page) => scroll(page, 330),
  },
  { name: "audit-log", who: "layla", path: () => "/settings/audit-log/" },
  {
    name: "emergency-access",
    who: "layla",
    path: () => "/settings/emergency-access/",
    act: (page) => page.getByPlaceholder("WEB-17").first().fill("SHOP-4"),
  },
  {
    name: "delete-a-request-for-good",
    who: "layla",
    path: () => "/settings/emergency-access/",
    act: async (page) => {
      await page.getByPlaceholder("IT-142").first().fill("IT-13");
      await page
        .locator("textarea")
        .first()
        .fill(say(["Sent by mistake with a salary in it", "أُرسل خطأً وفيه راتب"]));
    },
  },
  {
    name: "way-back-in",
    who: "layla",
    path: () => "/setup/",
    act: async (page) => {
      await page.getByText(say("pz-setup:steps.way_back.short"), { exact: true }).first().click();
      await settle(page);
    },
  },
  { name: "service-accounts", who: "omar", path: () => "/settings/api/" },
  {
    name: "rules-for-tokens",
    who: "omar",
    path: () => "/settings/api/",
    act: async (page) => {
      await page
        .getByRole("tab", { name: say("pz-tokens:settings.tokens") })
        .first()
        .click();
      await settle(page);
    },
  },
];

export { show, SPACE };
