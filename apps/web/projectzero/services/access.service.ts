// SPDX-License-Identifier: AGPL-3.0-only

import type { TName } from "./me.service";
import { PzApiService } from "./pz-api.service";

/**
 * A line of a list of people: "everyone", a person, a team or a department. In an approval step it can also be one of
 * `APPROVER_ROLES`, with its key as the ID.
 */
export type TEntry = {
  kind: "everyone" | "person" | "team" | "department" | "role";
  id?: string | null;
  label: string;
  /** The "person" is an account of a program. */
  service_account?: boolean;
};
/** A line of "People and roles": also "relation", such as the requester's manager, in a row of an approval step. */
export type TGrantEntry = Omit<TEntry, "kind"> & { kind: TEntry["kind"] | "relation"; detail?: number | null };
export const APPROVER_ROLES = ["requester_manager", "department_manager"] as const;
export type TEntryKind = TEntry["kind"];

/** A team or a department with the IDs of its active members. */
export type TAudienceOption = TEntry & { kind: "team" | "department"; id: string; members: string[] };

/** As the server takes it: "everyone" has no ID, and nobody sends a label. */
export const toBody = (entries: TEntry[]): Pick<TEntry, "kind" | "id">[] =>
  entries.map(({ kind, id }) => (id ? { kind, id } : { kind }));

export type TPlaceType = "organization" | "department" | "folder" | "project" | "type";
export type TPlace =
  | { organization: true }
  | { department: string }
  | { folder: string }
  | { project: string }
  | { type: string };
/** A place by name. */
export type TPlaceOption = { kind: TPlaceType; id?: string; label: string };
export const placeOf = ({ kind, id }: TPlaceOption) => ({ [kind]: id ?? true }) as TPlace;

/**
 * A built-in role has a `key`. A role is the same in every place, and holds in everything inside the place where it is
 * given. Its `tier`, its level in Plane's projects, follows from its keys.
 */
export type TRole = { id: string; key: string | null; name: TName };
export type TRoleRow = TRole & {
  is_builtin: boolean;
  tier: number | null;
  permissions: string[];
};
export type TRoleValues = {
  name: Omit<TName, "label">;
  permissions: string[];
};
/**
 * What a role can hold: the kinds of place where it means something, the level in Plane it needs in a project, and
 * whether it counts only on the place where it is given.
 */
export type TPermission = { key: string; acts_on: TPlaceType[]; tier: number | null; direct: boolean };

export type TGrant = {
  id: string;
  role: TRole;
  audience: TEntry[];
  by: { id: string; display_name: string } | null;
  since: string;
};
/** A row of "People and roles": a grant here, the department's default, one from a place above, or a step's approvers. */
export type TGrantRow = Omit<TGrant, "id" | "audience" | "since"> & {
  id: string | null;
  audience: TGrantEntry[];
  source: {
    kind: "here" | "default" | "above" | "step";
    place: TPlaceOption | null;
    step: { number: number; name: TName } | null;
  };
  can_change: boolean;
  opens_requests: boolean;
  since: string | null;
};
export type TPeopleAndRoles = {
  place: TPlaceOption & { above: TPlaceOption[] };
  can: "give"[];
  /** Those the reader may give here, each with what it means on this kind of place. */
  roles: (TRole & { meaning: string })[];
  results: TGrantRow[];
};

/** One way in which a person has access. `label` is null for a place whose name the reader may not know. */
export type TAccessReason = {
  kind: "grant" | "emergency_access";
  grant: string | null;
  place: TPlace;
  label: string | null;
  role: TRole | null;
  via: TEntry | null;
  by: { id: string; display_name: string } | null;
  since: string;
  until: string | null;
};

/** Each role of a person in a project, and the way they came by it. `role` is an ID. */
export type TWaysIn = { roles: TRole[]; via: (TEntry & { role: string })[] };
export type TProjectAccess = { results: { id: string; member: string; pz: TWaysIn }[]; audiences: TGrant[] };

const ofProject = (slug: string, projectId: string) => `/api/workspaces/${slug}/projects/${projectId}/members/`;

class AccessService extends PzApiService {
  /** Every role, and everything that a role can hold. */
  catalogue = () =>
    this.call<{ results: TRoleRow[]; meta: { permissions: TPermission[] } }>("get", "/roles/").then(
      ({ results, meta }) => ({ roles: results, permissions: meta.permissions })
    );
  createRole = (values: TRoleValues) => this.call<TRoleRow>("post", "/roles/", values);
  changeRole = (id: string, { name, permissions }: TRoleValues, reason?: string) =>
    this.call<TRoleRow>("patch", `/roles/${id}/`, { name, permissions, reason });

  places = () => this.call<{ results: TPlaceOption[] }>("get", "/places/").then(({ results }) => results);
  peopleAndRoles = (place: TPlace) =>
    this.call<TPeopleAndRoles>("get", `/grants/?place=${encodeURIComponent(JSON.stringify(place))}`);
  /** The grants on the place itself, which can be changed there. */
  grants = (place: TPlace) =>
    this.peopleAndRoles(place).then(({ results }) =>
      results.filter(
        (row): row is TGrantRow & TGrant => row.id !== null && ["here", "default"].includes(row.source.kind)
      )
    );
  give = (place: TPlace, entry: TEntry, role: string, reason?: string) =>
    this.call<TGrant>("post", "/grants/", { place, audience: toBody([entry]), role, reason });
  explain = (person: string, place: TPlace) =>
    this.call<{ reasons: TAccessReason[] }>(
      "get",
      `/access/explain/?person=${person}&place=${encodeURIComponent(JSON.stringify(place))}`
    ).then(({ reasons }) => reasons);

  revoke = (grantId: string) => this.call<void>("delete", `/grants/${grantId}/`);

  projectAccess = (slug: string, projectId: string) =>
    this.call<TProjectAccess>("get", `${ofProject(slug, projectId)}?audiences=true`);

  /** A person, or one team, department or everyone. */
  addToProject = (slug: string, projectId: string, entry: TEntry, role: string, reason?: string) =>
    this.call<void>("post", ofProject(slug, projectId), {
      ...(entry.kind === "person"
        ? { members: [{ member_id: entry.id, role }] }
        : { audience: toBody([entry])[0], role }),
      reason,
    });

  changeProjectRole = (slug: string, projectId: string, rowId: string, role: string, reason?: string) =>
    this.call<void>("patch", `${ofProject(slug, projectId)}${rowId}/`, { role, reason });
  audienceOptions = () =>
    this.call<{ results: TAudienceOption[] }>("get", "/audience-options/").then(({ results }) => results);
}

export const accessService = new AccessService();
