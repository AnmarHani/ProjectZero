// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentType } from "react";
import { DownloadCsvMenuItem } from "./download-csv-item";
import { openDrillDown } from "./drill-drawer";
import {
  AddWidgetToolbar,
  CaptionWidgetMenuItem,
  DeleteWidgetMenuItem,
  DuplicateWidgetMenuItem,
  EditWidgetMenuItem,
} from "./editor/add-card";
import type { TPoint } from "./series";
import { ProjectZeroShareToolbar } from "./share-dialog";
import type { TCard, TCardResult, TDashboard, TFilterTree, TDrillItem } from "./types";

/**
 * What later features add to a dashboard, one line each: the editor, sharing, the list behind a number, the export.
 * Every entry decides for itself whether the person may use it, and draws nothing when not.
 */

export type TToolbarProps = { dashboard: TDashboard };

/** Buttons in the header, and those above the widgets while they are edited. */
export const DASHBOARD_TOOLBAR: {
  key: string;
  placement: "always" | "create";
  Item: ComponentType<TToolbarProps>;
}[] = [
  { key: "share", placement: "always", Item: ProjectZeroShareToolbar },
  { key: "add-widget", placement: "create", Item: AddWidgetToolbar },
];

export type TCardMenuProps = {
  dashboard: TDashboard;
  card: TCard;
  result: TCardResult | undefined;
  visitFilters?: TFilterTree;
  month?: string;
};

/** Entries of a widget's menu (propel's `MenuItem`), after "Show as a table". */
export const CARD_MENU: {
  key: string;
  Item: ComponentType<TCardMenuProps>;
  show?: (props: TCardMenuProps) => boolean;
}[] = [
  { key: "edit-widget", Item: EditWidgetMenuItem, show: ({ dashboard }) => dashboard.can_edit },
  {
    key: "caption",
    Item: CaptionWidgetMenuItem,
    show: ({ dashboard, card }) =>
      dashboard.can_edit && !["text", "group", "task_list", "calendar"].includes(card.kind),
  },
  { key: "duplicate-widget", Item: DuplicateWidgetMenuItem, show: ({ dashboard }) => dashboard.can_edit },
  { key: "download-csv", Item: DownloadCsvMenuItem, show: ({ card }) => card.kind !== "text" },
  { key: "delete-widget", Item: DeleteWidgetMenuItem, show: ({ dashboard }) => dashboard.can_edit },
];

/** A figure, bar, point, slice or table cell that was chosen. `point` is empty for the figure of a number. */
export type TCardClick = TCardMenuProps & {
  /** As the widget shows it, also when it was written automatically. */
  title?: string;
  point?: Pick<TPoint, "key" | "name" | "isOther">;
  empty?: boolean;
  item?: TDrillItem;
};

/** What a click on a figure does. The first that returns true has taken it. */
export const CARD_CLICK: ((click: TCardClick) => boolean)[] = [openDrillDown];
