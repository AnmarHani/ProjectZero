// SPDX-License-Identifier: AGPL-3.0-only

import type { TLogoProps } from "@plane/types";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import type { TAnswers, TForm } from "@/projectzero/components/forms/types";
import { forServer } from "@/projectzero/components/requests/files/answer-files";
import type {
  TDecision,
  TPerson,
  TRequestAnswer,
  TRequestDetail,
  TRequestReaders,
} from "@/projectzero/components/requests/types";
import type { TFieldValue } from "@/projectzero/fields/types";
import type { TFileLimits } from "@/projectzero/fields/uploads";
import type { TName } from "./me.service";
import { PzApiService } from "./pz-api.service";

export type TPortalDepartment = { id: string; code: string; name: TName };

/** For an answer that names a department. */
export type TKnownDepartment = { id: string; label: string };

export type TPortalType = {
  id: string;
  name: TName;
  icon: TLogoProps;
  /** The most approvals that a request of this type can need. */
  steps: number;
  /** They may ask for it themselves. */
  for_you: boolean;
  /** They may send it for somebody else. */
  for_others: boolean;
};

export type TPortalGroup = { department: TPortalDepartment; types: TPortalType[] };

/** A step of the chain as the manager of the department wrote it. */
export type TPortalStep = {
  number: number;
  name: TName;
  rule: "all" | "any";
  approvers: { label: string; count: number | null }[];
  /** Otherwise it is skipped. */
  only_when?: TConditionTree;
};

/** An article that may answer the question before it is asked. */
export type THelpLink = { title: TName; url: string };

export type TPortalTypeDetail = Omit<TPortalType, "steps"> & {
  department: TPortalDepartment;
  version: number;
  form: TForm;
  steps: TPortalStep[];
  readers: TRequestReaders;
  help_links: THelpLink[];
  file_limits?: TFileLimits;
};

/** What was written before, and what is known of its type also when the type is no longer open. */
export type TRequestDraft = {
  /** Null when the request was sent in the meantime. */
  form: TForm | null;
  title: string;
  answers: TAnswers;
  type: Pick<TPortalTypeDetail, "id" | "name" | "icon" | "department" | "readers" | "file_limits">;
  requester: TPerson | null;
  /** It was sent and came back, with the steps it goes through again. */
  sentBack: { decision: TDecision; steps: TPortalStep[] } | null;
};

export type TSavedRequest = { id: string; number: string; status: { standard: string; label: string } };

/** After it was sent: who has it now. */
export type TSentRequest = TSavedRequest & {
  next: { kind: "approval"; step: number; waiting_for: TPerson[] } | { kind: "queue"; department: TName };
};

type TContent = { title: string; answers: TAnswers; /** Whom it is for. */ requester?: string };

const sentBackOf = ({ pz: { status, route, steps: written = [] } }: TRequestDetail): TRequestDraft["sentBack"] => {
  const steps = route.filter((stop) => stop.kind === "step");
  const decision = steps.flatMap(({ decisions }) => decisions).find((made) => made.decision === "send_back");
  if (status.standard !== "changes_requested" || !decision) return null;
  return {
    decision,
    // Whoever was asked is known by name. Of a step that was skipped it is not known yet.
    steps: steps.map(({ number, name, rule, state, approvers }, at) => ({
      number,
      name,
      rule,
      only_when: written[at]?.only_when,
      approvers:
        state === "skipped"
          ? (written[at]?.approvers ?? [])
          : approvers.map(({ display_name: label }) => ({ label, count: null })),
    })),
  };
};

/** An answer as the form holds it: a file and a department with their names. */
const givenBefore = ({ type, value, display, files = [] }: TRequestAnswer): TFieldValue => {
  if (type === "files") return files.length > 0 ? files : null;
  if (type === "file") return files[0] ?? null;
  return type === "department" && typeof value === "string" ? { id: value, name: display } : value;
};

const nameOf = (label: string): TName => ({ en: "", ar: "", label });

/** What a person may ask for, and the request they are writing. */
class PortalService extends PzApiService {
  types = (q?: string) =>
    this.call<{ results: TPortalGroup[] }>("get", "/portal/types/", undefined, { params: { q } }).then(
      ({ results }) => results
    );
  /** Those that the person may know by name. */
  departments = () =>
    this.call<{ results: TKnownDepartment[] }>("get", "/portal/departments/").then(({ results }) => results);
  /** The form as it is for `requesterId`, or for the person themselves. */
  type = (typeId: string, requesterId?: string) =>
    this.call<TPortalTypeDetail>("get", `/portal/types/${typeId}/`, undefined, { params: { for: requesterId } });
  draft = (id: string): Promise<TRequestDraft> =>
    this.call<TRequestDetail>("get", `/requests/${id}/`).then((request) => {
      const {
        name,
        pz: { type, department, ...pz },
      } = request;
      return {
        form: pz.form,
        title: name,
        requester: pz.requester,
        answers: Object.fromEntries(
          pz.answers.flatMap(({ items }) => items.map((answer) => [answer.field_id, givenBefore(answer)]))
        ),
        type: {
          id: type.id,
          name: nameOf(type.label),
          icon: type.icon,
          department: { id: department.id, code: department.code, name: nameOf(department.label) },
          readers: pz.readers,
          file_limits: pz.file_limits,
        },
        sentBack: sentBackOf(request),
      };
    });
  createDraft = ({ answers, ...request }: TContent & { type: string }) =>
    this.call<TSavedRequest>("post", "/requests/", { ...request, answers: forServer(answers) });
  saveDraft = (id: string, { answers, ...content }: TContent) =>
    this.call<TSavedRequest>("patch", `/requests/${id}/`, { ...content, answers: forServer(answers) });
  /** The same `key` gives the same request again, so a second press sends nothing twice. */
  submit = (id: string, key: string) =>
    this.call<TSentRequest>("post", `/requests/${id}/submit/`, undefined, { headers: { "Idempotency-Key": key } });
}

export const portalService = new PortalService();
