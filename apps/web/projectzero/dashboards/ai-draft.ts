// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { isEqual } from "lodash-es";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { dashboardService } from "./dashboard.service";
import { DEFAULT_CARD_SIZE } from "./editor/spec";
import { place } from "./grid/layout";
import type { TCardKind, TCardSpec, TDashboard } from "./types";

export type TDraftWidget = { title: string; kind: TCardKind; spec: TCardSpec };
export type TDraft = { title: string; widgets: TDraftWidget[]; warnings: string[] };
export type TDraftRequest = {
  prompt: string;
  mode: "dashboard" | "widget";
  scope?: { project_id: string } | { department_id: string };
  dashboard_id?: string;
};

export function draftRequest(prompt: string, scope: string, dashboardId?: string): TDraftRequest {
  const [kind, id] = scope.split(":");
  return {
    prompt: prompt.trim(),
    ...(dashboardId ? { mode: "widget", dashboard_id: dashboardId } : { mode: "dashboard" }),
    ...(id && { scope: kind === "project" ? { project_id: id } : { department_id: id } }),
  };
}

// The preview shares the ordinary card renderer without borrowing any other dashboard's data.
export const emptyBoard: TDashboard = {
  id: "",
  name: { en: "", ar: "", label: "" },
  project: null,
  ready_made: null,
  owner: null,
  sharing: { view: [], edit: [] },
  is_mine: true,
  can_edit: false,
  is_shared: false,
  owner_gone: false,
  updated_at: "",
  version: 0,
  cards: [],
  filters: {},
};

export type TProgress = { board: TDashboard; saved: number };
type SaveApi = Pick<typeof dashboardService, "create" | "one" | "addCard">;

/** Remember acknowledged writes. A retry reads the board first in case the last card's reply was lost. */
export async function saveDraft(
  api: SaveApi,
  draft: TDraft,
  locale: string,
  existing?: TDashboard,
  retry?: TProgress,
  signal?: AbortSignal
): Promise<{ board: TDashboard; saved: number; error?: TPzError }> {
  signal?.throwIfAborted();
  const name = draft.title.trim();
  const names = locale === "ar" ? { en: "", ar: name } : { en: name, ar: "" };
  let board = retry?.board ?? existing ?? (await api.create(names));
  let saved = retry?.saved ?? 0;
  try {
    signal?.throwIfAborted();
    if (retry) {
      const known = new Set(board.cards.map(({ id }) => id));
      board = await api.one(board.id);
      const next = draft.widgets[saved];
      if (
        board.cards.some(
          (card) =>
            !known.has(card.id) &&
            card.kind === next.kind &&
            card.title === next.title.trim() &&
            isEqual(card.spec, next.spec)
        )
      )
        saved++;
    }
    for (; saved < draft.widgets.length; saved++) {
      signal?.throwIfAborted();
      const { kind, title, spec } = draft.widgets[saved];
      const { w, h } = DEFAULT_CARD_SIZE[kind];
      const layout = place(
        board.cards.map((card) => ({ id: card.id, ...card.layout })),
        w,
        h
      );
      // oxlint-disable-next-line no-await-in-loop -- each layout and retry position depends on the previous response
      const card = await api.addCard(board.id, { kind, title: title.trim(), spec, layout });
      board = { ...board, cards: [...board.cards, card], version: board.version + 1 };
    }
    return { board, saved };
  } catch (error) {
    signal?.throwIfAborted();
    return { board, saved, error: error as TPzError };
  }
}
