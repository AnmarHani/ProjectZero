// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { mock, test } from "node:test";
import type { TItemValues } from "./types";
import { FieldValuesStore } from "./values.store";

const soon = () => new Promise((resolve) => setTimeout(resolve, 70));

const setUp = (save: (changes: TItemValues) => Promise<TItemValues> = async (changes) => changes) => {
  const readValues = mock.fn(async (ids: string[]) =>
    Object.fromEntries(ids.filter((id) => id !== "closed").map((id) => [id, { a: `old ${id}` }]))
  );
  const saveValues = mock.fn((_itemId: string, changes: TItemValues) => save(changes));
  return { store: new FieldValuesStore({ readValues, saveValues }), readValues, saveValues };
};

test("what the rows of a screen want is loaded together, and only that", async () => {
  const { store, readValues } = setUp();
  for (let row = 0; row < 250; row++) store.want(`i${row}`);
  store.want("i0");
  store.want("closed");
  assert.equal(store.valuesOf("i0"), undefined);
  await soon();
  assert.deepEqual(
    readValues.mock.calls.map(({ arguments: [ids] }) => ids.length),
    [200, 51]
  );
  assert.deepEqual(store.valuesOf("i0"), { a: "old i0" });
  assert.deepEqual(store.valuesOf("closed"), {});
  assert.equal(store.valuesOf("i999"), undefined);

  store.want("i0");
  await soon();
  assert.equal(readValues.mock.callCount(), 2);
  store.forget("i0");
  store.want("i0");
  await soon();
  assert.deepEqual(readValues.mock.calls[2].arguments, [["i0"]]);
});

test("a change is shown at once, and the answer of the server is the truth", async () => {
  const { store } = setUp(async () => ({ a: "10.50", b: 1 }));
  store.want("i");
  await soon();
  const saving = store.save("i", { a: "10.5" });
  assert.deepEqual(store.valuesOf("i"), { a: "10.5" });
  assert.deepEqual(await saving, {});
  assert.deepEqual(store.valuesOf("i"), { a: "10.50", b: 1 });
});

test("a change that is refused puts the old value back and says why", async () => {
  const refusal = { code: "invalid_answers", message: "", details: { fields: { a: "required" } } };
  const { store } = setUp(() => Promise.reject(refusal));
  store.want("i");
  await soon();
  assert.deepEqual(await store.save("i", { a: null }), { a: "required" });
  assert.deepEqual(store.valuesOf("i"), { a: "old i" });

  const offline = setUp(() => Promise.reject({ code: "network", message: "", details: {} })).store;
  assert.deepEqual(await offline.save("i", { a: "x", b: "y" }), { a: "not_saved", b: "not_saved" });
});

test("two quick changes are saved one after the other and neither is lost on the way", async () => {
  const kept: TItemValues = {};
  const { store, saveValues } = setUp(async (changes) => ({ ...Object.assign(kept, changes) }));
  const first = store.save("i", { a: 1 });
  const second = store.save("i", { b: 2 });
  await first;
  assert.deepEqual(store.valuesOf("i"), { a: 1, b: 2 });
  await second;
  assert.deepEqual(store.valuesOf("i"), { a: 1, b: 2 });
  assert.equal(saveValues.mock.callCount(), 2);
});

test("values that could not be loaded can be asked for again", async () => {
  const { store, readValues } = setUp();
  readValues.mock.mockImplementationOnce(() => Promise.reject(new Error("offline")));
  store.want("i");
  await soon();
  assert.equal(store.couldNotLoad("i"), true);
  store.want("i");
  await soon();
  assert.equal(store.couldNotLoad("i"), false);
  assert.deepEqual(store.valuesOf("i"), { a: "old i" });
});

test("only accepted changes refresh a mounted view, once per save", async () => {
  const { store, saveValues } = setUp();
  const changes: string[][] = [];
  const unsubscribe = store.onSaved((ids) => changes.push(ids));
  await store.save("i", { a: 1, b: 2 });
  saveValues.mock.mockImplementationOnce(() => Promise.reject({ details: { fields: { a: "required" } } }));
  await store.save("i", { a: null });
  unsubscribe();
  await store.save("i", { b: 3 });
  assert.deepEqual(changes, [["a", "b"]]);
});

test("missing results are refreshed for errors and derived sort changes are reported", async () => {
  const failure = { error: "divide_by_zero", message: "Cannot divide by zero." };
  const saveValues = mock.fn(async () => ({ a: "0" }));
  const readValues = mock.fn(async () => ({ i: { a: "0", b: failure } }));
  const store = new FieldValuesStore({ readValues, saveValues });
  const changes: string[][] = [];
  store.onSaved((ids) => changes.push(ids));
  await store.save("i", { a: "0" }, ["b"]);
  assert.deepEqual(store.valuesOf("i"), { a: "0", b: failure });
  assert.deepEqual(changes, [["a", "b"]]);
  readValues.mock.mockImplementationOnce(() => Promise.reject(new Error("offline")));
  assert.deepEqual(await store.save("i", { a: "0" }, ["b"]), {});
  assert.deepEqual(store.valuesOf("i"), { a: "0" });
});

test("a successful calculation requires no second read", async () => {
  const { store, readValues } = setUp(async () => ({ a: "1", b: false }));
  await store.save("i", { a: "1" }, ["b"]);
  assert.equal(readValues.mock.callCount(), 0);
  assert.equal(store.valuesOf("i")?.b, false);
});
