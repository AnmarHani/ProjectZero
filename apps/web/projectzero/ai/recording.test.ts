// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { mock, test } from "node:test";
import type { TDictation } from "./dictation";
import { createRecording, LONGEST_SECONDS, wavOf } from "./recording";

const settled = () => new Promise((resolve) => setImmediate(resolve));

function microphone() {
  const seen = { finished: 0, closed: 0 };
  return {
    seen,
    open: () =>
      Promise.resolve({
        finish: () => {
          seen.finished++;
          return Promise.resolve(new Blob(["sound"]));
        },
        close: () => void seen.closed++,
      }),
  };
}

test("a recording is a WAV file with one channel", async () => {
  const file = new DataView(await wavOf(new Float32Array([0, 1, -1, 2])).arrayBuffer());
  const word = (at: number) => String.fromCharCode(...[0, 1, 2, 3].map((index) => file.getUint8(at + index)));
  assert.deepEqual([word(0), word(8), word(36)], ["RIFF", "WAVE", "data"]);
  assert.deepEqual([file.byteLength, file.getUint32(24, true), file.getUint32(40, true)], [52, 16_000, 8]);
  assert.deepEqual(
    [0, 1, 2, 3].map((index) => file.getInt16(44 + index * 2, true)),
    [0, 32_767, -32_767, 32_767]
  );
});

test("the words of the server arrive after stopping, and the microphone is let go", async () => {
  const events: TDictation[] = [];
  const { open, seen } = microphone();
  const session = createRecording(
    open,
    () => Promise.resolve("راجع الخطة"),
    (event) => events.push(event)
  );
  await session.start();
  session.stop();
  session.stop();
  await settled();
  assert.deepEqual(events, [
    { state: "starting" },
    { state: "listening" },
    { state: "finishing" },
    { state: "added", text: "راجع الخطة" },
  ]);
  assert.deepEqual(seen, { finished: 1, closed: 1 });
});

test("cancelling throws the recording away, also while the microphone is still being asked for", async () => {
  const events: TDictation[] = [];
  const sent: AbortSignal[] = [];
  const never = (_: Blob, signal: AbortSignal) => {
    sent.push(signal);
    return new Promise<string>(() => {});
  };
  const { open, seen } = microphone();
  const early = createRecording(open, never, (event) => events.push(event));
  const starting = early.start();
  early.cancel();
  await starting;
  assert.deepEqual([events, seen.closed], [[{ state: "starting" }], 1]);

  const late = createRecording(open, never, (event) => events.push(event));
  await late.start();
  late.stop();
  await settled();
  late.cancel();
  assert.equal(sent[0].aborted, true);
  assert.equal(events.at(-1)?.state, "finishing");
});

test("a refusal is told in the words of the server, and a browser's error in ours", async () => {
  const said = async (open: Parameters<typeof createRecording>[0], problem?: unknown) => {
    const events: TDictation[] = [];
    // oxlint-disable-next-line prefer-promise-reject-errors -- our services throw plain objects.
    const session = createRecording(
      open,
      () => Promise.reject(problem),
      (event) => events.push(event)
    );
    await session.start();
    session.stop();
    await settled();
    return events.at(-1);
  };
  const { open } = microphone();
  assert.deepEqual(await said(open, { code: "speech_off", message: "No server" }), {
    state: "refused",
    text: "No server",
  });
  assert.deepEqual(await said(open, new Error("decode")), { state: "failed" });
  const named = (name: string) => said(() => Promise.reject(Object.assign(new Error("no"), { name })));
  assert.deepEqual(await named("NotAllowedError"), { state: "permission" });
  assert.deepEqual(await named("NotFoundError"), { state: "microphone" });
});

test("a recording ends by itself after two minutes", async () => {
  mock.timers.enable({ apis: ["setTimeout"] });
  const events: TDictation[] = [];
  const session = createRecording(
    microphone().open,
    () => Promise.resolve("Done"),
    (event) => events.push(event)
  );
  await session.start();
  mock.timers.tick(LONGEST_SECONDS * 1000);
  mock.timers.reset();
  await settled();
  assert.deepEqual(events.at(-1), { state: "added", text: "Done" });
});
