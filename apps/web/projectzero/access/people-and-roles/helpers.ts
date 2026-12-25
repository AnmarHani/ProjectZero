// SPDX-License-Identifier: AGPL-3.0-only

import { sortBy } from "lodash-es";
import type { TGrantEntry, TGrantRow, TPlace, TPlaceOption, TPlaceType } from "@/projectzero/services/access.service";
import type { TMe } from "@/projectzero/services/me.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { mayAssign } from "../owner/rules";
import type { TGrantRole } from "./grants.service";

/** Target place opened in the "People and roles" window or embedded panel. */
export type TPlaceTarget = {
  kind: TPlaceType;
  id?: string;
  label?: string;
  /** Distinguishes a list from a project for clearer wording; the API uses `kind: "project"` for both. */
  displayKind?: "list";
  /** Optional link to the Approval tab of a request type when opened outside its builder. */
  approvalStepsHref?: string;
};

export const placeOf = ({ kind, id }: TPlaceTarget): TPlace =>
  kind === "organization" ? { organization: true } : ({ [kind]: id ?? "" } as TPlace);

export const placeCacheKey = ({ kind, id }: TPlaceTarget) => `${kind}:${id ?? ""}`;

export const placeTargetFrom = (place: TPlaceOption, fallbackLabel?: string): TPlaceTarget => ({
  kind: place.kind,
  id: place.id,
  label: place.label ?? fallbackLabel,
});

/** Whether the signed-in person may open and manage access at `place`. */
export const canDecideAt = (me: TMe | undefined, place: TPlaceTarget): boolean => {
  if (!me) return false;
  const { organization, departments, folders, projects, types } = me.permissions;
  if (organization.includes("org.access.manage")) return true;
  if (place.kind === "organization" || !place.id) return false;
  switch (place.kind) {
    case "department":
      return !!departments[place.id]?.includes("dept.access.grant");
    case "folder":
      return !!folders?.[place.id]?.includes("dept.access.grant");
    case "type":
      return !!types?.[place.id]?.includes("dept.access.grant");
    case "project":
      return !!projects[place.id]?.includes("project.access.grant");
  }
};

/** Immediate parent place that has a visible label, for the lead sentence. */
export const parentPlaceOf = (above: TPlaceOption[]): TPlaceOption | null => {
  const first = above[0];
  if (!first || first.kind === "organization" || !first.label) return null;
  return first;
};

/** Places that hold request types (or are one), where `opens_requests: false` should be flagged. */
export const holdsRequestTypes = (kind: TPlaceType, parent?: TPlaceType): boolean =>
  kind === "department" || (kind === "folder" && parent !== "organization") || kind === "type";

/** Translation key for the lead sentence under the window heading. */
export const leadKeyOf = (target: TPlaceTarget, parent: TPlaceOption | null): string => {
  if (target.kind === "project" && target.displayKind === "list") return parent ? "list_in" : "list";
  if (target.kind === "folder") return parent ? "folder_in" : "folder";
  if (target.kind === "project") return parent ? "project_in" : "project";
  if (target.kind === "type") return parent ? "type_in" : "type";
  return target.kind;
};

/** Preferred default role in the Add row: Reader when offered, else the first allowed role. */
export const defaultRoleId = (roles: TGrantRole[]): string | null =>
  (roles.find(({ key }) => key === "reader") ?? roles[0])?.id ?? null;

/** Separates the pinned department default grant from the regular grants table. */
export const splitDefaultGrant = (rows: TGrantRow[]): { defaultGrant: TGrantRow | null; rest: TGrantRow[] } => {
  const defaultGrant = rows.find(({ source }) => source.kind === "default") ?? null;
  const rest = defaultGrant ? rows.filter((row) => row !== defaultGrant) : rows;
  return { defaultGrant, rest };
};

/** Non-admin roles allowed as a department's default role for its members. */
export const assignableDefaultRoles = (roles: TGrantRole[]): TGrantRole[] =>
  roles.filter(({ key }) => mayAssign(key, false));

