// SPDX-License-Identifier: AGPL-3.0-only

// One thing after the other, as a person would do it.
// oxlint-disable no-await-in-loop

import type { Page } from "playwright-core";
import { drawPdf, SPACE } from "./studio.ts";
import type { Layout, Studio } from "./studio.ts";
import type { Say } from "./words.ts";

export type Shot = {
  /** The name of the file, and of the picture in the README, the guides and on the feature page. */
  name: string;
  /** Who looks: a name in `apps/api/projectzero/sample/people.py`. */
  who: string;
  path: (at: Addresses) => string;
  /** How the work items of a project are laid out. */
  layout?: Layout;
  isPhone?: boolean;
  /** Also in the dark theme. */
  isDark?: boolean;
  act?: (page: Page, say: Say) => Promise<unknown>;
  /** What the company needs before the page has something to show. */
  ready?: (studio: Studio, say: Say) => Promise<unknown>;
};
export type Addresses = Awaited<ReturnType<typeof addresses>>;

/** Where the things of the company are. Their ids differ from one installation to the next. */
export async function addresses(studio: Studio) {
  const project: Record<string, string> = {};
  for (const who of ["layla", "nour", "omar"]) {
    for (const each of (await studio.ask(who, `/api/workspaces${SPACE}/projects/`)) as {
      identifier: string;
      id: string;
    }[])
      project[each.identifier] = `/projects/${each.id}`;
  }
  const me: Record<string, string> = {};
  for (const who of ["layla", "nour", "omar", "dina"]) {
    me[who] = `/profile/${(await studio.ask(who, "/api/users/me/")).id}`;
  }
  const rules = (await studio.ask("omar", "/api/pz/automation/rules/")).results as { id: string; steps: unknown[] }[];
  const longest = rules.toSorted((a, b) => b.steps.length - a.steps.length)[0];
  const dashboards = (await studio.ask("layla", "/api/pz/dashboards/?tab=ready_made")).results as {
    id: string;
    ready_made: string;
  }[];
  const dashboard = Object.fromEntries(dashboards.map((each) => [each.ready_made, `/dashboards/${each.id}`]));
  const forms = (await studio.ask("salma", "/api/pz/forms/")).results as { id: string; who: string }[];
  const guests = forms.find((each) => each.who === "anybody")!;
  const { address } = await studio.ask("salma", `/api/pz/forms/${guests.id}/`);
  const clients = (await studio.ask("layla", "/api/pz/clients/")).results as { id: string }[];
  return {
    project,
    me,
    dashboard,
    form: `/forms/${guests.id}`,
    publicForm: new URL(address).pathname,
    client: `/clients/${clients[0].id}`,
    automation: `/automations/${longest.id}`,
  };
}

/** What somebody has kept in a spreadsheet until now. */
const OPENING_DAY = [
  `Task,Who,Due,Status,Hours
Hang the balloons,hana@marsa.example,2027-02-01,Todo,2
Test the coffee machines,tariq@marsa.example,2027-02-01,In Progress,3
Print the price list,nour@marsa.example,2027-01-30,Todo,1
Welcome the neighbours,hana@marsa.example,2027-02-02,Todo,4`,
  `المهمة,المسؤول,الموعد,الحالة,الساعات
تعليق البالونات,hana@marsa.example,2027-02-01,Todo,2
تجربة آلات القهوة,tariq@marsa.example,2027-02-01,In Progress,3
طباعة قائمة الأسعار,nour@marsa.example,2027-01-30,Todo,1
الترحيب بالجيران,hana@marsa.example,2027-02-02,Todo,4`,
] as const;

