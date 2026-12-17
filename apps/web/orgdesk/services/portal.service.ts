// SPDX-License-Identifier: AGPL-3.0-only

import type { TLogoProps } from "@plane/types";
import type { TAnswers, TForm } from "@/orgdesk/components/forms/types";
import type { TDecision, TPerson, TRequestDetail, TRequestReaders } from "@/orgdesk/components/requests/types";
import type { TName } from "./me.service";
import { OdApiService } from "./od-api.service";

export type TPortalDepartment = { id: string; code: string; name: TName };

export type TPortalType = {
  id: string;
  name: TName;
  icon: TLogoProps;
  /** The most approvals that a request of this type can need. */
  steps: number;
};

export type TPortalGroup = { department: TPortalDepartment; types: TPortalType[] };

/** A step of the chain as the manager of the department wrote it. */
export type TPortalStep = {
  number: number;
  name: TName;
  rule: "all" | "any";
  approvers: { label: string; count: number | null }[];
};

export type TPortalTypeDetail = Omit<TPortalType, "steps"> & {
  department: TPortalDepartment;
  version: number;
  form: TForm;
  steps: TPortalStep[];
  readers: TRequestReaders;
};

/** What was written before, and what is known of its type also when the type is no longer open. */
export type TRequestDraft = {
  /** Null when the request was sent in the meantime. */
  form: TForm | null;
  title: string;
  answers: TAnswers;
  type: Pick<TPortalTypeDetail, "id" | "name" | "icon" | "department" | "readers">;
  /** It was sent and came back, with the steps it goes through again. */
  sentBack: { decision: TDecision; steps: TPortalStep[] } | null;
};

export type TSavedRequest = { id: string; number: string; status: { standard: string; label: string } };

/** After it was sent: who has it now. */
export type TSentRequest = TSavedRequest & {
  next: { kind: "approval"; step: number; waiting_for: TPerson[] } | { kind: "queue"; department: TName };
};

type TContent = { title: string; answers: TAnswers };

const sentBackOf = ({ od: { status, route } }: TRequestDetail): TRequestDraft["sentBack"] => {
  const steps = route.filter((stop) => stop.kind === "step");
  const decision = steps.flatMap(({ decisions }) => decisions).find((made) => made.decision === "send_back");
  if (status.standard !== "changes_requested" || !decision) return null;
  return {
    decision,
    steps: steps.map(({ number, name, rule, approvers }) => ({
      number,
      name,
      rule,
      approvers: approvers.map(({ display_name: label }) => ({ label, count: null })),
    })),
  };
};

const nameOf = (label: string): TName => ({ en: "", ar: "", label });

/** What a person may ask for, and the request they are writing. */
class PortalService extends OdApiService {
  types = (q?: string) =>
    this.call<{ results: TPortalGroup[] }>("get", "/portal/types/", undefined, { params: { q } }).then(
      ({ results }) => results
    );
  type = (typeId: string) => this.call<TPortalTypeDetail>("get", `/portal/types/${typeId}/`);
  draft = (id: string): Promise<TRequestDraft> =>
    this.call<TRequestDetail>("get", `/requests/${id}/`).then((request) => {
      const {
        name,
        od: { type, department, ...od },
      } = request;
      return {
        form: od.form,
        title: name,
        answers: Object.fromEntries(
          od.answers.flatMap(({ items }) => items.map(({ field_id, value }) => [field_id, value]))
        ),
        type: {
          id: type.id,
          name: nameOf(type.label),
          icon: type.icon,
          department: { id: department.id, code: department.code, name: nameOf(department.label) },
          readers: od.readers,
        },
        sentBack: sentBackOf(request),
      };
    });
  createDraft = (request: TContent & { type: string }) => this.call<TSavedRequest>("post", "/requests/", request);
  saveDraft = (id: string, content: TContent) => this.call<TSavedRequest>("patch", `/requests/${id}/`, content);
  /** The same `key` gives the same request again, so a second press sends nothing twice. */
  submit = (id: string, key: string) =>
    this.call<TSentRequest>("post", `/requests/${id}/submit/`, undefined, { headers: { "Idempotency-Key": key } });
}

export const portalService = new PortalService();
