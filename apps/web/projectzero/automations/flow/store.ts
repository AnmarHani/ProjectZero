// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { createContext, useContext } from "react";
import { findLast } from "lodash-es";
import { action, computed, makeObservable, observable, runInAction } from "mobx";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { type Catalogue, type Flow, type Graph, type Line, type Problem, type Run, type StepRun } from "../model";
import type { automation, Draft, Trial } from "../service";
import {
  addStep,
  changeParams,
  changeStep,
  freshId,
  isSameLine,
  openEnd,
  paste,
  pick,
  removeSteps,
  stepOf,
  type Kinds,
  type Spot,
} from "./graph";
import type { Outputs } from "./values";

export const SAVE_AFTER = 800;
const MOST_UNDONE = 100;
const COPIED = "pz-copied-steps";

/** `conflict`: somebody else saved the draft meanwhile, so nothing of ours is saved any more. */
export type Saved = "saved" | "unsaved" | "saving" | "failed" | "conflict";
/** Where the window with the steps stands on the screen, and where the chosen one goes. */
export type Adding = { spot: Spot; x: number; y: number; onlyTriggers?: boolean };
export type Tab = "settings" | "input" | "output";
type Api = Pick<typeof automation, "save" | "publish" | "setState" | "restore">;
type Sent = { name: string; description: string; graph: Graph };

export const isConflict = (error: unknown) => (error as TPzError | undefined)?.code === "changed_meanwhile";

const turnOf = (part: string): [string, number] => {
  const [loop, turn] = part.split(":");
  return [loop, Number(turn)];
};

/** One open automation: its draft with everything done to it, and what the screen shows of it. */
export class FlowStore {
  /** As the server last gave it. Its graph is not the draft. */
  flow: Flow;
  name: string;
  description: string;
  graph: Graph;
  kinds: Kinds = new Map();
  groups: Catalogue["groups"] = [];
  saved: Saved = "saved";
  /** Why the last attempt to save did not work. */
  failure = "";

  selected: string[] = [];
  line: Line | null = null;
  /** The step whose settings are open. */
  open: string | null = null;
  tab: Tab = "settings";
  adding: Adding | null = null;
  /** The setting that gets the focus next, by its key, or an empty text for the settings as a whole. */
  focusField: string | null = null;
  /** Missing settings are pointed out quietly until somebody wants to publish. */
  isStrict = false;
  asList = false;
  /** What screen readers are told. */
  said = "";

  run: Run | null = null;
  /** The turn that each "For each" shows, by its ID. */
  turns: Record<string, number> = {};
  /** The test or run that was looked at last. What its steps gave stands in for the values of the next one. */
  latest: Run | null = null;
  outputs: Outputs = new Map();
  /** What the last test began with, so that the next step is tested with the same. */
  trial: Omit<Trial, "until"> | null = null;

  private past: Graph[] = [];
  private future: Graph[] = [];
  /** Typing in one field is one step back. */
  private lastChange = "";
  private timer: ReturnType<typeof setTimeout> | null = null;
  private saving: Promise<void> | null = null;
  private seen: Graph[];

  constructor(
    flow: Flow,
    private api: Api
  ) {
    this.flow = flow;
    this.name = flow.name;
    this.description = flow.description;
    this.graph = flow.graph;
    this.seen = [flow.graph];
    makeObservable<this, "past" | "future">(this, {
      flow: observable.ref,
      name: observable,
      description: observable,
      graph: observable.ref,
      kinds: observable.ref,
      groups: observable.ref,
      saved: observable,
      failure: observable,
      selected: observable.ref,
      line: observable.ref,
      open: observable,
      tab: observable,
      adding: observable.ref,
      focusField: observable,
      isStrict: observable,
      asList: observable,
      said: observable,
      run: observable.ref,
      turns: observable.ref,
      latest: observable.ref,
      outputs: observable.ref,
      trial: observable.ref,
      past: observable.ref,
      future: observable.ref,
      canUndo: computed,
      canRedo: computed,
      isLocked: computed,
      shown: computed,
      isPublishable: computed,
      set: action,
      setCatalogue: action,
      change: action,
      undo: action,
      redo: action,
      setText: action,
      select: action,
      openStep: action,
      showRun: action,
      learn: action,
      leave: action,
    });
  }

  get canUndo() {
    return !this.isLocked && this.past.length > 0;
  }
  get canRedo() {
    return !this.isLocked && this.future.length > 0;
  }
  /** While a run is shown the canvas is a picture of what happened. */
  get isLocked() {
    return !!this.run || !this.flow.can_edit;
  }
  /** What the canvas draws: the run as it was, or the draft. */
  get shown(): Graph {
    return this.run?.graph ?? this.graph;
  }
  get isPublishable() {
    return this.flow.changed || !this.flow.published || this.saved !== "saved";
  }

  set(
    change: Partial<
      Pick<FlowStore, "adding" | "tab" | "focusField" | "isStrict" | "asList" | "said" | "turns" | "trial">
    >
  ) {
    Object.assign(this, change);
  }
  setCatalogue({ groups, steps }: Catalogue) {
    this.groups = groups;
    this.kinds = new Map(steps.map((kind) => [kind.kind, kind]));
  }

