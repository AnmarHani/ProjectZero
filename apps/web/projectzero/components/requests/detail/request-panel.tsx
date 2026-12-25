// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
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
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { ProjectZeroRequestActions, ProjectZeroRequestBar } from "./actions";
import { RequestBanners } from "./request-banners";
import { ProjectZeroRequestView } from "./request-view";
import { useRequest } from "./use-request";
import { requestHref } from "./which-item";

type Props = {
  number: string;
  onClose: () => void;
  /** Goes on to another request, after the person has done here what the list is about. */
  onDone?: () => Promise<void>;
};

/** A request beside the list it was opened from, in the place of Plane's peek of a work item. */
export function ProjectZeroRequestPanel(props: Props) {
  const { number, onClose } = props;
  const { request } = useRequest(number);
  const [container, setContainer] = useState<HTMLElement | null>(null);
  // It is there once the page is drawn.
  useEffect(() => setContainer(document.getElementById("full-screen-portal")), []);
  if (!container) return null;
  return (
    <Drawer
      open
      swipeDirection="right"
      onOpenChange={(_open, { reason, event, cancel }) => {
        const isOn = (what: string) => event.target instanceof Element && !!event.target.closest(what);
        // Another row of the list changes what the panel shows, and the assistant lies beside it. An open field closes
        // before the panel does.
        const isOurs =
          (reason === "outside-press" && isOn("[data-request-row], [data-prevent-outside-click]")) ||
          (reason === "escape-key" && isOn("[data-own-escape]"));
        if (reason === "focus-out" || isOurs) cancel();
        else onClose();
      }}
    >
      <DrawerPanel variant="inline" side="end" size="md" container={container} aria-label={request?.name ?? number}>
        <PanelContent {...props} />
      </DrawerPanel>
    </Drawer>
  );
}

/** The same in a place of its own, such as the one beside the inbox. */
export function ProjectZeroRequestEmbed(props: Props) {
  return (
    <div className="flex h-full flex-col gap-6 px-8 py-7">
      <PanelContent {...props} />
    </div>
  );
}

function PanelContent({ number, onClose, onDone }: Props) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { request, isMissing, error, retry } = useRequest(number);
  const body = useRef<HTMLDivElement>(null);

  const goOn = async () => {
    await onDone?.();
    // The bar with the pressed button goes, and the keyboard stays in the panel.
    body.current?.scrollTo(0, 0);
    body.current?.focus();
  };

  const content = () => {
    if (request) return <ProjectZeroRequestView request={request} />;
    if (isMissing) return <EmptyStateDetailed align="center" title={t("pz-requests:missing")} />;
    if (error) return <CouldNotLoad title={t("pz-requests:could_not_load_one")} retry={retry} />;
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
    <>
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
            <Tooltip label={t("pz-requests:open_as_page")}>
              <IconButtonElement
                variant="ghost"
                size="md"
                aria-label={t("pz-requests:open_as_page")}
                render={<Link href={requestHref(workspaceSlug, number)} />}
              >
                <Icon icon={ArrowExpandOutline} />
              </IconButtonElement>
            </Tooltip>
          )}
        </div>
        {request && <ProjectZeroRequestActions request={request} />}
      </div>
      {request && (
        <div className="-mx-8 shrink-0 empty:hidden">
          <RequestBanners request={request} />
        </div>
      )}
      <div
        ref={body}
        role="group"
        aria-label={request?.name ?? number}
        tabIndex={-1}
        className="assistant-room vertical-scrollbar -mx-8 scrollbar-md min-h-0 flex-1 overflow-y-auto px-8 outline-none"
      >
        {content()}
      </div>
      {request && (
        <div className="-mx-8 -mt-6 -mb-7 shrink-0 empty:hidden">
          <ProjectZeroRequestBar key={request.id} request={request} onDone={goOn} />
        </div>
      )}
    </>
  );
}
