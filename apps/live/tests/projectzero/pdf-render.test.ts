// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";
import { PDFParse } from "pdf-parse";
import { LIMITS, ModelProblem, readReport } from "@/projectzero/pdf/model";
import type { Report } from "@/projectzero/pdf/model";
import { onColor } from "@/projectzero/pdf/palette";
import { renderReport } from "@/projectzero/pdf/render";
import { directionOf } from "@/projectzero/pdf/words";

// A 1 by 1 PNG.
const LOGO =
  "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";

const WORDS = {
  en: {
    title: "Support overview",
    subtitle: "Filtered by Support desk",
    read: "Data read at",
    note: "Shows only items you can open",
    page: "Page {page} of {pages}",
    open: "Open requests",
    done: "Done this month",
    byState: "Requests by state",
    trend: "Opened per week",
    share: "Share by priority",
    latest: "Latest requests",
    about: "About this dashboard",
    failed: "This widget could not be read",
    more: "12 more than last week",
    weeks: "Tasks over the weeks",
    today: "Today",
    words: ["Open", "Closed", "Week one", "Week two", "Urgent", "Low", "Printer broken", "Laptop request"],
  },
  ar: {
    title: "نظرة على الدعم",
    subtitle: "مصفّاة حسب مكتب الدعم",
    read: "قُرئت البيانات في",
    note: "يعرض العناصر التي يمكنك فتحها فقط",
    page: "صفحة {page} من {pages}",
    open: "الطلبات المفتوحة",
    done: "أُنجز هذا الشهر",
    byState: "الطلبات حسب الحالة",
    trend: "المفتوحة كل أسبوع",
    share: "النسبة حسب الأولوية",
    latest: "أحدث الطلبات",
    about: "عن هذه اللوحة",
    failed: "تعذّرت قراءة هذه الأداة",
    more: "أكثر بمقدار 12 من الأسبوع الماضي",
    weeks: "المهام على مدى الأسابيع",
    today: "اليوم",
    words: ["مفتوحة", "مغلقة", "الأسبوع الأول", "الأسبوع الثاني", "عاجلة", "منخفضة", "الطابعة معطلة", "طلب حاسوب"],
  },
};

/** A report with every kind of body. */
function report(locale: "en" | "ar", page: Report["page"] = { size: "A4", orientation: "landscape" }) {
  const w = WORDS[locale];
  const [open, closed, weekOne, weekTwo, urgent, low, printer, laptop] = w.words;
  return {
    version: 1,
    locale,
    direction: locale === "ar" ? "rtl" : "ltr",
    page,
    brand: { name: "Northwind", color: "#1F6FEB", logo: LOGO },
    title: w.title,
    subtitle: w.subtitle,
    meta: [{ label: w.read, value: "2026-12-18 09:00" }],
    notes: [w.note],
    page_label: w.page,
    rows: [
      {
        widgets: [
          {
            width: 3,
            title: w.open,
            note: null,
            body: { kind: "number", value: "1,284", caption: w.note, change: w.more },
          },
          { width: 3, title: w.done, note: null, body: { kind: "progress", ratio: 0.62, value: "62%" } },
          {
            width: 6,
            title: w.byState,
            note: w.note,
            body: {
              kind: "bar",
              series: [{ label: open }, { label: closed }],
              groups: [
                { label: weekOne, values: [12, 30], texts: ["12", "30"] },
                { label: weekTwo, values: [7, 41], texts: ["7", "41"] },
              ],
            },
          },
        ],
      },
      {
        widgets: [
          {
            width: 6,
            title: w.trend,
            note: null,
            body: {
              kind: "line",
              series: [{ label: open }],
              groups: [
                { label: weekOne, values: [12], texts: ["12"] },
                { label: weekTwo, values: [7], texts: ["7"] },
              ],
            },
          },
          {
            width: 6,
            title: w.share,
            note: null,
            body: {
              kind: "pie",
              slices: [
                { label: urgent, value: 3, text: "3 (25%)", color: "#EF4444" },
                { label: low, value: 9, text: "9 (75%)" },
              ],
            },
          },
        ],
      },
      {
        widgets: [
          {
            width: 8,
            title: w.latest,
            note: null,
            body: {
              kind: "table",
              columns: [
                { label: "ID", align: "start" },
                { label: w.title, align: "start" },
                { label: "#", align: "end" },
              ],
              rows: [
                ["REQ-1", printer, "2"],
                ["REQ-2", laptop, "1"],
              ],
              more: "+ 48",
            },
          },
          { width: 4, title: w.about, note: null, body: { kind: "text", paragraphs: [w.subtitle] } },
        ],
      },
      {
        widgets: [
          {
            width: 12,
            title: w.weeks,
            note: null,
            body: {
              kind: "timeline",
              from: "2026-12-06",
              to: "2027-01-30",
              today: { at: 0.25, label: w.today },
              bars: [
                { label: printer, text: "2026-12-06 – 2026-12-31", start: 0, end: 0.46, done: 0.5 },
                { label: laptop, text: "2026-12-20 – 2027-03-01", start: 0.25, end: 1, done: 0 },
              ],
            },
          },
        ],
      },
      { widgets: [{ width: 12, title: w.failed, note: null, body: { kind: "message", text: w.failed } }] },
    ],
  };
}

