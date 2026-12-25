// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { createContext, useContext } from "react";
import type { KeyedMutator } from "swr";
import type { TWidgetDraft } from "../question-presets";
import type { TCard, TCardKind, TCardResult, TDashboard, TFilterTree } from "../types";

export type TCardPreview = {
  /** Existing card id when editing, or `"__preview__"` when adding a new widget. */
  cardId: string;
  card: TCard;
  result: TCardResult | undefined;
  isLoading: boolean;
  error: string | undefined;
};

export type TDashboardEditorContext = {
  dashboard: TDashboard;
  mutateDashboard: KeyedMutator<TDashboard>;
  visitFilters: TFilterTree;
  setVisitFilters: (next: TFilterTree) => void;
  months: Record<string, string>;
  selectMonth: (cardId: string, month: string) => void;
  /** Without a kind the editor asks first what the person wants to see. */
  openAdd: (kind?: TCardKind, draft?: TWidgetDraft) => void;
  openEdit: (card: TCard) => void;
  requestDelete: (card: TCard) => void;
  isEditorOpen: boolean;
  /** Whoever changes the dashboard says how to put it back. Only the last change can be undone. */
  rememberUndo: (putBack: () => Promise<unknown>) => void;
  undo: (() => void) | null;
};

export const DashboardEditorContext = createContext<TDashboardEditorContext | null>(null);

export const useDashboardEditor = () => useContext(DashboardEditorContext);
