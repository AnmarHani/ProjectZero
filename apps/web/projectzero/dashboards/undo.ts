// SPDX-License-Identifier: AGPL-3.0-only

import { dashboardService } from "./dashboard.service";
import type { TCard, TDashboard } from "./types";

const groupsOf = ({ cards }: TDashboard) => cards.filter(({ kind }) => kind === "group");

/** Adds a widget that was deleted, to the section where it stood. It gets a new id, as the old one is gone. */
export async function addAgain(before: TDashboard, { id, kind, title, spec, layout }: TCard) {
  const added = await dashboardService.addCard(before.id, { kind, title, spec, layout });
  const group = groupsOf(before).find(({ spec: { members } }) => members?.includes(id));
  if (!group) return;
  const members = group.spec.members?.map((member) => (member === id ? added.id : member));
  await dashboardService.updateCard(before.id, group.id, { spec: { ...group.spec, members } });
}

/** Puts every section back as it was, and takes away the one that was made since. */
export async function regroup(before: TDashboard, created: TCard | null) {
  if (created) await dashboardService.deleteCard(before.id, created.id);
  // One after the other: a widget has to leave one section before it can stand in the next.
  for (const { id, title, spec } of groupsOf(before))
    // oxlint-disable-next-line no-await-in-loop
    await dashboardService.updateCard(before.id, id, { title, spec });
}
