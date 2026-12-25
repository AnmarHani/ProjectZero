// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { mock, test } from "node:test";
import { sampleOf } from "./tests/sample";
import { isToken, send } from "./send";
import type { TSaid } from "./send";

const server = "https://pz.example.com";
const TOKEN = "pz_secret";
const answers = (response: Response | Error) =>
  mock.method(globalThis, "fetch", () =>
    response instanceof Error ? Promise.reject(response) : Promise.resolve(response)
  );
type TSent = { arguments: [string, RequestInit] };

test("a call goes only to this server, without cookies, and the token only into its header", async () => {
  const fetched = answers(new Response('{"id":1}', { status: 201, headers: { "Content-Type": "application/json" } }));
  const call = { operation: sampleOf("post_work_items"), typed: { project_id: "1" }, body: { name: "A" }, server };
  const said = (await send(call, TOKEN, {})) as TSaid;
  const [address, options] = (fetched.mock.calls[0] as unknown as TSent).arguments;
  assert.equal(address, "https://pz.example.com/api/v1/projects/1/work-items");
  assert.deepEqual([options.credentials, options.redirect, options.cache], ["omit", "manual", "no-store"]);
  assert.equal(new Headers(options.headers).get("Authorization"), `Bearer ${TOKEN}`);
  assert.ok(!`${address}${String(options.body)}`.includes(TOKEN));
  assert.deepEqual([said.status, said.isOk, said.text, said.name], [201, true, '{\n  "id": 1\n}', "answer.json"]);
});

test("a file keeps its name and is not shown as text", async () => {
  answers(
    new Response("%PDF", {
      headers: { "Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="report.pdf"' },
    })
  );
  const said = (await send({ operation: sampleOf("get_projects"), typed: {}, server }, TOKEN, {})) as TSaid;
  assert.deepEqual([said.name, said.text], ["report.pdf", undefined]);
});

test("a form takes the files, and what fails says nothing of the token", async () => {
  const fetched = answers(new TypeError(`Bearer ${TOKEN} is an invalid header value.`));
  const file = new File(["a,b"], "tasks.csv");
  const call = { operation: sampleOf("post_import"), typed: { file: "tasks.csv" }, server };
  assert.equal(await send(call, TOKEN, { file }), "unreachable");
  const [, { body }] = (fetched.mock.calls[0] as unknown as TSent).arguments;
  assert.equal(((body as FormData).get("file") as File).name, "tasks.csv");
});

test("only what looks like a token is sent", () => {
  assert.deepEqual(["pz_a-B_1", "pz_", "Bearer pz_a", "pz_a\nb", "pz_أ"].map(isToken), [
    true,
    false,
    false,
    false,
    false,
  ]);
});