const plain = (body: object, title = "") => ({ widgets: [{ width: 12, title, note: null, plain: true, body }] });

/** A report that is handed to a client: a cover, sections and what only they have. */
function handedOver(locale: "en" | "ar", rows = 60) {
  const w = WORDS[locale];
  return {
    ...report(locale, { size: "A4", orientation: "portrait" }),
    cover: {
      kind: w.about,
      for: w.subtitle,
      client_logo: LOGO,
      lines: [
        { label: w.read, value: "18 Dec 2026" },
        { label: w.today, value: "1 – 31 Jan" },
      ],
      path: { from: "6 Dec 2026", to: "30 Jan 2027", today: 0.4, stops: [{ at: 0.2, done: true }, { at: 0.8 }] },
    },
    running: `${w.title}, 18 Dec 2026`,
    rows: [
      { heading: w.done, ...plain({ kind: "callout", color: "#0E7A4E", label: w.more, paragraphs: [w.note] }) },
      plain({ kind: "facts", facts: [w.open, w.done].map((label) => ({ label, value: "12" })) }),
      {
        heading: w.weeks,
        ...plain({
          kind: "timeline",
          from: "",
          to: "",
          ticks: [
            { at: 0, label: "Dec" },
            { at: 0.5, label: "Jan" },
          ],
          today: null,
          bars: [
            { label: w.words[6], text: "6 – 31 Dec", start: 0, end: 0.46, done: 1 },
            { label: w.words[7], text: "31 Jan", start: 0.98, end: 1, done: 0, milestone: true },
          ],
        }),
      },
      {
        heading: w.latest,
        ...plain(
          {
            kind: "table",
            columns: [
              { label: "Subject", align: "start", width: 4 },
              { label: "#", align: "end" },
            ],
            rows: Array.from({ length: rows }, (_, index) => [`${w.words[6]} ${index}`, String(index)]),
            more: null,
          },
          w.byState
        ),
      },
    ],
  };
}

const timeline = (bar: { start: number; end: number }) => ({
  width: 12,
  title: "",
  note: null,
  body: { kind: "timeline", from: "", to: "", today: null, bars: [{ label: "", text: "", done: 0, ...bar }] },
});

async function textOf(pdf: Buffer): Promise<string> {
  const parsed = await new PDFParse(new Uint8Array(pdf)).getText();
  return parsed.pages.map((page) => page.text).join("\n");
}

const mediaBox = (pdf: Buffer) => {
  const found = /\/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]/.exec(pdf.toString("latin1"));
  return found ? [Math.round(Number(found[1])), Math.round(Number(found[2]))] : null;
};

/**
 * Arabic comes back from the PDF in the order it is drawn, and joined letters such as lam-alef come back turned around.
 * So a phrase is held when each of its words is there with the same letters, in any order, alef and hamza aside.
 */
const letters = (word: string) => [...word.replace(/[اأإآء]/g, "")].toSorted().join("");
const holds = (text: string, phrase: string) => {
  const found = new Set(text.split(/\s+/).map(letters));
  return phrase.split(" ").every((word) => found.has(letters(word)));
};

