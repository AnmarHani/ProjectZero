// SPDX-License-Identifier: AGPL-3.0-only

import type { TPlaceType, TRole } from "@/projectzero/services/access.service";

/** "write" includes "read". */
export type TLevel = "read" | "write";
/** What a token may be used for. An area that is left out is closed to it. */
export type TAreas = Record<string, TLevel>;
export type TArea = { area: string; name: string; about: string; levels: TLevel[] };

export type TTokenPlace = { project: string } | { department: string };
/** The label is null for a place whose name the reader may not know. */
export type TNamedPlace = { kind: "project" | "department"; id: string; label: string | null };

export type TToken = {
  id: string;
  name: string;
  person: { id: string; display_name: string };
  /** Whether the person is a service account. */
  service_account?: boolean;
  /** The program that its person let in by signing in, and the host it came from. Not there for a token made by hand. */
  program?: { name: string; host: string } | null;
  areas: TAreas;
  /** Null for everything that the account has. */
  places: TNamedPlace[] | null;
  made_at: string;
  /** Null for a token that never ends. */
  expires_at: string | null;
  last_used_at: string | null;
  state: "live" | "paused" | "ended";
  /** Those that still work, the newest first. After a new one was made, the one before can go on for a day. */
  secrets: { last_four: string; made_at: string; ends_at: string | null }[];
};
/** The one answer that holds the secret. */
export type TNewToken = TToken & { secret: string };

export type TTokenValues = { name: string; areas: TAreas; places: TTokenPlace[] | null };
export type TRotation = { old_secret_ends: "now" | "in_a_day"; expires_at: string | null };
/** What a token has set up, and what works on without it. */
export type TGoesOn = { kind: string; id: string; name: string };

export type TTokenRules = { personal_tokens: boolean; longest_days: number | null; agent_sign_in?: boolean };
/** In the refusal `tokens_affected`. */
export type TAffected = { paused: number; shortened: number; ended: number };

type TKnownPerson = { id: string; display_name: string; is_active: boolean };

export type TServiceAccount = {
  id: string;
  name: string;
  purpose: string;
  picture: string | null;
  responsible: TKnownPerson | null;
  state: "active" | "paused";
  made_at: string;
  made_by: TKnownPerson | null;
  /** How many of its tokens are not over. */
  tokens: number;
  last_used_at: string | null;
};
export type TAccountAccess = {
  /** Of the grant. */
  id: string;
  role: TRole;
  place: { kind: TPlaceType; id: string | null; label: string | null };
  can_change: boolean;
  by: { id: string; display_name: string } | null;
  since: string;
};
export type TServiceAccountDetail = TServiceAccount & { access: TAccountAccess[] };
/** What stopped with the account and did not go on with it. Null for what the reader may not know. */
export type TNotStarted = { kind: "automation" | "schedule"; id: string | null; name: string | null };
export type TServiceAccountValues = { name: string; purpose: string; responsible: string };
/** What everybody may know of an account whose work they see. */
export type TServiceAccountName = { id: string; display_name: string; avatar_url: string | null };
