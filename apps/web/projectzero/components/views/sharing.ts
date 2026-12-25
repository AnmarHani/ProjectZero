/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { EViewAccess } from "@plane/types";
import type { IProjectView, TViewSharing } from "@plane/types";
import type { TEntry } from "../../services/access.service";

export type TSharingValue = { sharing: TViewSharing["sharing"]; audience: TEntry[] };
type TView = { access?: EViewAccess; pz?: TViewSharing };

export const sharingOf = (view?: TView | null) =>
  view?.pz?.sharing ?? (view?.access === EViewAccess.PUBLIC ? "everyone" : "private");

/** Only an owner sees the saved entries. A new view never inherits access from the source of a copy. */
export function fromView(view?: TView | null): TSharingValue {
  const pz = view?.pz;
  const sharing = sharingOf(view);
  const audience =
    sharing === "audience" && pz?.is_mine
      ? pz.audience.map(({ kind, id, label }) => ({ kind, id, label: label ?? "" }))
      : [];
  return { sharing, audience };
}

/** A null result blocks submission. Omit sharing entirely on edits by someone other than the owner. */
export function toPayload({ sharing, audience }: TSharingValue, view?: TView | null): { pz?: TViewSharing } | null {
  if (view?.pz && !view.pz.is_mine) return {};
  if (sharing !== "audience") return { pz: { sharing, audience: [] } };
  if (!audience.length) return null;
  const entries: TViewSharing["audience"] = [];
  for (const { kind, id } of audience) {
    if (!id || (kind !== "person" && kind !== "team" && kind !== "department")) return null;
    entries.push({ kind, id });
  }
  return { pz: { sharing, audience: entries } };
}

export function canDeleteView(view: TView | undefined, fallback: boolean) {
  if (!view) return false;
  return view.pz ? !!(view.pz.can_change && view.pz.can_delete) : fallback;
}

export function canUpdateViewSettings(view: TView | null | undefined, fallback: boolean) {
  return !!view && !view.pz?.filters_limited && (view.pz?.can_change ?? fallback);
}

type TSettings = Pick<IProjectView, "rich_filters" | "display_filters" | "display_properties">;

/** Redacted settings are incomplete. Sending even the form defaults would replace the saved originals. */
export function settingsPayload(view: TView | null | undefined, form: TSettings): Partial<TSettings> {
  if (view?.pz?.filters_limited) return {};
  const { rich_filters, display_filters, display_properties } = form;
  return { rich_filters, display_filters, display_properties };
}