/** Whether "Also add to department members" starts checked for the chosen role. */
export const defaultAddToDepartment = (roleKey: string | null | undefined): boolean =>
  roleKey !== "requester" && roleKey !== "reader";

export const rowKey = (row: TGrantRow): string =>
  row.id ??
  `${row.source.kind}:${row.source.step?.number ?? ""}:${row.role.key ?? row.role.id ?? ""}:${row.audience.map(({ kind, id, label }) => `${kind}:${id ?? label}`).join(",")}`;

/** Stable key for the entity (person, team, department, everyone, relation, or multi-entry audience) behind a row. */
export const entityKeyOf = (row: TGrantRow): string =>
  sortBy(row.audience.map(({ kind, id, label }) => `${kind}:${id ?? label}`)).join("|");

export type TGroupedGrant = {
  key: string;
  audience: TGrantEntry[];
  grants: TGrantRow[];
  hasDefault: boolean;
};

/**
 * Groups grants that belong to the same person, team, department, or audience onto one row while preserving the
 * server's ordering of both entities (first appearance) and grants within each entity.
 */
export const groupGrantRows = (rows: TGrantRow[]): TGroupedGrant[] => {
  const byKey = new Map<string, TGroupedGrant>();
  for (const row of rows) {
    const key = entityKeyOf(row);
    const existing = byKey.get(key);
    if (existing) {
      existing.grants.push(row);
      if (row.source.kind === "default") existing.hasDefault = true;
      // Preserve a numeric member count if an earlier row lacked one.
      existing.audience = existing.audience.map((entry) => {
        if (typeof entry.detail === "number") return entry;
        const match = row.audience.find(
          (other) => other.kind === entry.kind && (other.id ?? other.label) === (entry.id ?? entry.label)
        );
        return match && typeof match.detail === "number"
          ? { kind: entry.kind, id: entry.id, label: entry.label, detail: match.detail }
          : entry;
      });
    } else {
      byKey.set(key, {
        key,
        audience: row.audience,
        grants: [row],
        hasDefault: row.source.kind === "default",
      });
    }
  }
  return [...byKey.values()];
};

export const audienceNames = (row: Pick<TGrantRow, "audience">): string =>
  row.audience.map(({ label }) => label).join(", ");

/** The one person that a row is about. A service account is none: nobody asks why it has access, and it never becomes
 *  an admin. */
export const singlePersonOf = (row: Pick<TGrantRow, "audience">): (TGrantEntry & { id: string }) | null => {
  if (row.audience.length !== 1) return null;
  const [entry] = row.audience;
  return entry.kind === "person" && entry.id && !entry.service_account ? { ...entry, id: entry.id } : null;
};

const NAMES_PERMISSIONS = new Set([
  "cannot_grant_more_than_you_hold",
  "service_account_gains_too_much",
  "service_account_has_more",
]);

/** Maps `details.permissions` of a refusal into readable labels. */
export const missingPermissionLabels = (refusal: TPzError, translate: (key: string) => string): string[] => {
  const raw = refusal.details.permissions;
  if (!Array.isArray(raw)) return [];
  return raw
    .filter((key): key is string => typeof key === "string")
    .map((key) => {
      const i18nKey = `pz-roles:permission.${key}`;
      const label = translate(i18nKey);
      return label && label !== i18nKey ? label : key;
    });
};

/** Plain refusal text with the names of the permissions that it is about. */
export const refusalMessage = (
  refusal: TPzError,
  fallback: string,
  translate: (key: string) => string,
  formatMissing: (permissions: string) => string
): string => {
  const base = refusal.message || fallback;
  if (!NAMES_PERMISSIONS.has(refusal.code)) return base;
  const missing = missingPermissionLabels(refusal, translate);
  return missing.length > 0 ? `${base} ${formatMissing(missing.join(", "))}` : base;
};
