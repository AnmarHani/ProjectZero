// SPDX-License-Identifier: AGPL-3.0-only

import type { AddressInfo } from "node:net";
import type { Server } from "node:http";
import express from "express";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { registerController } from "@plane/decorators";

const SECRET = "test-live-secret";

vi.mock("@/env", () => ({ env: { LIVE_SERVER_SECRET_KEY: "test-live-secret", API_BASE_URL: "http://api.test" } }));

const { ReportPdfController, REPORT_TYPE } = await import("@/projectzero/pdf/controller");

let server: Server;
let address: string;

beforeAll(async () => {
  // As the live server is set up: its own JSON reader, limited to 100 kB, comes first.
  const app = express();
  app.use(express.json());
  const router = express.Router();
  registerController(router, ReportPdfController);
  app.use("/live", router);
  server = app.listen(0);
  await new Promise((resolve) => server.once("listening", resolve));
  address = `http://127.0.0.1:${(server.address() as AddressInfo).port}/live/pz/pdf-render`;
});

afterAll(() => new Promise((resolve) => server.close(resolve)));

const MODEL = {
  version: 1,
  locale: "en",
  direction: "ltr",
  page: { size: "A4", orientation: "landscape" },
  brand: { name: "Northwind", color: "#1F6FEB", logo: null },
  title: "Support overview",
  subtitle: null,
  meta: [],
  notes: [],
  page_label: "Page {page} of {pages}",
  rows: [{ widgets: [{ width: 12, title: "About", note: null, body: { kind: "text", paragraphs: ["Hello"] } }] }],
};

const send = (body: unknown, headers: Record<string, string> = { "live-server-secret-key": SECRET }) =>
  fetch(address, {
    method: "POST",
    headers: { "content-type": REPORT_TYPE, ...headers },
    body: typeof body === "string" ? body : JSON.stringify(body),
  });

describe("POST /live/pz/pdf-render", () => {
  it("answers a PDF", async () => {
    const answer = await send(MODEL);
    expect(answer.status).toBe(200);
    expect(answer.headers.get("content-type")).toBe("application/pdf");
    expect(answer.headers.get("cache-control")).toBe("no-store");
    expect(Buffer.from(await answer.arrayBuffer()).toString("ascii", 0, 5)).toBe("%PDF-");
  }, 30_000);

  it("is only for the API", async () => {
    const answers = await Promise.all([send(MODEL, {}), send(MODEL, { "live-server-secret-key": "wrong" })]);
    expect(answers.map((answer) => answer.status)).toEqual([401, 401]);
  });

  it("names what is wrong in a model", async () => {
    const answer = await send({ ...MODEL, version: 2 });
    expect(answer.status).toBe(422);
    expect(await answer.json()).toEqual({ code: "invalid_model", problem: "version: only version 1 is known" });
    expect((await send("{not json")).status).toBe(400);
  });

  it("takes a model of up to 2 MB, and no more", async () => {
    const paragraphs = Array.from({ length: 150 }, () => "x".repeat(4_000));
    const big = {
      ...MODEL,
      rows: [{ widgets: [{ ...MODEL.rows[0]!.widgets[0]!, body: { kind: "text", paragraphs } }] }],
    };
    expect(JSON.stringify(big).length).toBeGreaterThan(500_000);
    expect((await send(big)).status).toBe(200);
    const tooBig = { ...big, notes: ["y".repeat(2 * 1024 * 1024)] };
    const answer = await send(tooBig);
    expect(answer.status).toBe(413);
    expect(await answer.json()).toMatchObject({ code: "too_large" });
  }, 60_000);
});