  // The draft.

  /** Changes with the same `about` right after each other are taken back together. */
  change(next: Graph, about = "") {
    if (this.isLocked || next === this.graph) return;
    if (!about || about !== this.lastChange) {
      this.past = [...this.past.slice(1 - MOST_UNDONE), this.graph];
    }
    this.future = [];
    this.lastChange = about;
    this.put(next);
  }
  undo() {
    if (!this.canUndo) return;
    this.future = [...this.future, this.graph];
    this.put(this.past.at(-1)!);
    this.past = this.past.slice(0, -1);
    this.lastChange = "";
  }
  redo() {
    if (!this.canRedo) return;
    this.past = [...this.past, this.graph];
    this.put(this.future.at(-1)!);
    this.future = this.future.slice(0, -1);
    this.lastChange = "";
  }
  /** What Ctrl+Z does, and with Shift the other way round. */
  step(isForward: boolean) {
    if (isForward) this.redo();
    else this.undo();
  }
  private put(graph: Graph) {
    this.graph = graph;
    this.said = "";
    this.seen.push(graph);
    const isThere = (id: string) => graph.nodes.some((step) => step.id === id);
    this.selected = this.selected.filter(isThere);
    if (this.open && !isThere(this.open)) this.open = null;
    if (this.line && !graph.edges.some((line) => isSameLine(line, this.line!))) this.line = null;
    this.touch();
  }
  setText(change: { name?: string; description?: string }) {
    Object.assign(this, change);
    this.touch();
  }

  /** IDs of steps that were deleted are not given again, because runs and texts still name them. */
  newId() {
    const id = freshId(this.flow.graph, ...this.seen);
    this.seen = [{ nodes: this.graph.nodes, edges: [] }, ...this.seen.slice(-MOST_UNDONE)];
    return id;
  }

  add(kindName: string, spot: Spot) {
    const kind = this.kinds.get(kindName);
    if (!kind || this.isLocked) return null;
    const id = this.newId();
    this.change(addStep(this.graph, this.kinds, kind, spot, id));
    this.openStep(id, "settings", kind.fields[0]?.key ?? "");
    return id;
  }
  /** For a step chosen without a place: after the chosen step, or at the end. */
  addAnywhere(kindName: string) {
    const trigger = this.kinds.get(kindName)?.trigger;
    return this.add(kindName, trigger ? {} : { after: openEnd(this.graph, this.kinds, this.selected.at(-1)) });
  }
  setParam(id: string, key: string, value: unknown) {
    const step = stepOf(this.graph, id);
    if (!step) return;
    const { [key]: _, ...rest } = step.params;
    const params = value === undefined ? rest : { ...rest, [key]: value };
    this.change(changeParams(this.graph, id, params, this.kinds.get(step.kind)), `${id}.${key}`);
  }
  /** Runs go past steps that are off. */
  switchOff(ids: string[], off: boolean) {
    this.change(ids.reduce((graph, id) => changeStep(graph, id, { off }), this.graph));
  }
  setStep(id: string, change: Parameters<typeof changeStep>[2]) {
    this.change(changeStep(this.graph, id, change), `${id}:${Object.keys(change).join()}`);
  }
  remove(ids = this.selected) {
    if (!ids.length) return;
    this.change(removeSteps(this.graph, ids));
  }
  /** Copies go through the browser's own store, so that they can be put into another automation as well. */
  copy(ids = this.selected) {
    if (!ids.length) return false;
    localStorage.setItem(COPIED, JSON.stringify(pick(this.graph, ids)));
    return true;
  }
  get hasCopied() {
    return !!localStorage.getItem(COPIED);
  }
  paste(at?: { x: number; y: number }) {
    const text = localStorage.getItem(COPIED);
    if (text) this.insert(JSON.parse(text) as Graph, at);
  }
  duplicate(ids = this.selected) {
    if (ids.length) this.insert(pick(this.graph, ids));
  }
  private insert(copied: Graph, at?: { x: number; y: number }) {
    const known = pick(
      copied,
      copied.nodes.filter(({ kind }) => this.kinds.has(kind)).map(({ id }) => id)
    );
    if (!known.nodes.length || this.isLocked) return;
    const made = paste(this.graph, known, this.newId(), at);
    this.change(made.graph);
    this.select(made.ids);
  }

  // What is chosen.

