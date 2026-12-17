// SPDX-License-Identifier: AGPL-3.0-only

import type { TName } from "./me.service";
import { OdApiService } from "./od-api.service";

/** A line of a list of people: "everyone", a person, a group or a department. */
export type TEntry = { kind: "everyone" | "person" | "group" | "department"; id?: string | null; label: string };
export type TEntryKind = TEntry["kind"];

/** A group or a department with the IDs of its active members. */
export type TAudienceOption = TEntry & { kind: "group" | "department"; id: string; members: string[] };

/** As the server takes it: "everyone" has no ID, and nobody sends a label. */
export const toBody = (entries: TEntry[]): Pick<TEntry, "kind" | "id">[] =>
  entries.map(({ kind, id }) => (id ? { kind, id } : { kind }));

export type TPlaceType = "organization" | "department" | "project";
/** A built-in role has a `key`. Only a role for projects has a `tier`, which is its level in Plane. */
export type TRole = { id: string; key: string | null; name: TName };
export type TRoleRow = TRole & { place_type: TPlaceType; is_builtin: boolean; tier: number | null };

export type TGrant = {
  id: string;
  role: TRole;
  audience: TEntry[];
  by: { id: string; display_name: string } | null;
  since: string;
};

/** Each role of a person in a project, and the way they came by it. `role` is an ID. */
export type TWaysIn = { roles: TRole[]; via: (TEntry & { role: string })[] };
export type TProjectAccess = { results: { id: string; member: string; od: TWaysIn }[]; audiences: TGrant[] };

const ofProject = (slug: string, projectId: string) => `/api/workspaces/${slug}/projects/${projectId}/members/`;

class AccessService extends OdApiService {
  roles = (placeType: TPlaceType) =>
    this.call<{ results: TRoleRow[] }>("get", `/roles/?place_type=${placeType}`).then(({ results }) => results);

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
