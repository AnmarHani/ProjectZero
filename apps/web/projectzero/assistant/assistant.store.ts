// SPDX-License-Identifier: AGPL-3.0-only

import { findLast, sortBy } from "lodash-es";
import { makeAutoObservable, observable, runInAction } from "mobx";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { assistantService } from "@/projectzero/services/assistant.service";
import type { TAssistantMeta, TLatestRun, TRun } from "@/projectzero/services/assistant.service";
import type { CoreRootStore } from "@/store/root.store";
import type { TRow } from "./confirm";
import { runMarker } from "./recovery";
import { followUp } from "./follow-up";
import { openItem, refreshRun } from "./refresh-run";
import { askAssistant, isRefusal, reduce, WAITING } from "./ask";
import type { TAnswer, TAskBody, TAskEvent, TKind, TPlan, TResult } from "./ask";

/** A sentence of the person and what came back for it. */
export type TMessage = {
  id: number;
  text: string;
  answer: TAnswer;
  /** How long the AI server has worked on it. */
  seconds: number;
  /** What became of its plan, once it was confirmed. */
  results: TResult[] | null;
  findIds?: string[];
};

/** The newest sentence that led to a plan. */
const planned = (messages: TMessage[]) => findLast(messages, ({ answer }) => !!answer.plan);

const ROW = /^issue-([0-9a-f-]{36})$/;

/** The list rows and cards of Plane's work items carry the ID of the work item. */
const itemsOnPage = () => {
  const ids = [...document.querySelectorAll("[id^='issue-']")].flatMap(({ id }) => ROW.exec(id)?.[1] ?? []);
  return [...new Set(ids)].slice(0, 50);
};

/**
 * The conversation with the assistant. It is kept here and not in the panel, so that the panel can be closed while an
 * answer is awaited. It is kept nowhere else: a reload, signing out or another person empties it.
 */
export class AssistantStore {
  open = false;
  messages: TMessage[] = [];
  /** What stands in the field. */
  draft = "";
  /** Why the last sentence was not sent. It went back into the field. */
  refusal = "";
  /** An answer came while the panel was closed, and the person has not looked yet. */
  isNews = false;
  /** The confirmation window of the newest plan is open. */
  isReviewing = false;
  meta: TAssistantMeta | null = null;
  latest: TLatestRun | null = null;
  private shownRun = "";
  private checking: AbortController | undefined;

  private person: string | undefined;
  private connection: AbortController | undefined;

  constructor(private root: CoreRootStore) {
    makeAutoObservable<this, "root" | "person" | "connection" | "checking" | "shownRun">(
      this,
      {
        root: false,
        person: false,
        connection: false,
        checking: false,
        shownRun: false,
        latest: observable.ref,
        messages: observable.ref,
        meta: observable.ref,
      },
      { autoBind: true }
    );
  }

  get last(): TMessage | undefined {
    return this.messages.at(-1);
  }
  get status(): TAnswer["status"] | "idle" {
    return this.last?.answer.status ?? "idle";
  }
  get isBusy(): boolean {
    return this.status === "waiting" || this.status === "arriving";
  }
  get seconds(): number {
    return this.last?.seconds ?? 0;
  }
  get position(): number {
    return this.last?.answer.position ?? 0;
  }
  /** The newest sentence that led to a plan, with what was read for it. */
  get planned(): TMessage | undefined {
    return planned(this.messages);
  }
  /** The newest plan. It stays open while the person asks something else. */
  get plan(): TPlan | null {
    return planned(this.messages)?.answer.plan ?? null;
  }
  /** How many actions of the newest plan wait for the person. */
  get proposed(): number {
    const message = planned(this.messages);
    return message?.results ? 0 : (message?.answer.plan?.steps.length ?? 0);
  }

  show(): void {
    // On a phone the button stands in the bar at the top before the rest of the assistant is loaded.
    this.belongsTo(this.root.user.data?.id);
    this.open = true;
    this.isNews = false;
    void this.loadMeta();
    void this.checkLatest();
  }
  close(): void {
    this.checking?.abort();
    this.latest = null;
    this.open = false;
  }
  toggle(): void {
    if (this.open) this.close();
    else this.show();
  }

  setDraft(text: string): void {
    this.draft = text;
    this.refusal = "";
  }

  /** Keep the typed reply separate from the localized instruction sent with it. */
  ask(text: string, mode: TKind | null = null, draft = text.trim()): void {
    if (!text.trim() || this.isBusy) return;
    const id = (this.last?.id ?? 0) + 1;
    this.messages = [...this.messages, { id, text: text.trim(), answer: WAITING, seconds: 0, results: null }];
    this.draft = "";
    void this.run(mode, false, draft);
  }

  /** The last sentence once more, taken for something else or with a short answer above its help text. */
  askAgain(mode: TKind | null = null, write = false): void {
    const before = this.last;
    if (!before) return;
    const { kind, others, help } = before.answer;
    this.change({ answer: write ? { ...WAITING, kind, others, help } : WAITING, seconds: 0, results: null });
    void this.run(mode, write, before);
  }

  stop(): void {
    if (!this.isBusy) return;
    this.connection?.abort();
    this.take({ name: "stopped", data: {} });
  }

  /** Opens the confirmation window of the newest plan. */
  review(): void {
    if (this.plan?.steps.length && !this.isBusy) this.isReviewing = true;
  }
  endReview(): void {
    this.isReviewing = false;
  }

