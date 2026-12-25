// SPDX-License-Identifier: AGPL-3.0-only

// One thing after the other, as a person would do it.
// oxlint-disable no-await-in-loop

import { chromium } from "playwright-core";
import type { Browser, BrowserContext, Page, Request } from "playwright-core";

export const HOME = "http://127.0.0.1:18090";
const PASSWORD = "Sample-Harbour-38";
// The address comes from the name, and a name in Arabic letters gives none.
export const SPACE = process.argv[2] === "ar" ? "/organization" : "/marsa-coffee";

export type Language = "en" | "ar";
export type Theme = "light" | "dark";
type Example = { key: string; places: string[] };
export type Look = { language: Language; theme: Theme; isPhone: boolean };

const SIZES = { desktop: { width: 1440, height: 900 }, phone: { width: 390, height: 844 } };

/** A browser in which people of the made-up company are signed in, each once for a look. */
export class Studio {
  private browser?: Browser;
  private rooms = new Map<string, BrowserContext>();
  private language: Language;

  constructor(language: Language) {
    this.language = language;
  }

  async room(who: string, theme: Theme = "light", isPhone = false): Promise<BrowserContext> {
    const key = `${who} ${theme} ${isPhone}`;
    const room = this.rooms.get(key) ?? (await this.open(who, { language: this.language, theme, isPhone }));
    this.rooms.set(key, room);
    return room;
  }

  /** A new page in the room. The theme belongs to the account, so the room of the other theme may have changed it. */
  async page(who: string, theme: Theme, isPhone: boolean): Promise<Page> {
    const room = await this.room(who, theme, isPhone);
    const { csrf_token } = await (await room.request.get("/auth/get-csrf-token/")).json();
    await room.request.patch("/api/users/me/profile/", {
      data: { theme: { theme } },
      headers: { "X-CSRFToken": csrf_token, Referer: HOME },
    });
    const page = await room.newPage();
    watch(page);
    return page;
  }

  /** What the app answers to this person. */
  async ask(who: string, path: string) {
    const answer = await (await this.room(who)).request.get(path);
    if (!answer.ok()) throw new Error(`${path} answers ${answer.status()}`);
    return answer.json();
  }

  async send(who: string, method: string, path: string, data?: unknown) {
    const { request } = await this.room(who);
    const { csrf_token } = await (await request.get("/auth/get-csrf-token/")).json();
    const answer = await request.fetch(path, { method, data, headers: { "X-CSRFToken": csrf_token, Referer: HOME } });
    if (!answer.ok()) throw new Error(`${method} ${path} answers ${answer.status()}: ${await answer.text()}`);
    return answer;
  }

  /** The id of a new automation that begins with an example, in the first department or project that it fits. */
  async begin(who: string, example: string): Promise<string> {
    const about = "/api/pz/automation";
    const { places } = (await this.ask(who, `${about}/examples/`)).results.find(
      (each: Example) => each.key === example
    );
    const { projects, departments = [] } = await this.ask(who, `${about}/options/`);
    const place = places.includes("department") ? { department: departments[0].id } : { project: projects[0].id };
    return (await (await this.send(who, "POST", `${about}/flows/`, { place, example })).json()).id;
  }

  private async open(who: string, look: Look): Promise<BrowserContext> {
    this.browser ??= await chromium.launch({
      // The whole browser, because the small one without windows shows no PDF.
      channel: "chromium",
      executablePath: process.env.CHROMIUM_EXECUTABLE,
    });
    const room = await this.browser.newContext({
      baseURL: HOME,
      viewport: look.isPhone ? SIZES.phone : SIZES.desktop,
      deviceScaleFactor: 2,
      locale: look.language,
      colorScheme: look.theme,
      timezoneId: "Asia/Riyadh",
      serviceWorkers: "block",
      isMobile: look.isPhone,
      hasTouch: look.isPhone,
    });
    const { csrf_token } = await (await room.request.get("/auth/get-csrf-token/")).json();
    const answer = await room.request.post("/auth/sign-in/", {
      form: { csrfmiddlewaretoken: csrf_token, email: `${who}@marsa.example`, password: PASSWORD },
      headers: { "X-CSRFToken": csrf_token, Referer: HOME },
      maxRedirects: 0,
    });
    if (/error/.test(answer.headers().location ?? ""))
      throw new Error(`${who} cannot sign in: ${answer.headers().location}`);
    // The app asks about meetings that are over, on whatever page one is.
    const over = await room.request.get("/api/pz/meetings/ended/");
    const fresh = (await (await room.request.get("/auth/get-csrf-token/")).json()).csrf_token;
    for (const { item_id: id } of over.ok() ? (await over.json()).meetings : [])
      await room.request.post(`/api/pz/meetings/ended/${id}/`, {
        data: { answer: "later" },
        headers: { "X-CSRFToken": fresh, Referer: HOME },
      });
    await room.addInitScript(
      ([language, theme]) => {
        localStorage.setItem("userLanguage", language);
        localStorage.setItem("theme", theme);
      },
      [look.language, look.theme] as const
    );
    return room;
  }

