// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "react-router";
import { Drawer, DrawerPanel } from "@makeplane/propel/components/drawer";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { IconButton as IconButtonElement } from "@makeplane/propel/elements/icon-button";
import { ArrowExpandOutline, ArrowNarrowRightOutline } from "@makeplane/propel/icons";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import { OrgdeskRequestActions, OrgdeskRequestBar } from "./actions";
import { OrgdeskRequestView } from "./request-view";
import { useRequest } from "./use-request";
import { requestHref } from "./which-item";

type Props = { number: string; onClose: () => void };

/** A request beside the list it was opened from, in the place of Plane's peek of a work item. */
export function OrgdeskRequestPanel({ number, onClose }: Props) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { request, isMissing, error, retry } = useRequest(number);
  const [container, setContainer] = useState<HTMLElement | null>(null);
  // It is there once the page is drawn.
  useEffect(() => setContainer(document.getElementById("full-screen-portal")), []);
  if (!container) return null;

  const content = () => {
    if (request) return <OrgdeskRequestView request={request} />;
    if (isMissing) return <EmptyStateDetailed align="center" title={t("od-requests:missing")} />;
    if (error) return <CouldNotLoad title={t("od-requests:could_not_load_one")} retry={retry} />;
    return (
      <Loader className="flex flex-col gap-6">
        <Loader.Item width="80px" height="16px" />
        <Loader.Item width="70%" height="28px" />
        <Loader.Item height="32px" />
        <Loader.Item width="50%" height="20px" />
        <Loader.Item width="60%" height="20px" />
        <Loader.Item width="40%" height="20px" />
      </Loader>
    );
  };

  return (
    <Drawer
      open
      swipeDirection="right"
      onOpenChange={(_open, { reason, event, cancel }) => {
        const isOnRow = event.target instanceof Element && event.target.closest("[data-request-row]");
        // Another row of the list changes what the panel shows.
        if (reason === "focus-out" || (reason === "outside-press" && isOnRow)) cancel();
        else onClose();
      }}
    >
      <DrawerPanel variant="inline" side="end" size="md" container={container} aria-label={request?.name ?? number}>
        <div className="-mx-4 -mt-3 flex shrink-0 items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <IconButton
              variant="ghost"
              size="md"
              aria-label={t("common.close_peek_view")}
              onClick={onClose}
              icon={<Icon icon={<ArrowNarrowRightOutline className="rtl:rotate-180" />} />}
            />
            {request && (
              <Tooltip label={t("od-requests:open_as_page")}>
                <IconButtonElement
                  variant="ghost"
                  size="md"
                  aria-label={t("od-requests:open_as_page")}
                  render={<Link href={requestHref(workspaceSlug, number)} />}
                >
                  <Icon icon={ArrowExpandOutline} />
                </IconButtonElement>
              </Tooltip>
            )}
          </div>
          {request && <OrgdeskRequestActions request={request} />}
        </div>
        <div className="vertical-scrollbar -mx-8 scrollbar-md min-h-0 flex-1 overflow-y-auto px-8">{content()}</div>
        {request && (
          <div className="-mx-8 -mt-6 -mb-7 shrink-0 empty:hidden">
            <OrgdeskRequestBar request={request} />
          </div>
        )}
      </DrawerPanel>
    </Drawer>
  );
}
