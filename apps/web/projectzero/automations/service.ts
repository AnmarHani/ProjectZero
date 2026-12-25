// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { PzApiService } from "@/projectzero/services/pz-api.service";
import type {
  Catalogue,
  Choice,
  ClassicRun,
  Connection,
  ConnectionDraft,
  Connections,
  Example,
  Flow,
  Graph,
  Options,
  OutsideApps,
  Owner,
  Place,
  Question,
  Row,
  Run,
  RunRow,
  State,
  Version,
} from "./model";

type List<T> = { results: T[] };
type Page<T> = List<T> & { next_cursor: string | null };
export type Draft = { name?: string; description?: string; graph?: Graph };
export type Trial = {
  trigger: string;
  item?: string;
  input?: Record<string, unknown> | unknown;
  until?: string;
  preview: boolean;
};

// Whoever saves, publishes, tests or restores says with `updated_at` which draft they saw. When somebody else saved
// it since, the server answers `changed_meanwhile`.

const flow = (id: string, end = "") => `/automation/flows/${id}/${end}`;
const connection = (id: string, end = "") => `/automation/connections/${id}/${end}`;
/** The organization is what the server takes when no place is named. */
const params = (place: Place) => ("organization" in place ? undefined : place);

class AutomationService extends PzApiService {
  places = () => this.call<{ projects: Choice[]; departments?: Choice[] }>("get", "/automation/options/");
  options = (place: Place) => this.call<Options>("get", "/automation/options/", undefined, { params: params(place) });
  catalogue = (place: Place) =>
    this.call<Catalogue>("get", "/automation/catalogue/", undefined, { params: params(place) });

  list = async () => (await this.call<List<Row>>("get", "/automation/rules/")).results;
  examples = async () => (await this.call<List<Example>>("get", "/automation/examples/")).results;
  create = (place: Place, made: { name?: string; description?: string; graph?: Graph; example?: string }) =>
    this.call<Flow>("post", "/automation/flows/", { place, ...made });
  load = (id: string) => this.call<Flow>("get", flow(id));
  save = (id: string, draft: Draft, updated_at: string) => this.call<Flow>("patch", flow(id), { ...draft, updated_at });
  remove = (id: string) => this.call<void>("delete", flow(id));
  publish = (id: string, state: "on" | "off", updated_at: string) =>
    this.call<Flow>("post", flow(id, "publish/"), { state, updated_at });
  setState = (id: string, state: State) => this.call<Flow>("post", flow(id, "state/"), { state });

  versions = async (id: string) => (await this.call<List<Version>>("get", flow(id, "versions/"))).results;
  restore = (id: string, number: number, updated_at: string) =>
    this.call<Flow>("post", flow(id, `versions/${number}/restore/`), { updated_at });

  recentItems = async (id: string, trigger: string) =>
    (
      await this.call<List<{ id: string; code: string; title: string }>>("get", flow(id, "examples/"), undefined, {
        params: { trigger },
      })
    ).results;
  test = (id: string, trial: Trial, updated_at: string) =>
    this.call<RunRow>("post", flow(id, "test/"), { ...trial, updated_at });
  start = (id: string, trigger: string, input: Record<string, unknown>) =>
    this.call<RunRow>("post", flow(id, "run/"), { trigger, input });
  runs = (id: string, status?: string, cursor?: string) =>
    this.call<Page<RunRow>>("get", flow(id, "runs/"), undefined, { params: { status: status || undefined, cursor } });
  classicRuns = (id: string, cursor?: string) =>
    this.call<Page<ClassicRun>>("get", `/automation/rules/${id}/runs/`, undefined, { params: { cursor } });
  run = (id: string) => this.call<Run>("get", `/automation/runs/${id}/`);
  cancel = (id: string) => this.call<Run>("post", `/automation/runs/${id}/cancel/`);
  again = (id: string) => this.call<RunRow>("post", `/automation/runs/${id}/again/`);

  connections = () => this.call<Connections>("get", "/automation/connections/");
  connect = (kind: string, place: Owner, draft: ConnectionDraft) =>
    this.call<Connection>("post", "/automation/connections/", { kind, place, ...draft });
  changeConnection = (id: string, draft: ConnectionDraft, updated_at: string) =>
    this.call<Connection>("patch", connection(id), { ...draft, updated_at });
  checkConnection = (id: string) => this.call<Connection>("post", connection(id, "check/"));
  /** The address where the person signs in at the other service. */
  signIn = async (id: string) => (await this.call<{ url: string }>("post", connection(id, "sign-in/"))).url;
  removeConnection = (id: string, force: boolean) =>
    this.call<void>("delete", connection(id), undefined, { params: { force: force || undefined } });

  apps = () => this.call<OutsideApps>("get", "/settings/automation/apps/");
  saveMicrosoftApp = (microsoft: { client_id?: string; tenant?: string; client_secret?: string }) =>
    this.call<OutsideApps>("put", "/settings/automation/apps/", { microsoft });

  questions = async () => (await this.call<List<Question>>("get", "/automation/approvals/")).results;
  question = (id: string) => this.call<Question>("get", `/automation/approvals/${id}/`);
  answer = (id: string, approve: boolean, note: string) =>
    this.call<Question>("post", `/automation/approvals/${id}/`, { approve, note });
}

export const automation = new AutomationService();
