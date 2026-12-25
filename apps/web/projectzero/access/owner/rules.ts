// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { sortBy } from "lodash-es";
import type { TMemberRow } from "@/projectzero/services/people.service";

export const MANAGE_ADMINS = "org.admins.manage";

/** Normal role changes never appoint an owner, even when performed by the current owner. */
export const mayAssign = (key: string | null, manageAdmins: boolean) =>
  key !== "owner" && (key !== "admin" || manageAdmins);

type Role = { key: string | null; permissions: string[] };

/** A custom role with all the permissions of Admin carries the same restrictions. */
export function mayManageRole(role: Role, manageAdmins: boolean, catalogue: Role[]) {
  if (!mayAssign(role.key, manageAdmins) || role.permissions.includes(MANAGE_ADMINS)) return false;
  if (manageAdmins || role.key) return true;
  const admin = catalogue.find((item) => item.key === "admin");
  return !!admin && !admin.permissions.every((key) => role.permissions.includes(key));
}

export type TCandidate = { id: string; name: string; email: string };

export function candidates(rows: TMemberRow[], currentId: string): TCandidate[] {
  const people = rows
    .filter(
      ({ member, is_active, pz }) =>
        member.id !== currentId && !member.is_bot && is_active !== false && !pz.deactivated_at
    )
    .map(({ member }) => ({
      id: member.id,
      name: member.display_name || [member.first_name, member.last_name].filter(Boolean).join(" "),
      email: member.email ?? "",
    }));
  return sortBy(
    people,
    (person) => person.name.toLowerCase(),
    (person) => person.email.toLowerCase()
  );
}

export const personLabel = (person: TCandidate) => [person.name, person.email].filter(Boolean).join(" · ");

export type TTransfer = { user_id: string; confirm: true; reason?: string };

/** A confirmation belongs to one specific active recipient. */
export function transferBody(
  person: TCandidate | undefined,
  confirmedId: string | null,
  reason: string
): TTransfer | null {
  const note = reason.trim();
  if (!person || person.id !== confirmedId || note.length > 500) return null;
  return { user_id: person.id, confirm: true, ...(note ? { reason: note } : {}) };
}
