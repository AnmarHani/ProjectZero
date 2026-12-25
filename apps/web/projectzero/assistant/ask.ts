// SPDX-License-Identifier: AGPL-3.0-only

import type { TPortalTypeDetail } from "../services/portal.service";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { streamEvents } from "@/projectzero/ai/stream";
import type { TPzError } from "@/projectzero/services/pz-api.service";

/** What a sentence is taken for. */
export type TKind = "help" | "find" | "do" | "summary";

type TThing = {
  kind: "item" | "personal" | "request";
  step?: string;
  link?: string;
  id: string;
  ref?: string | null;
  project_id?: string | null;
  title: string;
};

/** One proposed action. Only the server makes them: it signs each for this person. */
export type TAction = {
  n: number;
  signed: string;
  /** Such as `item.create`. */
  kind: string;
  checked: boolean;
  can_run: boolean;
  why_not: string | null;
  fields: Record<string, unknown>;
  thing: TThing | null;
  /** The present value of each field that a change sets. */
  before: Record<string, unknown>;
  from: { kind: "sticky" | "personal" | "note" | "item"; n: number } | null;
  readers: { project_id: string; members: number } | null;
  marks: { field: string; code: string; word: string }[];
  /** Fields that are needed and empty. */
  needs: string[];
  /** The numbers of the actions that this one waits for. */
  after: number[];
  request_type?: TPortalTypeDetail;
  missing_answers?: string[];
};

/** What became of one confirmed action. */
export type TResult = {
  n: number;
  /** Only the browser can report "unconfirmed", after losing the reply to a submitted action. */
  state: "done" | "failed" | "changed" | "needs_step" | "unconfirmed";
  code: string | null;
  message: string;
  fields: string[];
  thing: { kind: string; id: string; ref: string | null; link: string } | null;
  now: Record<string, unknown>;
};

export type TPlan = {
  id: string;
  expires_at: string;
  target: { kind: "project" | "request"; id: string } | { kind: "personal" | "approvals" };
  steps: TAction[];
};

/** Without a key it says only that admins do it. */
export type THelp = { key: string | null; title: string; body: string; page: string | null };

/** How much of a source was used, such as 12 of 30 sticky lines. */
type TRead = { what: string; used: number; of: number };

export type TAskBody = {
  text: string;
  mode: TKind | null;
  /** What the page shows. */
  where: { project: string | null; item: string | null; cycle: string | null; module: string | null; items: string[] };
  /** The numbered list that the person saw last. */
  lines: { n: number; kind: string; id: string }[];
  /** The signed actions of the open plan, which a further sentence may change. */
  plan: string[] | null;
  /** Asks for a short answer above a help text. */
  write: boolean;
};

export type TApprovalQueue = {
  rows: { id: string; ref: string; title: string; step: string; link: string }[];
  more: boolean;
  clarify: boolean;
};

export type TAskEvent =
  | { name: "approvals"; data: TApprovalQueue }
  | {
      name: "template";
      data: {
        action: "new" | "use";
        name?: string | null;
        title?: string | null;
        project_id?: string | null;
        values?: Record<string, string> | null;
      };
    }
  | {
      name: "clarify";
      data: {
        reason: "capabilities" | "intent" | "title" | "unsupported" | "administration";
        actions: string[];
        personal?: boolean;
      };
    }
  | { name: "kind"; data: { kind: TKind; others: TKind[] } }
  | { name: "help"; data: THelp | Record<string, never> }
  | { name: "waiting"; data: { position: number } }
  | { name: "read"; data: TRead & { lines: (TAskBody["lines"][number] & { text: string })[] } }
  | { name: "plan"; data: Omit<TPlan, "steps"> }
  | { name: "note"; data: { code: string; used: number; of: number } }
  | { name: "step"; data: TAction }
  | { name: "delta"; data: { text: string } }
  | { name: "filter"; data: { tree: TConditionTree; unread: string[]; open: string | null } }
  | { name: "done"; data: { seconds?: number } }
  | { name: "error"; data: { code: string; message: string } }
  /** Never sent by the server: the person pressed "Stop". */
  | { name: "stopped"; data: Record<string, never> };

type TData<TName extends TAskEvent["name"]> = Extract<TAskEvent, { name: TName }>["data"];

/** What has come back for one sentence so far. */
export type TAnswer = {
  status: "waiting" | "arriving" | "ready" | "failed";
  isStopped: boolean;
  kind: TKind | null;
  others: TKind[];
  /** The place in line: 1 is next. 0 when nobody waits. */
  position: number;
  /** `null` when no help text fits, `undefined` when nobody looked for one. */
  help: THelp | null | undefined;
  approvals: TApprovalQueue | null;
  template: TData<"template"> | null;
  clarify: TData<"clarify"> | null;
  /** What the AI server wrote: a short answer or a summary. */
  text: string;
  read: TData<"read">[];
  notes: TData<"note">[];
  plan: TPlan | null;
  filter: TData<"filter"> | null;
  error: TData<"error"> | null;
};

export const WAITING: TAnswer = {
  status: "waiting",
  isStopped: false,
  kind: null,
  others: [],
  position: 0,
  help: undefined,
  approvals: null,
  template: null,
  clarify: null,
  text: "",
  read: [],
  notes: [],
  plan: null,
  filter: null,
  error: null,
};

/** The AI server is at fault, and the same sentence may work in a minute. Every other error is an answer. */
const FAILURES = new Set(["ai_unreachable", "ai_no_answer", "ai_unreadable"]);

/** The answer after one more event. An event that is not known changes nothing. */
export function reduce(answer: TAnswer, { name, data }: TAskEvent): TAnswer {
  switch (name) {
    case "approvals":
      return { ...answer, approvals: data };
    case "template":
      return { ...answer, template: data };
    case "clarify":
      return { ...answer, clarify: data };
    case "kind":
      return { ...answer, kind: data.kind, others: data.others };
    case "help":
      return { ...answer, help: "key" in data ? (data as THelp) : null };
    case "waiting":
      return { ...answer, position: data.position };
    case "read":
      return { ...answer, read: [...answer.read, data] };
    case "plan":
      return { ...answer, plan: { ...data, steps: [] } };
    case "note":
      return { ...answer, notes: [...answer.notes, data] };
    case "step":
      if (!answer.plan) return answer;
      return { ...answer, status: "arriving", plan: { ...answer.plan, steps: [...answer.plan.steps, data] } };
    case "delta":
      return { ...answer, status: "arriving", text: answer.text + data.text };
    case "filter":
      return { ...answer, filter: data };
    case "done":
      return { ...answer, status: "ready" };
    case "stopped":
      return { ...answer, status: "ready", isStopped: true };
    case "error":
      return { ...answer, status: FAILURES.has(data.code) ? "failed" : "ready", error: data };
    default:
      return answer;
  }
}

/** The events of one answer. A refusal, before anything is sent to the AI server, is thrown as a `TPzError`. */
export const askAssistant = (body: TAskBody, signal: AbortSignal) =>
  streamEvents<TAskEvent>("/ai/assistant/ask", body, signal);

export const isRefusal = (error: unknown): error is TPzError =>
  typeof (error as Partial<TPzError> | null)?.code === "string";
