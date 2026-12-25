// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { when } from "mobx";
import { assistantService } from "@/projectzero/services/assistant.service";
import type { CoreRootStore } from "@/store/root.store";
import type { TAction, TResult } from "./ask";
import { AssistantStore } from "./assistant.store";
import { rowsOf, setPlace, stepsOf, withResults } from "./confirm";
import { afterInterruption, recoverConfirmation, runMarker } from "./recovery";
import { affectedLists, refreshRun } from "./refresh-run";

const action = (n: number, kind = "item.create", project = "old"): TAction => ({
  n,
  signed: `signed-${n}`,
  kind,
  checked: true,
  can_run: true,
  why_not: null,
  fields: { title: "Task", ...(kind === "item.create" ? { project_id: project } : {}) },
  thing: null,
  before: {},
  from: null,
  readers: kind.startsWith("item.") ? { project_id: project, members: 5 } : null,
  marks: [],
  needs: [],
  after: [],
});
const result = (n: number, state: TResult["state"] = "done"): TResult => ({
  n,
  state,
  code: null,
  message: "",
  fields: [],
  thing: null,
  now: {},
});

test("recovery waits for this plan and only returns submitted actions that were committed", async () => {
  const replies = [
    { id: "older", results: [result(1), result(3)] },
    { id: "plan", results: [] },
    { id: "plan", results: [result(1), result(2)] },
    { id: "plan", results: [result(1), result(2), result(3)] },
  ];
  let reads = 0;
  const found = await recoverConfirmation(
    "plan",
    [1, 3],
    async () => replies[reads++],
    new AbortController().signal,
    [0, 0, 0, 0, 0]
  );
  assert.equal(reads, 4);
  assert.deepEqual(found, [result(1), result(3)]);
});

test("a connection failure leaves missing actions unconfirmed and retries only them with the original signatures", async () => {
  let reads = 0;
  const found = await recoverConfirmation(
    "plan",
    [1, 2],
    async () => {
      if (reads++) throw new Error("offline");
      return { id: "plan", results: [result(1)] };
    },
    new AbortController().signal,
    [0, 0]
  );
  assert.ok(found);
  const recovered = afterInterruption([1, 2], found, "Missing reply");
  assert.deepEqual(
    recovered.map(({ state }) => state),
    ["done", "unconfirmed"]
  );
  const rows = rowsOf([action(1), action(2), { ...action(3), checked: false }]);
  assert.deepEqual(stepsOf(withResults(rows, recovered)), [{ signed: "signed-2", fields: {}, anyway: false }]);
});

test("aborting a read discards the response and stops further attempts", async () => {
  const controller = new AbortController();
  let reads = 0;
  const found = await recoverConfirmation(
    "plan",
    [1],
    async () => {
      reads++;
      controller.abort();
      return { id: "plan", results: [result(1)] };
    },
    controller.signal,
    [0, 0]
  );
  assert.equal(found, undefined);
  assert.equal(reads, 1);
});

test("another completion for the same plan can be offered without repeating results already shown", () => {
  const first = runMarker({ id: "plan", results: [result(2), result(1), result(3, "unconfirmed")] });
  assert.equal(first, runMarker({ id: "plan", results: [result(1), result(2)] }));
  assert.notEqual(first, runMarker({ id: "plan", results: [result(1), result(2), result(3)] }));
  assert.notEqual(first, runMarker({ id: "another", results: [result(1), result(2)] }));
});

test("opening the panel offers unseen results and switching accounts cancels any pending offer", async (context) => {
  const run = { id: "last", at: "2026-12-20T10:42:00Z", results: [result(1)] };
  const user = { data: { id: "self" } };
  const store = new AssistantStore({ user } as unknown as CoreRootStore);
  let pending: AbortSignal | undefined;
  context.mock.method(assistantService, "meta", async () => null);
  context.mock.method(assistantService, "latest", async (signal: AbortSignal) => {
    pending = signal;
    return run;
  });
  store.belongsTo("self");
  store.show();
  await Promise.resolve();
  assert.equal(store.latestFor("self"), run);
  assert.equal(store.latestFor("other"), null);
  store.markShown(run);
  store.close();
  store.show();
  await Promise.resolve();
  assert.equal(store.latestFor("self"), null);
  run.results.push(result(2));
  store.show();
  user.data.id = "other";
  store.belongsTo("other");
  await Promise.resolve();
  assert.equal(pending?.aborted, true);
  assert.equal(store.latestFor("other"), null);
});

