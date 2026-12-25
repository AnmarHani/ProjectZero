// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { isBusy, whenFree } from "./busy";

const busy = { response: { status: 429 } };

test("it asks again while the server is busy", async () => {
  const answers = [busy, busy];
  const waits: number[] = [];
  const ask = async () => {
    const refused = answers.pop();
    if (refused) throw refused;
    return "ready";
  };
  const seconds = () => waits.push(1) / 1000;
  assert.equal(await whenFree(ask, seconds), "ready");
  assert.equal(waits.length, 2);
});

test("any other failure is told at once", async () => {
  for (const failure of [{ response: { status: 503 } }, new Error("Network Error"), undefined]) {
    let asked = 0;
    const ask = async () => {
      asked += 1;
      throw failure;
    };
    // oxlint-disable-next-line no-await-in-loop
    await assert.rejects(
      whenFree(ask, () => 0),
      (error) => error === failure
    );
    assert.equal(asked, 1);
    assert.equal(isBusy(failure), false);
  }
});
