// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import type { TSticky } from "@plane/types";
import { StickyKeeper } from "./keeper";

const kept = new Map<string, string>();
const storage = new Proxy(
  {
    getItem: (name: string) => kept.get(name) ?? null,
    setItem: (name: string, value: string) => void kept.set(name, value),
    removeItem: (name: string) => void kept.delete(name),
  },
  {
    ownKeys: () => [...kept.keys()],
    getOwnPropertyDescriptor: (_, name) => ({ value: kept.get(String(name)), enumerable: true, configurable: true }),
  }
);
Object.assign(globalThis, { sessionStorage: storage, BroadcastChannel: undefined });

const OLD = "<p>old</p>";
const NEW = "<p>new</p>";
const PIN = { x: 0, y: 0, width: 200, height: 200, order: 1, folded: false };
const sticky = (values: Partial<TSticky> = {}): TSticky => ({
  id: "a",
  description_html: OLD,
  updated_at: "1",
  logo_props: undefined,
  sort_order: 1,
  workspace: "w",
  ...values,
});
const refused = () => Promise.reject(new Error("refused"));

let stickies: Record<string, TSticky>;
let returned: string[];
let keeper: StickyKeeper;
beforeEach(() => {
  kept.clear();
  stickies = {};
  returned = [];
  keeper = new StickyKeeper({
    stickies: () => stickies,
    person: () => "me",
    onUnpinned: ({ id }) => returned.push(id),
    onDeleted: () => undefined,
  });
  keeper.take(sticky(), performance.now());
});

test("what is typed is kept until it is saved", async () => {
  keeper.type("a", NEW);
  assert.deepEqual(keeper.texts(), [["a", NEW]]);
  await assert.rejects(keeper.save("a", { description_html: NEW }, refused));
  assert.deepEqual(keeper.texts(), [["a", NEW]]);
  assert.equal(stickies.a.description_html, NEW);
  await keeper.save("a", { description_html: NEW }, async () => ({ updated_at: "2" }));
  assert.deepEqual(keeper.texts(), []);
});

test("an answer from before the change does not replace it", async () => {
  const asked = performance.now();
  keeper.type("a", NEW);
  keeper.take(sticky({ updated_at: "9" }), performance.now());
  await keeper.save("a", { description_html: NEW }, async () => ({ updated_at: "2" }));
  keeper.take(sticky({ updated_at: "9" }), asked);
  assert.equal(stickies.a.description_html, NEW);
  keeper.take(sticky({ updated_at: "9", description_html: "<p>elsewhere</p>" }), performance.now());
  assert.equal(stickies.a.description_html, "<p>elsewhere</p>");
});

test("a text that the server has already is not sent again", async () => {
  let sent = 0;
  const send = async () => {
    sent += 1;
    return { updated_at: "2" };
  };
  keeper.type("a", NEW);
  await Promise.all([
    keeper.save("a", { description_html: NEW }, send),
    keeper.save("a", { description_html: NEW }, send),
  ]);
  assert.equal(sent, 1);
  assert.equal(stickies.a.updated_at, "2");
  assert.deepEqual(keeper.texts(), []);
});

test("after a reload, a text that was not saved is shown again", () => {
  keeper.type("a", NEW);
  stickies = {};
  keeper.forget();
  keeper.take(sticky(), performance.now());
  assert.equal(stickies.a.description_html, NEW);
});

test("what is typed while a text is being saved stays", async () => {
  keeper.type("a", NEW);
  const saving = keeper.save("a", { description_html: NEW }, async () => ({ updated_at: "2" }));
  keeper.type("a", "<p>newer</p>");
  await saving;
  keeper.take(sticky({ description_html: NEW, updated_at: "2" }), performance.now());
  assert.equal(stickies.a.description_html, "<p>newer</p>");
  assert.deepEqual(keeper.texts(), [["a", "<p>newer</p>"]]);
});

test("a refused place goes back, and the last one of several is what counts", async () => {
  keeper.set("a", { pin: PIN });
  await assert.rejects(keeper.save("a", { pin: PIN }, refused));
  assert.equal(stickies.a.pin, undefined);
  assert.deepEqual(returned, ["a"]);

  keeper.set("a", { pin: PIN });
  const first = keeper.save("a", { pin: PIN }, refused);
  const moved = { ...PIN, x: 1 };
  keeper.set("a", { pin: moved });
  const second = keeper.save("a", { pin: moved }, async () => ({ updated_at: "1" }));
  await assert.rejects(first);
  await second;
  assert.deepEqual(stickies.a.pin, moved);
});

test("changes to one sticky are sent in order", async () => {
  const sent: string[] = [];
  const send = (name: string, wait: number) => async () => {
    await new Promise((resolve) => setTimeout(resolve, wait));
    sent.push(name);
    return {};
  };
  await Promise.all([
    keeper.save("a", { description_html: "<p>1</p>" }, send("first", 20)),
    keeper.save("a", { description_html: "<p>2</p>" }, send("second", 0)),
  ]);
  assert.deepEqual(sent, ["first", "second"]);
});
