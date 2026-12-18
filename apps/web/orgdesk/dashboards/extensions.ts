// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import { OrgdeskExportPdfToolbar } from "./export-pdf/toolbar";
import type { TPoint } from "./series";
import type { TCard, TCardResult, TDashboard } from "./types";

/**
 * What later features add to a dashboard, one line each: the editor, sharing, the list behind a number, the export.
 * Every entry decides for itself whether the person may use it, and draws nothing when not.
 */

export type TToolbarProps = { dashboard: TDashboard };

/** Buttons in the dashboard's header, before "Refresh". */
export const DASHBOARD_TOOLBAR: { key: string; Item: ComponentType<TToolbarProps> }[] = [
  { key: "export-pdf", Item: OrgdeskExportPdfToolbar },
];

export type TCardMenuProps = { dashboard: TDashboard; card: TCard; result: TCardResult | undefined };

/** Entries of a widget's menu (propel's `MenuItem`), after "Show as a table". */
export const CARD_MENU: { key: string; Item: ComponentType<TCardMenuProps> }[] = [];

/** A figure, bar, point or slice that was chosen. `point` is empty for the figure of a number. */
export type TCardClick = TCardMenuProps & { point?: TPoint };

/** What a click on a figure does. The first that returns true has taken it. */
export const CARD_CLICK: ((click: TCardClick) => boolean)[] = [];