describe("the report model", () => {
  it("accepts every kind of body", () => {
    const read = readReport(report("en"));
    expect(read.rows.flatMap((band) => band.widgets.map((widget) => widget.body.kind))).toEqual([
      "number",
      "progress",
      "bar",
      "line",
      "pie",
      "table",
      "text",
      "timeline",
      "message",
    ]);
  });

  it("takes a logo of any length that the whole report allows", () => {
    const logo = `data:image/png;base64,${"A".repeat(1_400_000)}`;
    expect(readReport({ ...report("en"), brand: { name: "x", color: "#000000", logo } }).brand.logo).toBe(logo);
  });

  it("names the first problem", () => {
    const wrong = report("en");
    (wrong.rows[1]!.widgets[0]!.body as { kind: string }).kind = "gauge";
    expect(() => readReport(wrong)).toThrow("rows[1].widgets[0].body.kind: not one of number");
    for (const [change, problem] of [
      [{ version: 2 }, "version"],
      [{ direction: "up" }, "direction"],
      [{ brand: { name: "x", color: "blue", logo: null } }, "brand.color"],
      [{ brand: { name: "x", color: "#000000", logo: "https://elsewhere.test/a.png" } }, "brand.logo"],
      [{ page: { size: "A3", orientation: "portrait" } }, "page.size"],
      [{ rows: [{ widgets: [timeline({ start: 0.6, end: 0.4 })] }] }, "rows[0].widgets[0].body.bars[0]"],
      [{ rows: [{ widgets: [timeline({ start: 0, end: 1.2 })] }] }, "rows[0].widgets[0].body.bars[0].end"],
    ] as const) {
      try {
        readReport({ ...report("en"), ...change });
        expect.unreachable();
      } catch (error) {
        expect(error).toBeInstanceOf(ModelProblem);
        expect((error as ModelProblem).code).toBe("invalid_model");
        expect((error as ModelProblem).problem.startsWith(problem)).toBe(true);
      }
    }
    const uneven = report("en");
    (uneven.rows[0]!.widgets[2]!.body as { groups: { texts: string[] }[] }).groups[0]!.texts.pop();
    expect(() => readReport(uneven)).toThrow("needs one value and one text for each series");
  });

  it("refuses a model that is too large", () => {
    const many = {
      ...report("en"),
      rows: [{ widgets: Array(LIMITS.widgets + 1).fill(report("en").rows[3]!.widgets[0]) }],
    };
    expect(() => readReport(many)).toThrow(expect.objectContaining({ code: "too_large" }));
    const long = report("en");
    const table = long.rows[2]!.widgets[0]!.body as { rows: string[][] };
    table.rows = Array(LIMITS.tableRows + 1).fill(["a", "b", "c"]);
    expect(() => readReport(long)).toThrow(expect.objectContaining({ code: "too_large" }));
  });
});

describe("a report for a client", () => {
  it("may hold more than a dashboard", () => {
    const rows = LIMITS.tableRows + 1;
    expect(readReport(handedOver("en", rows)).rows).toHaveLength(4);
    expect(() => readReport({ ...handedOver("en", rows), cover: null })).toThrow(
      expect.objectContaining({ code: "too_large" })
    );
    expect(() => readReport(handedOver("en", LIMITS.document.tableRows + 1))).toThrow();
  });

  for (const locale of ["en", "ar"] as const) {
    it(`begins with a cover and repeats the head of a table (${locale})`, async () => {
      const w = WORDS[locale];
      const parsed = await new PDFParse(new Uint8Array(await renderReport(readReport(handedOver(locale))))).getText();
      const pages = parsed.pages.map((page) => page.text);
      for (const phrase of [w.title, w.about, w.subtitle, "Northwind"]) expect(holds(pages[0]!, phrase)).toBe(true);
      expect(pages[0]).not.toContain("Subject");
      for (const phrase of [w.done, w.weeks, w.latest, w.byState]) expect(holds(pages[1]!, phrase)).toBe(true);
      expect(pages.length).toBeGreaterThan(2);
      for (const page of pages.slice(1)) expect(page).toContain("Subject");
    }, 30_000);
  }

  it("gives every text its direction", () => {
    expect(directionOf("أُنجز 62%.", "rtl")).toBe("rtl");
    expect(directionOf("62%", "rtl")).toBe("rtl");
    expect(directionOf("Launch the shop.", "rtl")).toBe("ltr");
    expect(directionOf("إطلاق المتجر.", "ltr")).toBe("rtl");
    expect(directionOf("Launch: المتجر", "ltr")).toBe("ltr");
  });

  it("writes on a light colour in ink and on a dark one in white", () => {
    expect([onColor("#FFD84D"), onColor("#0B6B6B")]).toEqual(["#1F2328", "#FFFFFF"]);
  });
});

