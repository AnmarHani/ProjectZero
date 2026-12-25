/** SPDX-License-Identifier: AGPL-3.0-only */

import { createServer } from "node:http";
import type { IncomingMessage, Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { addressOf, http, HttpError, isHttpError } from "./http";

describe("addressOf", () => {
  it.each([
    ["/api/a/", {}, "https://h/api/a/"],
    ["https://other/x", {}, "https://other/x"],
    ["/a/", { q: "x y", none: undefined, empty: null, zero: 0, no: false }, "https://h/a/?q=x+y&zero=0&no=false"],
    ["/a/?b=1", { ids: ["1", "2"] }, "https://h/a/?b=1&ids%5B%5D=1&ids%5B%5D=2"],
    ["/a/#part", { d: new Date(0), o: { k: 1 } }, "https://h/a/?d=1970-01-01T00%3A00%3A00.000Z&o%5Bk%5D=1"],
  ])("%s with %j", (url, params, expected) => {
    expect(addressOf({ baseURL: "https://h/", url, params })).toBe(expected);
  });
});

describe("http", () => {
  let server: Server;
  let baseURL: string;
  let seen: { method?: string; headers: IncomingMessage["headers"]; body: string };

  beforeAll(async () => {
    server = createServer((request, response) => {
      const parts: Buffer[] = [];
      request.on("data", (part: Buffer) => parts.push(part));
      request.on("end", () => {
        seen = { method: request.method, headers: request.headers, body: Buffer.concat(parts).toString() };
        const path = request.url ?? "";
        if (path === "/slow") return;
        if (path === "/moved") {
          response.writeHead(302, { Location: "https://files/x" }).end();
          return;
        }
        if (path === "/empty") {
          response.writeHead(204).end();
          return;
        }
        if (path === "/words") {
          response.end("not json");
          return;
        }
        if (path === "/bytes") {
          response.end(Buffer.from([0, 255, 7]));
          return;
        }
        const status = Number(path.slice(1)) || 200;
        response.writeHead(status, { "Content-Type": "application/json", "X-Name": "V" }).end('{"code":"c"}');
      });
    });
    await new Promise<void>((done) => {
      server.listen(0, "127.0.0.1", done);
    });
    baseURL = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  });
  afterAll(() => {
    server.closeAllConnections();
    server.close();
  });

  const failed = (config: Parameters<typeof http>[0]) =>
    http({ baseURL, ...config }).then(
      () => undefined,
      (error: unknown) => error as HttpError
    );

  it("sends JSON and reads JSON, headers in small letters", async () => {
    const answer = await http({ baseURL, url: "/", method: "post", data: { a: 1 }, headers: { Cookie: "s=1" } });
    expect(answer).toMatchObject({ status: 200, data: { code: "c" }, headers: { "x-name": "V" } });
    expect(seen).toMatchObject({ method: "POST", body: '{"a":1}', headers: { cookie: "s=1" } });
    expect(seen.headers["content-type"]).toBe("application/json");
    expect(seen.headers.accept).toContain("application/json");
  });

  it("lets the boundary of a form be written, even when the caller names a type", async () => {
    const data = new FormData();
    data.set("file", new Blob(["x"]), "a.txt");
    await http({ baseURL, url: "/", method: "post", data, headers: { "Content-Type": "multipart/form-data" } });
    expect(seen.headers["content-type"]).toMatch(/^multipart\/form-data; boundary=/);
  });

  it("sends no body and no type without data", async () => {
    await http({ baseURL, url: "/", method: "delete", headers: { "Content-Type": "application/json" } });
    expect(seen.body).toBe("");
    expect(seen.headers["content-type"]).toBeUndefined();
  });

  it("reads text, nothing and bytes", async () => {
    expect((await http({ baseURL, url: "/words" })).data).toBe("not json");
    expect((await http({ baseURL, url: "/empty" })).data).toBe("");
    const { data } = await http({ baseURL, url: "/bytes", responseType: "arraybuffer" });
    expect([...new Uint8Array(data)]).toEqual([0, 255, 7]);
    expect((await http({ baseURL, url: "/", responseType: "blob" })).data).toBeInstanceOf(Blob);
  });

  it.each([
    [404, "ERR_BAD_REQUEST"],
    [502, "ERR_BAD_RESPONSE"],
  ])("throws on %i with the answer in it", async (status, code) => {
    const error = await failed({ url: `/${status}` });
    expect(isHttpError(error)).toBe(true);
    expect(error).toMatchObject({ status, code, response: { status, data: { code: "c" } } });
  });

  it("accepts every answer when asked to", async () => {
    expect((await http({ baseURL, url: "/401", validateStatus: null })).status).toBe(401);
  });

  it("gives back a redirect instead of following it", async () => {
    const answer = await http({ baseURL, url: "/moved", maxRedirects: 0, validateStatus: (status) => status < 400 });
    expect(answer).toMatchObject({ status: 302, headers: { location: "https://files/x" } });
  });

  it("tells late, stopped and unreachable apart", async () => {
    expect(await failed({ url: "/slow", timeout: 30 })).toMatchObject({ code: "ECONNABORTED" });
    const stopped = new AbortController();
    setTimeout(() => stopped.abort(), 30);
    expect(await failed({ url: "/slow", signal: stopped.signal })).toMatchObject({ code: "ERR_CANCELED" });
    expect(await failed({ url: "/", signal: AbortSignal.abort() })).toMatchObject({ code: "ERR_CANCELED" });
    const nowhere = await failed({ baseURL: "http://127.0.0.1:1", url: "/" });
    expect(nowhere).toMatchObject({ code: "ERR_NETWORK", message: "Network Error" });
    expect(nowhere?.response).toBeUndefined();
  });
});
