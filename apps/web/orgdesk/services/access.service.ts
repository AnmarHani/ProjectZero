// SPDX-License-Identifier: AGPL-3.0-only

import type { TName } from "./me.service";
import { OdApiService } from "./od-api.service";

/**
 * A line of a list of people: "everyone", a person, a group or a department. In an approval step it can also be one of
 * `APPROVER_ROLES`, with its key as the ID.
 */
export type TEntry = {
  kind: "everyone" | "person" | "group" | "department" | "role";
  id?: string | null;
  label: string;
};
export const APPROVER_ROLES = ["requester_manager", "department_manager"] as const;
export type TEntryKind = TEntry["kind"];

/** A group or a department with the IDs of its active members. */
export type TAudienceOption = TEntry & { kind: "group" | "department"; id: string; members: string[] };

/** As the server takes it: "everyone" has no ID, and nobody sends a label. */
export const toBody = (entries: TEntry[]): Pick<TEntry, "kind" | "id">[] =>
  entries.map(({ kind, id }) => (id ? { kind, id } : { kind }));

export type TPlaceType = "organization" | "department" | "project";
export type TPlace = { organization: true } | { department: string } | { project: string };
/** A place by name. */
export type TPlaceOption = { kind: TPlaceType; id?: string; label: string };
export const placeOf = ({ kind, id }: TPlaceOption) => ({ [kind]: id ?? true }) as TPlace;

/** A built-in role has a `key`. Only a role for projects has a `tier`, which is its level in Plane. */
export type TRole = { id: string; key: string | null; name: TName };
export type TRoleRow = TRole & {
  place_type: TPlaceType;
  is_builtin: boolean;
  tier: number | null;
  permissions: string[];
};
export type TRoleValues = {
  name: Omit<TName, "label">;
  place_type: TPlaceType;
  tier: number | null;
  permissions: string[];
};
/** What a role for one type of place can hold. One with a `tier` comes with that level and cannot be chosen. */
export type TPermission = { key: string; place_type: TPlaceType; tier: number | null };

export type TGrant = {
  id: string;
  role: TRole;
  audience: TEntry[];
  by: { id: string; display_name: string } | null;
  since: string;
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
export type TProjectAccess = { results: { id: string; member: string; od: TWaysIn }[]; audiences: TGrant[] };

const ofProject = (slug: string, projectId: string) => `/api/workspaces/${slug}/projects/${projectId}/members/`;

class AccessService extends OdApiService {
  /** Every role, and everything that a role can hold. */
  catalogue = () =>
    this.call<{ results: TRoleRow[]; meta: { permissions: TPermission[] } }>("get", "/roles/").then(
      ({ results, meta }) => ({ roles: results, permissions: meta.permissions })
    );
  createRole = (values: TRoleValues) => this.call<TRoleRow>("post", "/roles/", values);
  changeRole = (id: string, { name, tier, permissions }: TRoleValues, reason?: string) =>
    this.call<TRoleRow>("patch", `/roles/${id}/`, { name, tier, permissions, reason });

  places = () => this.call<{ results: TPlaceOption[] }>("get", "/places/").then(({ results }) => results);
  grants = (place: TPlace) =>
    this.call<{ results: TGrant[] }>("get", `/grants/?place=${encodeURIComponent(JSON.stringify(place))}`).then(
      ({ results }) => results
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

  /** A person, or one group, department or everyone. */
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
