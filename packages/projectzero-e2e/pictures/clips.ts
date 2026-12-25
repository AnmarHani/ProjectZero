// SPDX-License-Identifier: AGPL-3.0-only

import type { Page } from "playwright-core";
import type { Hand } from "./hand.ts";
import type { Addresses } from "./shots.ts";
import { SPACE } from "./studio.ts";
import type { Layout, Studio } from "./studio.ts";
import type { Say } from "./words.ts";

export type Clip = {
  /** The name of the files, and `clip` of an article in the catalogue of Help. */
  name: string;
  /** Who does it: a name in `apps/api/projectzero/sample/people.py`. */
  who: string;
  path: (at: Addresses) => string;
  /** It shows a new automation that begins with this example, and that is gone afterwards. */
  example?: string;
  layout?: Layout;
  /** Also as a GIF in `docs/images/clips/`, for the README and the feature page. */
  isShown?: boolean;
  /** From five to twelve seconds, one thing only. */
  act: (page: Page, hand: Hand, say: Say) => Promise<void>;
  /** Takes away what would be in the way of the next clip. */
  tidy?: (studio: Studio) => Promise<unknown>;
};

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true }).first();

export const clips: Clip[] = [
  {
    name: "make-an-access-token",
    who: "nour",
    path: () => "/settings/profile/api-tokens/",
    act: async (page, hand, say) => {
      await hand.click(button(page, say("pz-tokens:new")));
      await hand.write(say(["Weekly numbers", "أرقام الأسبوع"]));
      const window = page.getByRole("dialog");
      // Reading work items, the first area of the table.
      await hand.click(window.locator("tbody tr").first().getByRole("checkbox").first());
      await hand.rest(500);
      await hand.click(window.getByRole("button", { name: say("pz-tokens:make"), exact: true }));
      await hand.rest(2000);
    },
  },
  {
    name: "create-a-work-item",
    isShown: true,
    who: "nour",
    path: (at) => `${at.project.CAFE}/issues/`,
    act: async (page, hand, say) => {
      await hand.click(button(page, say("navigation:sidebar.new_work_item")));
      await hand.write(say(["Order the sign for the door", "طلب لافتة الباب"]));
      await hand.rest(500);
      await hand.click(page.getByRole("dialog").getByRole("button", { name: say("common:save"), exact: true }));
      await hand.rest(1500);
    },
  },
  {
    name: "approve-a-request",
    isShown: true,
    who: "layla",
    path: (at) => `${at.me.layla}/approvals/`,
    act: async (page, hand, say) => {
      // On the title, which follows the number.
      await hand.click(page.getByText(/^FIN-\d+$/).first(), Number(say(["2.5", "-1.5"])));
      await hand.rest(1200);
      await hand.click(button(page, say("pz-approvals:decide.approve")));
      await hand.rest(1800);
    },
  },
  {
    name: "send-a-request",
    isShown: true,
    who: "nour",
    path: () => "/",
    act: async (page, hand, say) => {
      await hand.click(button(page, say("pz-your-work:need.all")));
      const window = page.getByRole("dialog");
      await hand.click(page.getByPlaceholder(say("pz-new-request:search")));
      await hand.write(say(["equip", "معدات"]));
      await hand.click(window.getByText(say(["New equipment", "معدات جديدة"]), { exact: true }));
      // The title has the cursor, and its first words are selected.
      await hand.write(say(["A printer for the till", "طابعة للصندوق"]));
      await hand.click(window.getByRole("textbox").nth(1));
      await hand.write(say(["One small receipt printer", "طابعة إيصالات صغيرة"]));
      await hand.click(window.getByRole("textbox").nth(2));
      await hand.write(say(["Ours jams every morning", "تتعطل طابعتنا كل صباح"]));
      await hand.click(window.getByRole("button", { name: say("pz-new-request:send"), exact: true }));
      await hand.rest(1800);
    },
  },
  {
    name: "build-a-dashboard",
    isShown: true,
    who: "nour",
    path: () => "/dashboards/",
    act: async (page, hand, say) => {
      await hand.click(button(page, say("pz-dashboards:new")));
      await hand.rest(700);
      await hand.click(page.getByRole("dialog").locator("button[aria-busy]").nth(1));
      await hand.rest(2500);
    },
  },
  {
    name: "automations",
    isShown: true,
    who: "omar",
    path: () => "/automations/",
    act: async (page, hand, say) => {
      await hand.click(button(page, say("pz-automation:new")));
      await hand.rest(700);
      await hand.click(page.locator("[data-example]").nth(1));
      await hand.rest(2500);
    },
  },
  {
    name: "edit-an-automation",
    who: "omar",
    path: () => "/automations/",
    example: "sort_requests",
    act: async (page, hand, say) => {
      const steps = page.locator(".react-flow__node");
      const choose = (text: string) => hand.click(page.getByRole("menuitem", { name: say(text), exact: true }));
      await hand.ask(steps.nth(2));
      await choose("pz-flow:menu.duplicate");
      await hand.rest(900);
      await hand.ask(steps.last());
      await choose("pz-flow:menu.rename");
      await hand.write(say(["Give it to Dina", "إسناد إلى دينا"]));
      await hand.rest(1400);
    },
  },
  {
    name: "call-a-web-address",
    who: "omar",
    path: () => "/automations/",
    example: "watch_address",
    act: async (page, hand, say) => {
      await hand.click(page.locator(".react-flow__node").nth(1));
      await hand.click(page.locator('[data-key="url"]').getByRole("textbox"));
      await hand.write("https://shop.example.com/health");
      await hand.click(button(page, say("pz-flow:codes.add")));
      await hand.write("4**");
      await hand.rest(1800);
    },
  },
  {
    name: "send-requests-automatically",
    who: "omar",
    path: () => "/automations/",
    example: "monthly_request",
    act: async (page, hand, say) => {
      await hand.click(page.locator(".react-flow__node").nth(1));
      await hand.click(page.locator('[data-key="type"]').getByRole("button").first());
      await hand.write(say(["equip", "معدات"]));
      await hand.click(page.getByRole("option", { name: say(["New equipment", "معدات جديدة"]) }).first());
      await hand.rest(900);
      await hand.to(page.locator('[data-key="answers"]').getByRole("textbox").first());
      await hand.rest(1600);
    },
  },
  {
    name: "search-and-command-menu",
    who: "nour",
    path: () => "/",
    act: async (page, hand, say) => {
      await page.keyboard.press("Control+k");
      await hand.rest(700);
      await hand.write(say(["price", "الأسعار"]));
      await hand.rest(1200);
      await page.keyboard.press("Enter");
      await hand.rest(3800);
    },
  },
  {
    name: "stickies",
    who: "nour",
    path: () => "/stickies/",
    act: async (page, hand, say) => {
      await hand.click(button(page, say("stickies:stickies.add")));
      await hand.write(say(["Ask Dina about the printer", "سؤال دينا عن الطابعة"]));
      await hand.click(page.getByRole("button", { name: say("pz-stickies:pin") }).first());
      await hand.rest(1500);
    },
    tidy: async (studio) => {
      const stickies = `/api/workspaces${SPACE}/stickies/`;
      const pinned = (await studio.ask("nour", `${stickies}?pinned=true`)).results as { id: string }[];
      await Promise.all(pinned.map(({ id }) => studio.send("nour", "DELETE", `${stickies}${id}/`)));
    },
  },
  {
    name: "create-a-request-type",
    who: "omar",
    path: () => "/departments/IT/request-types/",
    act: async (page, hand, say) => {
      await hand.click(button(page, say("pz-request-types:new")));
      const window = page.getByRole("dialog");
      await hand.write("Parking space");
      await hand.click(window.getByRole("textbox").nth(1));
      await hand.write("موقف سيارة");
      await hand.click(window.getByRole("button", { name: say("pz-request-types:create"), exact: true }));
      await hand.rest(2500);
    },
    tidy: async (studio) => {
      const { departments } = (await studio.ask("omar", "/api/pz/tree/")) as {
        departments: { code: string; children: { kind: string; id: string; label: string }[] }[];
      };
      const made = departments
        .find(({ code }) => code === "IT")!
        .children.filter(({ kind, label }) => kind === "type" && ["Parking space", "موقف سيارة"].includes(label));
      await Promise.all(made.map(({ id }) => studio.send("omar", "DELETE", `/api/pz/request-types/${id}/`)));
    },
  },
  // The last one, because it moves the dates of the project that the others show.
  {
    name: "timeline",
    isShown: true,
    who: "nour",
    path: (at) => `${at.project.CAFE}/issues/`,
    layout: "gantt_chart",
    act: async (page, hand, say) => {
      const name = say(["Build the bar", "تركيب البار"]);
      await hand.drag(page.locator(`[data-timeline-bar][aria-label*="${name}"]`), { x: 110, y: 0 });
      await hand.rest(1200);
      await hand.click(button(page, say("pz-timeline:all")));
      await hand.rest(1600);
    },
  },
];
