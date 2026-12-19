// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import { DownloadCsvMenuItem } from "./download-csv-item";
import { openDrillDown } from "./drill-drawer";
import { OrgdeskExportPdfToolbar } from "./export-pdf/toolbar";
import type { TPoint } from "./series";
import { OrgdeskShareToolbar } from "./share-dialog";
import type { TCard, TCardResult, TDashboard, TFilterTree } from "./types";

/**
 * What later features add to a dashboard, one line each: the editor, sharing, the list behind a number, the export.
 * Every entry decides for itself whether the person may use it, and draws nothing when not.
 */

export type TToolbarProps = { dashboard: TDashboard };

/** Buttons in the dashboard's header, before "Refresh". */
export const DASHBOARD_TOOLBAR: { key: string; Item: ComponentType<TToolbarProps> }[] = [
  { key: "share", Item: OrgdeskShareToolbar },
  { key: "export-pdf", Item: OrgdeskExportPdfToolbar },
];

export type TCardMenuProps = {
  dashboard: TDashboard;
  card: TCard;
  result: TCardResult | undefined;
  visitFilters?: TFilterTree;
};

/** Entries of a widget's menu (propel's `MenuItem`), after "Show as a table". */
export const CARD_MENU: {
  key: string;
  Item: ComponentType<TCardMenuProps>;
  show?: (props: TCardMenuProps) => boolean;
}[] = [{ key: "download-csv", Item: DownloadCsvMenuItem, show: ({ card }) => card.kind !== "text" }];

/** A figure, bar, point, slice or table cell that was chosen. `point` is empty for the figure of a number. */
export type TCardClick = TCardMenuProps & { point?: TPoint; empty?: boolean };

/** What a click on a figure does. The first that returns true has taken it. */
export const CARD_CLICK: ((click: TCardClick) => boolean)[] = [openDrillDown];
