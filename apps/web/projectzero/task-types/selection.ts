/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TTaskType, TTaskTypeInput, TTaskTypes } from "../services/task-types.service";

export type TSelection = { projectId: string; typeId: string } | null;

export const selectedType = (selection: TSelection, projectId: string) =>
  selection?.projectId === projectId ? selection.typeId : null;

export function typeInput({ is_milestone, color, ...draft }: TTaskTypeInput): TTaskTypeInput | null {
  const name_en = draft.name_en.trim();
  const name_ar = draft.name_ar.trim();
  return name_en || name_ar ? { name_en, name_ar, is_milestone, color } : null;
}

export function withSavedType(types: TTaskTypes, saved: TTaskType): TTaskTypes {
  const results = types.results.some(({ id }) => id === saved.id)
    ? types.results.map((type) => (type.id === saved.id ? saved : type))
    : [...types.results, saved];
  return { ...types, results };
}

/** Plane created the item already. A failed second write must never re-enter its create flow. */
export async function assignAfterCreate(
  selection: TSelection,
  { projectId, issueId, isDraft }: { projectId: string; issueId: string; isDraft?: boolean },
  assign: (projectId: string, issueId: string, typeId: string) => Promise<unknown>
): Promise<"skipped" | "saved" | "failed"> {
  const typeId = selectedType(selection, projectId);
  if (isDraft || !typeId) return "skipped";
  try {
    await assign(projectId, issueId, typeId);
    return "saved";
  } catch {
    return "failed";
  }
}
