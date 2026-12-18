// SPDX-License-Identifier: AGPL-3.0-only

// pnpm --filter=@plane/i18n exec tsx --test ../../apps/web/orgdesk/ai/test-meaning.test.ts

import assert from "node:assert/strict";
import { test } from "node:test";
import type { TAiReport } from "@/orgdesk/services/ai-settings.service";
import { whatItMeans } from "./test-meaning";

const t = (key: string, values: Record<string, number>) => `${key.split(".").pop()} ${JSON.stringify(values)}`;
const NOTHING = { band: "unknown", plan_seconds: null, context_tokens: null, lines: null, slots: null };
const said = (report: Partial<TAiReport>) => whatItMeans({ ...NOTHING, ...report } as TAiReport, t);

test("a server that did not answer is told nothing about", () => {
  assert.deepEqual(said({}), []);
});

test("a plan in seconds, in minutes, and on a slow server", () => {
  assert.deepEqual(said({ band: "fast", plan_seconds: 16 }), ['plan_seconds {"seconds":16}']);
  assert.deepEqual(said({ band: "usable", plan_seconds: 152 }), ['plan_minutes {"minutes":3}']);
  assert.deepEqual(said({ band: "slow", plan_seconds: 40 }), ['plan_slow {"minutes":1}']);
});

test("what the server says of itself, only when it says it", () => {
  assert.deepEqual(said({ context_tokens: 4096, lines: 20, slots: 4 }), [
    'reading {"tokens":4096,"lines":20}',
    'people {"count":4}',
  ]);
  assert.deepEqual(said({ context_tokens: 4096, lines: null, slots: 0 }), []);
});