  select(ids: string[], line: Line | null = null) {
    this.selected = ids;
    this.line = line;
    if (this.open && (ids.length !== 1 || ids[0] !== this.open)) this.open = null;
  }
  openStep(id: string | null, tab: Tab = this.run ? "output" : "settings", field: string | null = null) {
    this.open = id;
    this.tab = tab;
    this.focusField = field;
    if (id) {
      this.selected = [id];
      this.line = null;
    }
  }
  showRun(run: Run | null) {
    if (run?.id !== this.run?.id) {
      // A loop shows the turn that went wrong, or else the first one.
      const failed = findLast(run?.steps, ({ status, path }) => status === "failed" && !!path);
      this.turns = Object.fromEntries((failed?.path.split("/") ?? []).map(turnOf));
    }
    this.run = run;
    this.adding = null;
    if (run) this.learn(run);
  }
  /** Takes over what the steps of a run gave. */
  learn(run: Run) {
    this.latest = run;
    if (run.private) return;
    const outputs = new Map(this.outputs);
    for (const { node, status, output } of run.steps) if (status === "done" && output) outputs.set(node, output);
    this.outputs = outputs;
  }

  problemsOf(id: string): Problem[] {
    return this.run ? [] : this.flow.problems.filter(({ node }) => node === id);
  }
  /** The rows of a run that belong to a step, in the turns that are chosen. */
  runsOf(id: string, run = this.run): StepRun[] {
    const rows = run?.steps.filter(({ node }) => node === id) ?? [];
    const isChosen = ({ path }: StepRun) =>
      path
        .split("/")
        .filter(Boolean)
        .every((part) => {
          const [loop, turn] = turnOf(part);
          return turn === (this.turns[loop] ?? 0);
        });
    return rows.some(({ path }) => path) ? rows.filter(isChosen) : rows;
  }

  // Saving.

  private get draft(): Sent {
    return { name: this.name, description: this.description, graph: this.graph };
  }
  private touch() {
    if (this.saved === "conflict") return;
    this.saved = "unsaved";
    if (this.timer) clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.save().catch(() => undefined), SAVE_AFTER);
  }

  /** Saves what is not saved yet. Whoever publishes or tests waits for it, so that the server has what is on the screen. */
  async save(): Promise<void> {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    while (this.saving) await this.saving.catch(() => undefined); // oxlint-disable-line no-await-in-loop
    if (this.saved === "conflict") throw { code: "changed_meanwhile", message: "" };
    if (this.saved === "saved") return;
    this.saving = this.send(this.draft);
    try {
      await this.saving;
    } finally {
      this.saving = null;
    }
    // Something may have changed while it was on its way.
    if (this.isUnsaved) await this.save();
  }
  private get isUnsaved() {
    return this.saved === "unsaved";
  }
  private async send(sent: Sent) {
    this.saved = "saving";
    const changed: Draft = { graph: sent.graph, description: sent.description };
    // An empty name is not saved. The old one comes back when the field is left.
    if (sent.name.trim()) changed.name = sent.name;
    try {
      const flow = await this.api.save(this.flow.id, changed, this.flow.updated_at);
      runInAction(() => {
        const now = this.draft;
        const isSame = now.name === sent.name && now.description === sent.description && now.graph === sent.graph;
        this.flow = flow;
        this.saved = isSame ? "saved" : "unsaved";
        this.failure = "";
      });
    } catch (error) {
      runInAction(() => {
        this.saved = isConflict(error) ? "conflict" : "failed";
        this.failure = (error as TPzError).message ?? "";
      });
      throw error;
    }
  }

  /** Something that is done to the saved draft. Nobody does it to one that they have not seen. */
  async withSaved<T>(act: (updated_at: string) => Promise<T>): Promise<T> {
    await this.save();
    try {
      return await act(this.flow.updated_at);
    } catch (error) {
      if (isConflict(error)) runInAction(() => (this.saved = "conflict"));
      throw error;
    }
  }
  /** What the server answers after publishing or switching. The draft on the screen stays. */
  private take(flow: Flow) {
    runInAction(() => (this.flow = flow));
  }
  /** Another draft takes the place of ours. What was there can be taken back. */
  load(flow: Flow) {
    runInAction(() => {
      if (this.timer) clearTimeout(this.timer);
      this.timer = null;
      this.flow = flow;
      this.name = flow.name;
      this.description = flow.description;
      this.saved = "saved";
      this.failure = "";
      if (JSON.stringify(flow.graph) === JSON.stringify(this.graph)) return;
      this.change(flow.graph);
      if (this.timer) clearTimeout(this.timer);
      this.timer = null;
      this.saved = "saved";
    });
  }
  /** Nothing is saved any more, because the automation was deleted. */
  leave() {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    this.saved = "saved";
  }
  publish(state: "on" | "off") {
    return this.withSaved(async (updated_at) => this.take(await this.api.publish(this.flow.id, state, updated_at)));
  }
  async setState(state: "on" | "off" | "paused") {
    await this.save();
    this.take(await this.api.setState(this.flow.id, state));
  }
  restore(number: number) {
    return this.withSaved(async (updated_at) => this.load(await this.api.restore(this.flow.id, number, updated_at)));
  }
  /** The server found problems when somebody wanted to publish. */
  refused(problems: Problem[]) {
    this.take({ ...this.flow, problems });
    this.set({ isStrict: true });
  }
}

export const FlowContext = createContext<FlowStore | null>(null);
export function useFlowStore() {
  const store = useContext(FlowContext);
  if (!store) throw new Error("No automation is open here");
  return store;
}