export const shots: Shot[] = [
  { name: "home", who: "nour", path: () => "/", isDark: true },
  { name: "dashboard", who: "layla", path: (at) => at.dashboard["leadership"], isDark: true },
  { name: "dashboards", who: "layla", path: () => "/dashboards/" },
  { name: "workload", who: "nour", path: (at) => `${at.project.CAFE}/issues/?show=workload`, isDark: true },
  { name: "timeline", who: "nour", path: (at) => `${at.project.CAFE}/issues/`, layout: "gantt_chart", isDark: true },
  { name: "board", who: "omar", path: (at) => `${at.project.SHOP}/issues/`, layout: "kanban" },
  { name: "list", who: "nour", path: (at) => `${at.project.CAFE}/issues/`, layout: "list" },
  { name: "table", who: "nour", path: (at) => `${at.project.CAFE}/issues/`, layout: "spreadsheet" },
  {
    name: "import",
    who: "nour",
    path: (at) => `${at.project.CAFE}/issues/`,
    act: async (page, say) => {
      await page
        .getByRole("button", { name: say("pz-imports:import"), exact: true })
        .first()
        .click();
      await page.locator('[role="dialog"] input[type="file"]').setInputFiles({
        name: say(["Opening day.csv", "يوم الافتتاح.csv"]),
        mimeType: "text/csv",
        buffer: Buffer.from(say(OPENING_DAY)),
      });
      await page.getByText(say("pz-imports:columns.title")).waitFor();
    },
  },
  { name: "your-work", who: "nour", path: (at) => `${at.me.nour}/assigned/` },
  { name: "requests", who: "dina", path: () => "/departments/IT/requests/", isDark: true },
  { name: "approvals", who: "layla", path: (at) => `${at.me.layla}/approvals/` },
  {
    name: "decision",
    who: "layla",
    path: (at) => `${at.me.layla}/approvals/`,
    isDark: true,
    act: async (page, say) => {
      await page
        .getByText(/^FIN-\d+$/)
        .first()
        .click();
      await page.getByRole("button", { name: say("pz-approvals:decide.approve"), exact: true }).waitFor();
    },
  },
  { name: "my-requests", who: "nour", path: (at) => `${at.me.nour}/requests/` },
  {
    name: "request-form",
    who: "nour",
    path: () => "/",
    act: async (page, say) => {
      await page.getByRole("button", { name: say("pz-your-work:need.all") }).click();
      // The list draws only the rows in view, so the type is looked for by its name.
      const name = say(["New equipment", "معدات جديدة"]);
      await page.getByPlaceholder(say("pz-new-request:search")).fill(name);
      await page.getByRole("dialog").getByText(name, { exact: true }).click();
    },
  },
  { name: "forms", who: "salma", path: () => "/forms/" },
  { name: "form", who: "salma", path: (at) => `${at.form}/?tab=answers`, isDark: true },
  { name: "form-editor", who: "salma", path: (at) => `${at.form}/` },
  { name: "public-form", who: "nour", path: (at) => at.publicForm, isPhone: true },
  { name: "request-types", who: "omar", path: () => "/departments/IT/request-types/" },
  { name: "automations", who: "nour", path: () => "/automations/" },
  { name: "automation", who: "omar", path: (at) => at.automation, isDark: true },
  {
    name: "connections",
    who: "omar",
    path: () => "/automations/connections/",
    act: (page, say) =>
      page
        .getByRole("button", { name: say("pz-automation:connections.add") })
        .first()
        .click(),
  },
  {
    name: "assistant",
    who: "layla",
    path: () => "/",
    act: async (page, say) => {
      await page.locator("[data-assistant-button] button").click();
      await page.getByRole("button", { name: say("pz-assistant:example.approvals") }).click();
      await page.keyboard.press("Enter");
    },
  },
  { name: "meetings", who: "nour", path: () => "/meetings/" },
  { name: "docs", who: "nour", path: () => "/docs/" },
  {
    name: "doc",
    who: "nour",
    path: () => "/docs/",
    act: async (page, say) => {
      await page.getByText(say(["Training week, day by day", "أسبوع التدريب يومًا بيوم"])).click();
      await page.getByText(say(["Six new baristas, two trainers.", "ستة من معدّي القهوة الجدد ومدربان."])).waitFor();
    },
  },
  { name: "time", who: "nour", path: (at) => `${at.me.nour}/time/` },
  { name: "templates", who: "nour", path: () => "/templates/" },
  { name: "clients", who: "layla", path: () => "/clients/" },
  { name: "client", who: "layla", path: (at) => at.client },
  {
    name: "report",
    who: "nour",
    path: (at) => `${at.project.CAFE}/reports/new/`,
    act: (page) => drawPdf(page, 2),
  },
  { name: "projects", who: "layla", path: () => "/projects/overview/" },
  { name: "help", who: "nour", path: () => "/help/" },
  { name: "setup", who: "layla", path: () => "/setup/" },
  { name: "people", who: "layla", path: () => "/settings/members/" },
  { name: "roles", who: "layla", path: () => "/settings/roles/" },
  { name: "email", who: "omar", path: () => "/settings/email/" },
  { name: "ai", who: "omar", path: () => "/settings/ai/" },
  { name: "sign-in", who: "omar", path: () => "/settings/sign-in/" },
  { name: "programs", who: "omar", path: () => "/settings/api/", ready: programs },
  { name: "api-reference", who: "omar", path: () => "/settings/api-reference/" },
  {
    name: "audit",
    who: "layla",
    path: () => "/settings/audit-log/",
    act: async (page, say) => {
      await page
        .getByText(say(["Filters", "عوامل التصفية"]), { exact: true })
        .last()
        .click();
      await page.getByRole("option", { name: say("pz-audit:filter.actor") }).click();
      await page.getByRole("option", { name: say(["Layla Haddad", "ليلى حداد"]) }).click();
      await page.keyboard.press("Escape");
      await page.getByText(say("pz-audit:hidden_left_out")).waitFor();
    },
  },
  { name: "phone-home", who: "nour", path: () => "/", isPhone: true },
  { name: "phone-approvals", who: "layla", path: (at) => `${at.me.layla}/approvals/`, isPhone: true },
];

let programsMade: Promise<unknown> | undefined;

/** A program of the company with a token of its own, and a token of Omar's. The company has none of them. */
function programs(studio: Studio, say: Say) {
  programsMade ??= (async () => {
    const omar = (await studio.ask("omar", "/api/users/me/")).id as string;
    const all = "/api/pz/service-accounts/";
    const account = await studio.send("omar", "POST", all, {
      name: say(["Till sync", "مزامنة الصناديق"]),
      purpose: say(["Sends the sales of each day from the tills", "يرسل مبيعات كل يوم من الصناديق"]),
      responsible: omar,
    });
    const { id } = (await account.json()) as { id: string };
    await studio.send("omar", "POST", `${all}${id}/tokens/`, {
      name: say(["Tills", "الصناديق"]),
      areas: { work: "write" },
      places: null,
      expires_at: null,
    });
    const month = new Date(Date.now() + 30 * 86_400_000).toISOString();
    await studio.send("omar", "POST", "/api/pz/me/tokens/", {
      name: say(["Weekly numbers", "أرقام الأسبوع"]),
      areas: { work: "read", dashboards: "read" },
      places: null,
      expires_at: month,
    });
  })();
  return programsMade;
}
