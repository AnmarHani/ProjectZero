// SPDX-License-Identifier: AGPL-3.0-only

import type { TName } from "./me.service";
import { PzApiService } from "./pz-api.service";

export type TTeamPerson = { id: string; display_name: string };
export type TTeamDepartment = { id: string; code: string; name: TName };

/** A team as the server shows it. `leads` is only in the list of the teams that one may see. */
export type TTeam = {
  id: string;
  name: TName;
  department: TTeamDepartment | null;
  member_count: number;
  can_ask: boolean;
  /** Present only when this reader can decide requests. */
  waiting?: number;
  leads?: TTeamPerson[];
};
export type TOwnTeam = TTeam & { is_lead: boolean };
export type TJoinableTeam = TTeam & { asked: boolean };
export type TTeamMember = TTeamPerson & { is_lead: boolean };

/** Somebody who asked to join, by the team's link or from the list of teams. Without an account `id` is null. */
export type TJoinRequest = {
  id: string;
  person: { id: string | null; display_name: string; email: string };
  has_account: boolean;
  via: "link" | "ask";
  state: "waiting" | "approved" | "declined";
  asked_at: string;
  team?: { id: string; name: TName };
};

/** The address itself is only in the answer that makes the link. */
export type TTeamLink = { link: { expires_at: string; created_at: string } | null; domains: string[] };
export type TNewTeamLink = { url: string; expires_at: string; domains: string[] };

type TResults<T> = { results: T[] };

class TeamService extends PzApiService {
  team = (id: string) => this.call<TTeam>("get", `/teams/${id}/`);
  members = (id: string) =>
    this.call<TResults<TTeamMember>>("get", `/teams/${id}/members/`).then(({ results }) => results);
  addMember = (id: string, person: string, reason?: string) =>
    this.call<void>("post", `/teams/${id}/members/`, { person, reason });
  removeMember = (id: string, person: string, reason?: string) =>
    this.call<void>("delete", `/teams/${id}/members/`, { person, reason });
  setLead = (id: string, person: string, isLead: boolean) =>
    this.call<void>("patch", `/teams/${id}/members/`, { person, is_lead: isLead });
  setCanAsk = (id: string, canAsk: boolean) => this.call<TTeam>("patch", `/teams/${id}/`, { can_ask: canAsk });

  link = (id: string) => this.call<TTeamLink>("get", `/teams/${id}/link/`);
  makeLink = (id: string) => this.call<TNewTeamLink>("post", `/teams/${id}/link/`);
  endLink = (id: string) => this.call<void>("delete", `/teams/${id}/link/`);

  waiting = (id: string) =>
    this.call<TResults<TJoinRequest>>("get", `/teams/${id}/join-requests/`).then(({ results }) => results);
  approve = (id: string, request: string) =>
    this.call<TJoinRequest>("post", `/teams/${id}/join-requests/${request}/approve/`);
  decline = (id: string, request: string) =>
    this.call<TJoinRequest>("post", `/teams/${id}/join-requests/${request}/decline/`);

  own = () => this.call<TResults<TOwnTeam>>("get", "/me/teams/").then(({ results }) => results);
  joinable = () => this.call<TResults<TJoinableTeam>>("get", "/teams/joinable/").then(({ results }) => results);
  ownRequests = () => this.call<TResults<TJoinRequest>>("get", "/me/join-requests/").then(({ results }) => results);
  ask = (id: string) => this.call<TJoinRequest>("post", `/teams/${id}/join-requests/`);

  welcome = () =>
    this.call<{ organization: { name: string; logo: string | null }; methods: string[] }>("get", "/join/start/");
  /** Set the signed intent without revealing whether the link works. */
  startByLink = (token: string) => this.call<void>("post", "/join/start/", { token });
  /** After sign-in: the request, which now names the team. */
  joinByLink = (token: string) => this.call<TJoinRequest>("post", "/join/", { token });
}

export const teamService = new TeamService();