  async close() {
    await this.browser?.close();
  }
}

export type Layout = "kanban" | "list" | "gantt_chart" | "spreadsheet" | "calendar";

/** Work items in this layout, whatever the person has chosen the last time. */
export async function showAs(page: Page, layout: Layout) {
  await page.route(/\/user-properties\/$/, async (route) => {
    const answer = await route.fetch();
    const kept = await answer.json();
    // A board has one column for each status, as when a person chooses it.
    const grouped = layout === "kanban" && { group_by: "state" };
    kept.display_filters = { ...kept.display_filters, layout, ...grouped };
    await route.fulfill({ response: answer, json: kept });
  });
}

/** Opens an address of the company, or a public one, and waits until nothing moves any more. */
export async function visit(page: Page, path: string) {
  // Forms in public and the settings of one's own account belong to no organization.
  const isOwn = path.startsWith("/f/") || path.startsWith("/settings/profile/");
  await page.goto(isOwn ? path : SPACE + path, { waitUntil: "domcontentloaded" });
  await settle(page);
}

/** The questions that a page still waits for, each with the moment it was asked, and when the last began or ended. */
const asking = new WeakMap<Page, { open: Map<Request, number>; last: number }>();

function watch(page: Page) {
  const state = { open: new Map<Request, number>(), last: Date.now() };
  asking.set(page, state);
  page.on("request", (request) => {
    state.open.set(request, Date.now());
    state.last = Date.now();
  });
  const done = (request: Request) => {
    state.open.delete(request);
    state.last = Date.now();
  };
  page.on("requestfinished", done);
  page.on("requestfailed", done);
}

export async function settle(page: Page) {
  const state = asking.get(page);
  if (state) {
    // The app keeps a question open all the time, so the browser's "network idle" never comes. The page is quiet
    // when nothing has begun or ended for half a second, apart from questions that have been open for long.
    const end = Date.now() + 15_000;
    while (Date.now() < end) {
      const now = Date.now();
      const isAsking = [...state.open.values()].some((at) => now - at < 4000);
      if (!isAsking && now - state.last > 500) break;
      await page.waitForTimeout(100);
    }
  } else {
    await page.waitForLoadState("networkidle", { timeout: 15_000 }).catch(() => undefined);
  }
  await page.evaluate(async () => {
    await document.fonts.ready;
    const moving = document.getAnimations().filter((each) => each instanceof CSSTransition);
    await Promise.allSettled(moving.map((each) => each.finished));
  });
  await page.waitForTimeout(400);
}

/** The picture as WebP. The browser itself makes it from the PNG, so nothing else has to be installed. */
export async function toWebp(page: Page, png: Buffer, quality = 0.86): Promise<Buffer> {
  const encoded = await page.evaluate(
    async ([data, wanted]) => {
      const bytes = Uint8Array.from(atob(data as string), (letter) => letter.charCodeAt(0));
      const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
      const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
      canvas.getContext("2d")!.drawImage(bitmap, 0, 0);
      const blob = await canvas.convertToBlob({ type: "image/webp", quality: wanted as number });
      let text = "";
      for (const byte of new Uint8Array(await blob.arrayBuffer())) text += String.fromCharCode(byte);
      return btoa(text);
    },
    [png.toString("base64"), quality] as const
  );
  return Buffer.from(encoded, "base64");
}

/**
 * A browser that takes pictures at double size leaves the PDF in a frame at half of it. So the frame's own PDF is drawn
 * once more in a window of twice the size, at this page, and that picture stands in the frame's place.
 */
export async function drawPdf(page: Page, atPage: number) {
  const frame = page.locator("iframe").last();
  await frame.waitFor();
  const box = await frame.boundingBox();
  if (!box) throw new Error("The PDF is not on the screen");
  const pdf = await frame.evaluate(async (element: HTMLIFrameElement) => {
    const bytes = new Uint8Array(await (await fetch(element.src)).arrayBuffer());
    return btoa(Array.from(bytes, (byte) => String.fromCharCode(byte)).join(""));
  });
  const room = await page
    .context()
    .browser()!
    .newContext({ viewport: { width: Math.round(box.width * 2), height: Math.round(box.height * 2) } });
  const sheet = await room.newPage();
  await sheet.route(`${HOME}/plan.pdf*`, (route) =>
    route.fulfill({ contentType: "application/pdf", body: Buffer.from(pdf, "base64") })
  );
  await sheet.goto(`${HOME}/plan.pdf#toolbar=0&navpanes=0&view=FitH&page=${atPage}`);
  await sheet.waitForTimeout(4000);
  const drawn = (await sheet.screenshot()).toString("base64");
  await room.close();
  await frame.evaluate((element, png) => {
    const picture = document.createElement("img");
    picture.src = `data:image/png;base64,${png}`;
    picture.className = element.className;
    element.replaceWith(picture);
  }, drawn);
}