describe("the PDF", () => {
  for (const [size, orientation, width, height] of [
    ["A4", "landscape", 842, 595],
    ["A4", "portrait", 595, 842],
    ["LETTER", "landscape", 792, 612],
    ["LETTER", "portrait", 612, 792],
  ] as const) {
    it(`is ${size} ${orientation}`, async () => {
      const pdf = await renderReport(readReport(report("en", { size, orientation })));
      expect(pdf.toString("ascii", 0, 5)).toBe("%PDF-");
      expect(mediaBox(pdf)).toEqual([width, height]);
    }, 30_000);
  }

  it("holds the words of an English model in their order", async () => {
    const pdf = await renderReport(readReport(report("en")));
    const text = await textOf(pdf);
    const w = WORDS.en;
    const order = [w.title, w.subtitle, w.read, w.open, "1,284", w.done, "62%", w.byState, "Week one", w.trend];
    const places = order.map((phrase) => text.indexOf(phrase));
    expect(places.every((place) => place >= 0)).toBe(true);
    expect([...places].toSorted((a, b) => a - b)).toEqual(places);
    for (const phrase of [
      w.share,
      "3 (25%)",
      w.latest,
      "Printer broken",
      "+ 48",
      w.about,
      w.failed,
      w.more,
      w.weeks,
      w.today,
      "Page 1 of",
    ]) {
      expect(text).toContain(phrase);
    }
    expect(text).toContain("Northwind");
  }, 30_000);

  it("holds the words of an Arabic model", async () => {
    const pdf = await renderReport(readReport(report("ar", { size: "A4", orientation: "portrait" })));
    const text = await textOf(pdf);
    const w = WORDS.ar;
    for (const phrase of [
      w.title,
      w.open,
      w.done,
      w.byState,
      w.trend,
      w.share,
      w.latest,
      w.about,
      w.failed,
      w.weeks,
      w.today,
    ]) {
      expect(holds(text, phrase), phrase).toBe(true);
    }
    for (const phrase of [...w.words, "1,284", "62%", "Northwind"]) expect(holds(text, phrase), phrase).toBe(true);
  }, 30_000);

  it("continues a long table on the next pages", async () => {
    const model = report("en");
    const table = model.rows[2]!.widgets[0]!.body as { rows: string[][] };
    table.rows = Array.from({ length: 60 }, (_, index) => [`REQ-${index}`, `Row number ${index}`, String(index)]);
    const pdf = await renderReport(readReport(model));
    const text = await textOf(pdf);
    for (const index of [0, 30, 59]) expect(text).toContain(`Row number ${index}`);
    expect(text).toContain("Page 3 of");
  }, 30_000);

  it("continues a long text on the next pages", async () => {
    const model = report("en");
    const paragraphs = Array.from({ length: 40 }, (_, index) => `Paragraph${index} ${"word ".repeat(120)}`);
    model.rows[0]!.widgets[0]!.body = { kind: "text", paragraphs };
    const pdf = await renderReport(readReport(model));
    const text = await textOf(pdf);
    for (const index of [0, 20, 39]) expect(text).toContain(`Paragraph${index}`);
    expect(text).toContain("Page 3 of");
  }, 30_000);

  it("waits its turn and answers late work", async () => {
    const model = readReport(report("en"));
    const [first, second] = await Promise.all([renderReport(model), renderReport(model)]);
    expect(first.length).toBeGreaterThan(1000);
    expect(second.length).toBeGreaterThan(1000);
    await expect(renderReport(model, 1)).rejects.toThrow();
  }, 60_000);
});
