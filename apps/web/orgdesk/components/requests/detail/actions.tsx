// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import type { ComponentType } from "react";
import { useParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import type { IconGlyph } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { BlockingOutline, EditOutline, LinkOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { copyUrlToClipboard } from "@plane/utils";
import { OrgdeskDecision } from "../approvals/decision-bar";
import { openNewRequest } from "../new-request/open";
import { RESOLVE_ACTIONS } from "../resolve/actions";
import type { TRequestAction, TRequestDetail } from "../types";
import { CancelDialog } from "./cancel-action";
import { useRequestCommand } from "./use-request";
import { requestHref } from "./which-item";

export type TRequestDialogProps = { request: TRequestDetail; onClose: () => void };

type TCommand = {
  key: TRequestAction;
  /** The key of its text. */
  label: string;
  icon: IconGlyph;
  isDanger?: boolean;
  /** What the person is here to do. */
  isMain?: boolean;
  /** Without this other key it stands in the menu. */
  onlyWith?: TRequestAction;
  /** Another key that does the same and more. */
  unless?: TRequestAction;
  place: "button" | "menu";
} & (
  | { run: (request: TRequestDetail) => unknown }
  /** Asks something first. It is open until it calls `onClose`. */
  | { Dialog: ComponentType<TRequestDialogProps> }
);

type TBarProps = {
  request: TRequestDetail;
  /** The bar has done its work and goes. Called before the request is loaded again. */
  onDone?: () => unknown;
};
type TBar = { key: TRequestAction; place: "bar"; Component: ComponentType<TBarProps> };

/**
 * What the keys of `od.actions` look like. A key that is not here is not shown. The first two buttons are buttons, the
 * others go into the menu. A bar stays at the bottom edge of the panel and the page.
 */
export const REQUEST_ACTIONS: (TCommand | TBar)[] = [
  {
    key: "edit",
    place: "button",
    label: "od-requests:edit",
    icon: EditOutline,
    unless: "resubmit",
    run: ({ id }) => openNewRequest({ requestId: id }),
  },
  ...RESOLVE_ACTIONS,
  {
    key: "resubmit",
    place: "button",
    label: "od-approvals:again",
    icon: EditOutline,
    isMain: true,
    run: ({ id }) => openNewRequest({ requestId: id, isAgain: true }),
  },
  { key: "decide", place: "bar", Component: OrgdeskDecision },
  {
    key: "cancel",
    place: "menu",
    label: "od-requests:cancel.action",
    icon: BlockingOutline,
    isDanger: true,
    Dialog: CancelDialog,
  },
];

/** The buttons and the menu in the header of the panel and of the page. */
export function OrgdeskRequestActions({ request }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const command = useRequestCommand();
  const [asking, setAsking] = useState<TCommand | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const [runningKey, setRunningKey] = useState<string | null>(null);

  const { actions } = request.od;
  const commands = REQUEST_ACTIONS.filter((action) => action.place !== "bar").filter(
    ({ key, unless }) => actions.includes(key) && !(unless && actions.includes(unless))
  );
  const isButton = ({ place, onlyWith }: TCommand) => place === "button" && (!onlyWith || actions.includes(onlyWith));
  const buttons = commands.filter(isButton).slice(0, 2);
  const inMenu = commands.filter((action) => !buttons.includes(action));

  const start = async (action: TCommand) => {
    if ("Dialog" in action) return setAsking(action);
    setRunningKey(action.key);
    await command(() => action.run(request));
    setRunningKey(null);
  };

  const stopAsking = () => {
    setAsking(null);
    // The button that asked may be gone, and the keyboard must not start again at the top of the page.
    setTimeout(() => document.activeElement === document.body && box.current?.focus());
  };

  const copyLink = async () => {
    await copyUrlToClipboard(requestHref(workspaceSlug, request.od.number));
    setToast({
      type: "success",
      title: t("common.link_copied"),
      message: t("common.link_copied_to_clipboard"),
    });
  };

  return (
    <div ref={box} tabIndex={-1} className="flex items-center gap-2 outline-none">
      <Tooltip label={t("common.actions.copy_link")}>
        <IconButton
          variant="secondary"
          size="md"
          showTooltip={false}
          aria-label={t("common.actions.copy_link")}
          onClick={() => void copyLink()}
          icon={<Icon icon={LinkOutline} />}
        />
      </Tooltip>
      {buttons.map((action) => (
        <Button
          key={action.key}
          size="md"
          variant={action.isMain ? "primary" : "secondary"}
          stretch="auto"
          icon={<Icon icon={action.icon} />}
          label={t(action.label)}
          loading={runningKey === action.key}
          onClick={() => void start(action)}
        />
      ))}
      {inMenu.length > 0 && (
        <Menu>
          <MenuTrigger
            render={
              <IconButton
                variant="secondary"
                size="md"
                aria-label={t("aria_labels.common.more_actions")}
                icon={<Icon icon={MoreHorizontalOutline} />}
              />
            }
          />
          <MenuContent side="bottom" align="end">
            {inMenu.map((action) => (
              <MenuItem
                key={action.key}
                variant={action.isDanger ? "danger" : undefined}
                icon={<Icon icon={action.icon} />}
                label={t(action.label)}
                onClick={() => void start(action)}
              />
            ))}
          </MenuContent>
        </Menu>
      )}
      {asking && "Dialog" in asking && <asking.Dialog request={request} onClose={stopAsking} />}
    </div>
  );
}

/** Give it the ID of the request as its `key`. */
export function OrgdeskRequestBar({ request, onDone }: TBarProps) {
  const bars = REQUEST_ACTIONS.filter((action) => action.place === "bar");
  const allowed = bars.map(({ key }) => key).filter((key) => request.od.actions.includes(key));
  const [shown, setShown] = useState(allowed);
  if (allowed.some((key) => !shown.includes(key))) setShown([...shown, ...allowed]);
  // One that was there stays until another request opens, because it may have to say what came between.
  return bars.map(
    ({ key, Component }) => shown.includes(key) && <Component key={key} request={request} onDone={onDone} />
  );
}
