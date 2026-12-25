// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { draftRequest, emptyBoard, saveDraft } from "./ai-draft";
import type { TDraft } from "./ai-draft";
import type { dashboardService } from "./dashboard.service";
import type { TCard } from "./types";

const draft: TDraft = {
  title: " مؤشرات العمل ",
  widgets: ["Open", "Completed", "By priority"].map((title) => ({
    title,
    kind: "number",
    spec: { source: "work_items", measures: [{ fn: "count" }] },
  })),
  warnings: [],
};
const unavailable = { code: "network", message: "", details: {} };

test("only the description and chosen identifiers travel to the builder", () => {
  assert.deepEqual(draftRequest("  Show progress  ", ""), { mode: "dashboard", prompt: "Show progress" });
  assert.deepEqual(draftRequest(" عدد الطلبات ", "department:support"), {
    mode: "dashboard",
    prompt: "عدد الطلبات",
    scope: { department_id: "support" },
  });
  assert.deepEqual(draftRequest("Done", "project:work", "current"), {
    mode: "widget",
    prompt: "Done",
    dashboard_id: "current",
    scope: { project_id: "work" },
  });
});

test("retry resumes a partially created dashboard without replacing or repeating a saved card", async () => {
  const cards: TCard[] = [];
  let creates = 0;
  const calls: string[] = [];
  const api: Pick<typeof dashboardService, "create" | "one" | "addCard"> = {
    create: async (name) => {
      assert.deepEqual(name, { ar: "مؤشرات العمل", en: "" });
      creates++;
      return { ...emptyBoard, id: "board" };
    },
    one: async (id) => ({ ...emptyBoard, id, cards: [...cards] }),
    addCard: async (id, card) => {
      assert.equal(id, "board");
      calls.push(card.title);
      if (calls.length === 2) throw unavailable;
      const next = { ...card, id: String(cards.length), version: 1 };
      cards.push(next);
      return next;
    },
  };
  const stopped = await saveDraft(api, draft, "ar");
  assert.equal(stopped.error, unavailable);
  assert.equal(stopped.saved, 1);
  const done = await saveDraft(api, draft, "ar", undefined, stopped);
  assert.equal(done.error, undefined);
  assert.equal(creates, 1);
  assert.deepEqual(calls, ["Open", "Completed", "Completed", "By priority"]);
  assert.deepEqual(
    cards.map((c) => c.layout.x),
    [0, 3, 6]
  );
});

test("an existing dashboard survives a lost reply, even with an identical widget already on it", async () => {
  const first: TCard = { ...draft.widgets[0], id: "old", version: 1, layout: { x: 0, y: 0, w: 4, h: 2 } };
  const original = { ...emptyBoard, id: "existing", cards: [first] };
  const current = { ...original, cards: [...original.cards] };
  const one = { ...draft, widgets: [draft.widgets[0]] };
  let adds = 0;
  const api: Pick<typeof dashboardService, "create" | "one" | "addCard"> = {
    create: async () => assert.fail("cannot create during append"),
    one: async () => current,
    addCard: async (id, card) => {
      adds++;
      assert.equal(id, original.id);
      current.cards.push({ ...card, id: "new", version: 1 });
      throw unavailable;
    },
  };
  const interrupted = await saveDraft(api, one, "en", original);
  assert.equal(interrupted.error, unavailable);
  assert.equal(original.cards.length, 1);
  const done = await saveDraft(api, one, "en", original, interrupted);
  assert.deepEqual(
    done.board.cards.map((c) => c.id),
    ["old", "new"]
  );
  assert.equal(done.saved, 1);
  assert.equal(adds, 1);
});

test("a lost creation reply stops before any card is posted", async () => {
  await assert.rejects(
    saveDraft(
      {
        create: async () => {
          throw unavailable;
        },
        one: async () => assert.fail(),
        addCard: async () => assert.fail(),
      },
      draft,
      "ar"
    ),
    unavailable
  );
});

test("leaving the dashboard or switching users stops any further card writes", async () => {
  const controller = new AbortController();
  let writes = 0;
  const api: Pick<typeof dashboardService, "create" | "one" | "addCard"> = {
    create: async () => ({ ...emptyBoard, id: "board" }),
    one: async () => assert.fail(),
    addCard: async (_, card) => {
      writes++;
      controller.abort();
      return { ...card, id: "first", version: 1 };
    },
  };
  await assert.rejects(saveDraft(api, draft, "en", undefined, undefined, controller.signal), { name: "AbortError" });
  assert.equal(writes, 1);
});
