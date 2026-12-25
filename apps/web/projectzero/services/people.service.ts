// SPDX-License-Identifier: AGPL-3.0-only

import type { TPlace, TPlaceType } from "./access.service";
import { PzApiService } from "./pz-api.service";

/** Manager, or whoever else is named beside a person. */
export type TPersonRef = { id: string; display_name: string };
type TUnitRef = { id: string; label: string };

/** A row of Plane's list of members with ours in `pz`. All but the manager is for those who manage people. */
export type TMemberRow = {
  id: string;
  member: {
    id: string;
    first_name: string;
    last_name: string;
    display_name: string;
    email?: string;
    avatar_url?: string | null;
    is_bot: boolean;
  };
  is_active?: boolean;
  pz: {
    manager: TPersonRef | null;
    departments?: (TUnitRef & { code: string })[];
    teams?: TUnitRef[];
    /** `place_label` is null for a place whose name the reader may not know. */
    roles?: { label: string; place_kind: TPlaceType; place_label: string | null }[];
    last_seen?: string | null;
    deactivated_at?: string | null;
    is_owner?: boolean;
  };
};

export type TInvitation = {
  id: string;
  email: string;
  created_at: string;
  pz: { expires_at: string | null; expired: boolean };
};

/** What a person gets at their first sign-in. What is left out of a renewed invitation stays as it was. */
export type TPreset = {
  manager?: string | null;
  teams?: string[];
  departments?: string[];
  grants?: { role: string; place: TPlace }[];
  locale?: "en" | "ar" | null;
};

/** The only answer that ever holds the link. The server keeps no copy of it. */
export type TNewInvitation = { id: string; email: string; expires_at: string; link: string };

export type TImportPreview = {
  rows: {
    row: number;
    email: string;
    manager: TPersonRef | null;
    teams: TUnitRef[];
    departments: TUnitRef[];
    locale: string | null;
  }[];
  problems: { row: number; column: string; value: string; message: string }[];
};

const formWith = (file: File) => {
  const form = new FormData();
  form.append("file", file);
  return form;
};

class PeopleService extends PzApiService {
  private members = (slug: string) => `/api/workspaces/${slug}/members/`;
  private invitationsOf = (slug: string) => `/api/workspaces/${slug}/invitations/`;

  /** With those who left, for who manages people. */
  list = (slug: string) => this.call<TMemberRow[]>("get", `${this.members(slug)}?include_inactive=1`);
  setManager = (slug: string, rowId: string, manager: string | null, reason?: string) =>
    this.call<TMemberRow>("patch", `${this.members(slug)}${rowId}/`, { pz: { manager }, reason });

  /** How much depends on a person, as two totals. Which requests these are is for the managers of each department. */
  dependsOn = (userId: string) =>
    this.call<{ open_requests: number; pending_approvals: number }>("post", `/people/${userId}/deactivate/`);
  deactivate = (userId: string) => this.call<void>("post", `/people/${userId}/deactivate/`, { confirm: true });
  reactivate = (userId: string) => this.call<void>("post", `/people/${userId}/reactivate/`);

  invitations = (slug: string) => this.call<TInvitation[]>("get", this.invitationsOf(slug));
  invite = (slug: string, emails: string[], preset: TPreset = {}) =>
    this.call<TNewInvitation[]>("post", this.invitationsOf(slug), {
      emails: emails.map((email) => ({ email })),
      ...preset,
    });
  cancelInvitation = (slug: string, id: string) => this.call<void>("delete", `${this.invitationsOf(slug)}${id}/`);

  /** Checks a CSV file and invites nobody. */
  previewImport = (slug: string, file: File) =>
    this.call<TImportPreview>("post", `${this.invitationsOf(slug)}?preview=1`, formWith(file));
  import = (slug: string, file: File) => this.call<TNewInvitation[]>("post", this.invitationsOf(slug), formWith(file));
}

export const peopleService = new PeopleService();
