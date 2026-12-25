// SPDX-License-Identifier: AGPL-3.0-only

import type { TLogoProps } from "@plane/types";
import { PzApiService } from "./pz-api.service";
import type { TReport } from "./reports.service";

/** Somebody at a client. Never a person who signs in. */
export type TContact = { name: string; role: string; email: string; phone: string; note: string };

export type TClientSummary = {
  id: string;
  name: string;
  /** Served only to those who may read the client. */
  logo_url: string | null;
  archived_at: string | null;
};

/** A row of the list: how many of its projects the reader may open, and how many contacts it has. */
export type TClientRow = TClientSummary & { projects: number; contacts: number };

export type TClientProject = {
  id: string;
  identifier: string;
  name: string;
  logo_props: TLogoProps;
  archived: boolean;
  /** Work items done and in all, of those the reader may open. Cancelled ones count neither way. */
  progress: { done: number; total: number };
};

/** A client with what its page shows. `projects` holds only those the reader may open. */
export type TClient = TClientSummary & {
  notes: string;
  contacts: TContact[];
  projects: TClientProject[];
  /** Also those the reader cannot open: a client with projects is archived, never deleted. */
  has_projects: boolean;
  /** The PDF reports made for it about projects that the reader may open. */
  reports: TReport[];
  can: "manage"[];
};

export type TClientInput = { name: string; notes: string; contacts: TContact[] };

export type TProjectClients = { clients: TClientSummary[]; can: "set"[] };

class ClientsService extends PzApiService {
  list = (archived = false) =>
    this.call<{ results: TClientRow[]; can: "manage"[] }>("get", "/clients/", undefined, {
      params: archived ? { archived: 1 } : {},
    });
  create = (client: TClientInput) => this.call<TClient>("post", "/clients/", client);
  load = (clientId: string) => this.call<TClient>("get", `/clients/${clientId}/`);
  change = (clientId: string, client: Partial<TClientInput>) =>
    this.call<TClient>("patch", `/clients/${clientId}/`, client);
  remove = (clientId: string) => this.call<void>("delete", `/clients/${clientId}/`);
  archive = (clientId: string) => this.call<TClient>("post", `/clients/${clientId}/archive/`);
  restore = (clientId: string) => this.call<TClient>("post", `/clients/${clientId}/restore/`);
  setLogo = (clientId: string, file: File) => {
    const form = new FormData();
    form.append("logo", file);
    return this.call<TClient>("put", `/clients/${clientId}/logo/`, form);
  };
  removeLogo = (clientId: string) => this.call<TClient>("delete", `/clients/${clientId}/logo/`);
  choices = () => this.call<{ results: TClientSummary[] }>("get", "/clients/choices/").then(({ results }) => results);
  ofProject = (projectId: string) => this.call<TProjectClients>("get", `/projects/${projectId}/clients/`);
  setForProject = (projectId: string, clientIds: string[]) =>
    this.call<TProjectClients>("put", `/projects/${projectId}/clients/`, { clients: clientIds });
}

export const clientsService = new ClientsService();
