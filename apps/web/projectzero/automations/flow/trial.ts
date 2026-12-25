// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { isOpen, type Kind, type Run, type Step } from "../model";
import { automation, type Trial } from "../service";
import { before, inOrder, valueOf } from "./graph";
import type { FlowStore } from "./store";

const WAIT = 700;
/** A test that waits for a person or a date is shown as it stands. */
const PATIENCE = 60_000;

export const asked = (step: Step, kind: Kind | undefined) =>
  (kind?.about === "input" ? (valueOf(step, { key: "inputs", default: null }) ?? []) : []) as {
    key: string;
    label: string;
    type: string;
    required: boolean;
  }[];

/** The triggers that lead to a step, or all of them. */
export function triggersFor({ graph, kinds }: FlowStore, id?: string) {
  const triggers = inOrder(graph, kinds).filter(({ kind, off }) => !off && kinds.get(kind)?.trigger);
  if (!id) return triggers;
  const earlier = before(graph, id);
  return triggers.filter((step) => step.id === id || earlier.has(step.id));
}

/** Whether a test can begin without asking the person anything. */
export function readyTrial(store: FlowStore, id?: string): Omit<Trial, "until"> | null {
  const triggers = triggersFor(store, id);
  const { trial } = store;
  if (trial?.preview && triggers.some((step) => step.id === trial.trigger)) return trial;
  const [first] = triggers;
  const kind = first && store.kinds.get(first.kind);
  if (triggers.length !== 1 || !kind) return null;
  const isAsking = kind.about === "input" ? asked(first, kind).length > 0 : !!kind.about;
  return isAsking ? null : { trigger: first.id, preview: true };
}

/** Starts a test. One of a step is given back once it ended or waits. The canvas follows one of everything by itself. */
export async function tryOut(store: FlowStore, trial: Trial, started: () => void): Promise<Run> {
  const { until, ...kept } = trial;
  store.set({ trial: kept });
  const { id } = await store.withSaved((updated_at) => automation.test(store.flow.id, trial, updated_at));
  started();
  const end = Date.now() + PATIENCE;
  for (;;) {
    // oxlint-disable-next-line no-await-in-loop -- one look after the other
    const run = await automation.run(id);
    // Without a step it still stands in line.
    const isAtRest = !isOpen(run) || (run.status === "waiting" && run.steps.length > 0);
    if (!until || isAtRest || Date.now() > end) return run;
    // oxlint-disable-next-line no-await-in-loop
    await new Promise((done) => setTimeout(done, WAIT));
  }
}
