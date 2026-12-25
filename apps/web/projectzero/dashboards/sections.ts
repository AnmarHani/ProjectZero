// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { sortBy } from "lodash-es";
import type { TCard, TLayoutPlace } from "./types";

/** Keep each ordinary widget in exactly one grid, even during a stale membership update. */
export function dashboardSections(cards: TCard[]) {
  const widgets = cards.filter((card) => card.kind !== "group");
  const groups = sortBy(
    cards.filter((card) => card.kind === "group"),
    (card) => card.layout.y
  );
  const owners = new Map<string, TCard>();
  for (const group of groups) {
    for (const id of group.spec.members ?? []) if (!owners.has(id)) owners.set(id, group);
  }
  return {
    ungrouped: widgets.filter(({ id }) => !owners.has(id)),
    sections: groups.map((group) => ({ group, widgets: widgets.filter(({ id }) => owners.get(id) === group) })),
  };
}

/** Layout changes are local to one grid. Other sections may have unsaved moves in the same debounce window. */
export function mergeMoves(pending: TLayoutPlace[] | null, next: TLayoutPlace[]) {
  const moves = new Map(pending?.map((place) => [place.card, place]));
  for (const place of next) moves.set(place.card, place);
  return [...moves.values()];
}