  /** What a Confirm did. A second Confirm of the same plan adds to what the first did. */
  setRun(id: string, results: TResult[], rows: TRow[]): void {
    const confirmed = planned(this.messages);
    if (!this.person || this.root.user.data?.id !== this.person || confirmed?.answer.plan?.id !== id) return;
    const merged = (earlier: TResult[] | null) => [
      ...(earlier ?? []).filter(({ n }) => !results.some((result) => result.n === n)),
      ...results,
    ];
    const all = sortBy(merged(confirmed.results), "n");
    this.checking?.abort();
    this.latest = null;
    this.messages = this.messages.map((message) => {
      const plan = message.answer.plan;
      if (message !== confirmed || !plan) return message;
      // The conversation should show the title actually confirmed, including corrections made in the window.
      const steps = plan.steps.map((step) => {
        const row = rows.find(({ action }) => action.n === step.n);
        return row && results.some((result) => result.n === step.n && result.state === "done")
          ? { ...step, fields: { ...step.fields, ...row.changes } }
          : step;
      });
      return { ...message, results: all, answer: { ...message.answer, plan: { ...plan, steps } } };
    });
    this.markShown({ id, results: all });
    refreshRun(this.root, this.person, results, rows);
  }

  latestFor(person: string | undefined) {
    return person && this.person === person ? this.latest : null;
  }

  markShown(run: TRun): void {
    this.shownRun = runMarker(run);
  }

  private async checkLatest(): Promise<void> {
    this.checking?.abort();
    this.latest = null;
    const person = this.person;
    if (!person) return;
    const controller = new AbortController();
    this.checking = controller;
    try {
      const run = await assistantService.latest(controller.signal);
      if (controller.signal.aborted || person !== this.person || this.root.user.data?.id !== person) return;
      if (!run.id || !run.results.length || runMarker(run) === this.shownRun) return;
      runInAction(() => {
        this.latest = run;
      });
    } catch {
      // The panel remains usable without an older run.
    }
  }

  /** Keep edits with this answer when the panel closes, including on a phone. */
  setFindIds(id: number, findIds: string[]) {
    this.messages = this.messages.map((m) => (m.id === id && m.answer.filter ? { ...m, findIds } : m));
  }

  setFindTree(id: number, tree: TConditionTree): void {
    this.messages = this.messages.map((message) => {
      const { answer } = message;
      if (message.id !== id || !answer.filter) return message;
      return { ...message, findIds: [], answer: { ...answer, filter: { ...answer.filter, tree } } };
    });
  }

  newConversation(): void {
    this.checking?.abort();
    this.latest = null;
    this.connection?.abort();
    this.isReviewing = false;
    this.messages = [];
    this.draft = "";
    this.refusal = "";
    this.isNews = false;
  }

  reset(): void {
    this.newConversation();
    this.shownRun = "";
    this.open = false;
    this.meta = null;
  }

  /** Another person at the same machine starts with nothing. */
  belongsTo(person: string | undefined): void {
    if (this.person !== person) this.reset();
    this.person = person;
  }

  private change(values: Partial<TMessage>): void {
    this.messages = this.messages.map((message) => (message === this.last ? { ...message, ...values } : message));
  }

  private take(event: TAskEvent): void {
    if (this.last) this.change({ answer: reduce(this.last.answer, event) });
  }

  private async loadMeta(): Promise<void> {
    try {
      const person = this.person;
      const meta = await assistantService.meta();
      if (person === this.person) runInAction(() => (this.meta = meta));
    } catch {
      // It only says how slow the AI server is. The panel works without.
    }
  }

  private body(text: string, mode: TKind | null, write: boolean): TAskBody {
    const { router, issue } = this.root;
    const { peekIssue } = issue.issueDetail;
    const earlier = this.messages.at(-2);
    return {
      text,
      mode,
      where: {
        project: router.projectId ?? peekIssue?.projectId ?? null,
        item: openItem(this.root),
        cycle: router.cycleId ?? null,
        module: router.moduleId ?? null,
        items: itemsOnPage(),
      },
      ...followUp(earlier),
      write,
    };
  }

  private async run(mode: TKind | null, write: boolean, before: string | TMessage): Promise<void> {
    const { last: message } = this;
    if (!message) return;
    this.refusal = "";
    this.connection?.abort();
    const { signal } = (this.connection = new AbortController());
    const ifStillWanted = (act: () => void) => {
      if (!signal.aborted) runInAction(act);
    };

    const began = Date.now();
    const clock = setInterval(
      () => ifStillWanted(() => this.change({ seconds: Math.floor((Date.now() - began) / 1000) })),
      1000
    );
    try {
      for await (const event of askAssistant(this.body(message.text, mode, write), signal))
        ifStillWanted(() => this.take(event));
      ifStillWanted(() => this.isBusy && this.take({ name: "error", data: { code: "ai_no_answer", message: "" } }));
    } catch (error) {
      if (isRefusal(error)) return ifStillWanted(() => this.takeBack(before, error.message));
      ifStillWanted(() => this.take({ name: "error", data: { code: "ai_unreachable", message: "" } }));
    } finally {
      clearInterval(clock);
    }
    ifStillWanted(() => (this.isNews = !this.open));
  }

  /** Nothing was sent: a new sentence goes back into the field, and an earlier answer stays. */
  private takeBack(before: string | TMessage, reason: string): void {
    const previous = this.messages.slice(0, -1);
    this.messages = typeof before === "string" ? previous : [...previous, before];
    if (typeof before === "string") this.draft ||= before;
    this.refusal = reason;
  }
}
