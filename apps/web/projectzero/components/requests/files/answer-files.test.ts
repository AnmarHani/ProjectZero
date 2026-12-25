// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { choose, forget } from "@/projectzero/fields/uploads";
import { changeFiles, filesIn, forServer, isLost } from "./answer-files";

const sent = { id: "f1", name: "quote.pdf", size: 10 };
const file = (name: string) => new File(["abc"], name);

test("the server gets IDs, and no file that it does not have yet", () => {
  const fresh = choose(file("photo.jpg"));
  const answers = {
    several: [sent, fresh],
    one: fresh,
    team: { id: "d1", name: "Finance" },
    people: ["u1", "u2"],
    note: "Text",
    empty: null,
  };
  assert.deepEqual(forServer(answers), {
    several: ["f1"],
    one: null,
    team: "d1",
    people: ["u1", "u2"],
    note: "Text",
    empty: null,
  });
  assert.deepEqual(filesIn(answers), [sent, fresh, fresh]);
});

test("a sent file takes the place of the chosen one", () => {
  const fresh = choose(file("photo.jpg"));
  const answers = changeFiles({ several: [fresh, sent], one: fresh }, (each) =>
    each.id === fresh.id ? { ...sent, id: "f2" } : each
  );
  assert.deepEqual(forServer(answers), { several: ["f2", "f1"], one: "f2" });
});

test("a chosen file that the page forgot is lost", () => {
  const fresh = choose(file("photo.jpg"));
  assert.equal(isLost(fresh), false);
  forget(fresh);
  assert.equal(isLost(fresh), true);
  assert.equal(isLost(sent), false);
});
