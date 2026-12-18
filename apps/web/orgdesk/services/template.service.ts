// SPDX-License-Identifier: AGPL-3.0-only

import type { TName } from "./me.service";
import { OdApiService } from "./od-api.service";

export type TTemplateKind = "work_item" | "cycle" | "project";
/** Which templates a list holds. Empty: all that one may use, made for a schedule or not. */
export type TTemplateOrigin = "" | "mine" | "shared" | "examples" | "repeating";

/** A template as the server lists it (design 11.14, "Endpoints"). */
export type TTemplate = {
  id: string;
  kind: TTemplateKind;
  name: TName;
  description: TName;
  owner: { id: string; display_name: string } | null;
  mine: boolean;
  example: boolean;
  hidden: boolean;
  sharing: {
    state: "private" | "shared";
    audience: { kind: string; id: string; label: string }[];
    places: { kind: string; id: string; label: string }[];
  };
  version: { number: number; published_at: string } | null;
  has_draft: boolean;
  counts: Partial<Record<"variables" | "items" | "links" | "cycles" | "modules", number>>;
  uses: number;
  last_used_at: string | null;
  schedules: number;
  can: { use: boolean; change: boolean; share: boolean; delete: boolean; hide: boolean };
};

export type TTemplateList = { results: TTemplate[]; next_cursor: string | null };

/** What saving a work item, a cycle or a project leaves out, with counts and a sentence to show. */
export type TLeftOut = { what: string; count: number; label: string };
export type TSavePreview = { counts: TTemplate["counts"]; left_out: TLeftOut[]; never_saved: string };
export type TSaved = TTemplate & { left_out: TLeftOut[]; never_saved: string };
export type TSaveFrom = {
  source: { kind: TTemplateKind; id: string };
  name?: { en: string; ar: string };
  people_as_variables?: boolean;
};

class TemplateService extends OdApiService {
  list = (params: { origin?: TTemplateOrigin; kind?: TTemplateKind | ""; q?: string; cursor?: string | null }) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) if (value) query.set(key, value);
    return this.call<TTemplateList>("get", `/templates/?${query.toString()}`);
  };
  duplicate = (id: string) => this.call<TTemplate>("post", `/templates/${id}/duplicate/`);
  /** `409 used_by_schedule` names how many schedules use it; with `pauseSchedules` they are paused and told. */
  remove = (id: string, pauseSchedules = false) =>
    this.call<void>("delete", `/templates/${id}/${pauseSchedules ? "?pause_schedules=1" : ""}`);
  setHidden = (id: string, hidden: boolean) => this.call<TTemplate>("put", `/templates/${id}/hidden/`, { hidden });
  previewSave = (body: TSaveFrom) => this.call<TSavePreview>("post", "/templates/from/?preview=1", body);
  save = (body: TSaveFrom) => this.call<TSaved>("post", "/templates/from/", body);
}

export const templateService = new TemplateService();