test("the button in the bar can open the panel before the rest of the assistant is loaded", async (context) => {
  const run = { id: "last", at: "2026-12-20T10:42:00Z", results: [result(1)] };
  const store = new AssistantStore({ user: { data: { id: "self" } } } as unknown as CoreRootStore);
  context.mock.method(assistantService, "meta", async () => null);
  context.mock.method(assistantService, "latest", async () => run);
  store.show();
  store.belongsTo("self");
  await Promise.resolve();
  assert.equal(store.open, true);
  assert.equal(store.latestFor("self"), run);
});

test("list refresh follows corrected destinations, excludes failures", () => {
  const rows = [
    ...setPlace(rowsOf([action(1)]), null),
    ...setPlace(rowsOf([action(2, "personal.create")]), "new"),
    ...rowsOf([action(3, "request.approve"), action(4), action(5, "item.update", "new")]),
  ];
  assert.deepEqual(affectedLists([result(1), result(2), result(3), result(4, "failed"), result(5)], rows), {
    projects: new Set(["new"]),
    personal: true,
  });
  assert.deepEqual(affectedLists([result(1, "unconfirmed"), result(2), result(3, "failed")], rows), {
    projects: new Set(["new"]),
    personal: false,
  });
});

test("refresh only replaces a visible list for a changed project and the same signed-in person", () => {
  const calls: string[][] = [];
  const fetch = async (...args: string[]) => {
    calls.push(args);
  };
  const root = {
    user: { data: { id: "self" } },
    router: { workspaceSlug: "home", projectId: "here" },
    projectRoot: { project: { fetchProjectDetails: fetch } },
    issue: { projectIssues: { fetchIssuesWithExistingPagination: fetch } },
  } as unknown as CoreRootStore;
  const rows = rowsOf([action(1), action(2, "item.create", "here")]);
  refreshRun(root, "prior", [result(2)], rows);
  assert.deepEqual(calls, []);
  refreshRun(root, "self", [result(1)], rows);
  assert.deepEqual(calls, [["home", "old"]]);
  refreshRun(root, "self", [result(2)], rows);
  assert.deepEqual(calls.slice(1), [
    ["home", "here"],
    ["home", "here", "mutation"],
  ]);
});

test("a refusal restores the raw task reply without adding another instruction on retry", async (context) => {
  const original = Object.getOwnPropertyDescriptor(globalThis, "document");
  Object.defineProperty(globalThis, "document", { configurable: true, value: { querySelectorAll: () => [] } });
  context.after(() => {
    if (original) Object.defineProperty(globalThis, "document", original);
    else Reflect.deleteProperty(globalThis, "document");
  });
  const root = { router: { query: {} }, issue: { issueDetail: {} } } as unknown as CoreRootStore;
  const sent: string[] = [];
  context.mock.method(globalThis, "fetch", async (_url: string, options: RequestInit) => {
    sent.push(JSON.parse(String(options.body)).text);
    return Response.json({ code: "rate_limited", message: "Try later" }, { status: 429 });
  });
  const store = new AssistantStore(root);
  const send = async (instruction: string, reply: string) => {
    store.ask(instruction, "do", reply);
    await when(() => !store.isBusy, { timeout: 1000 });
    assert.equal(store.refusal, "Try later");
    assert.equal(store.messages.length, 0);
    assert.equal(store.draft, reply);
  };
  await send("Create a task called Update", "Update");
  await send("Create a task called " + store.draft, store.draft);
  await send("إنشاء مهمة باسم المبيعات", "المبيعات");
  assert.deepEqual(sent, ["Create a task called Update", "Create a task called Update", "إنشاء مهمة باسم المبيعات"]);
});

test("a posted summary refreshes only the work item currently open", () => {
  const calls: string[][] = [];
  const root = {
    user: { data: { id: "self" } },
    router: { workspaceSlug: "home", query: { workItem: "ORC-1" } },
    projectRoot: { project: { fetchProjectDetails: async () => null } },
    issue: {
      issueDetail: {
        issue: { getIssueIdByIdentifier: () => "open" },
        comment: { fetchComments: async (...args: string[]) => calls.push(args) },
      },
    },
  } as unknown as CoreRootStore;
  const comment = (n: number, id: string): TAction => ({
    ...action(n, "item.comment", "orchard"),
    thing: { id, title: "Work", kind: "item", project_id: "orchard" },
    fields: { item_id: id, text: "Summary" },
  });
  const rows = rowsOf([comment(1, "open"), comment(2, "elsewhere")]);
  refreshRun(root, "self", [result(1, "failed"), result(2)], rows);
  assert.deepEqual(calls, []);
  refreshRun(root, "self", [result(1)], rows);
  assert.deepEqual(calls, [["home", "orchard", "open", "mutate"]]);
});
