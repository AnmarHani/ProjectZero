// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router";
import { Toggle } from "@makeplane/propel/components/toggle";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { ListLayoutLoader } from "@/components/ui/loader/layouts/list-layout-loader";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import { ListGroup } from "@/orgdesk/components/list-group";
import { approvalService } from "@/orgdesk/services/approval.service";
import { OrgdeskRequestPanel } from "../detail/request-panel";
import { useOpenRequest } from "../detail/use-open-request";
import { useForgetRequest } from "../detail/use-request";
import { requestHref } from "../detail/which-item";
import { LoadMore } from "../list/load-more";
import { useRequestPages } from "../list/use-request-pages";
import { RequestStatusIcon } from "../status-chip";
import { OrgdeskApprovalRow } from "./approval-row";
import { nextAfter } from "./next";

/** What waits for the person's decision, or what they decided, and the open request beside it. */
export function ApprovalsTab() {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const [which, setWhich] = useState<"waiting" | "decided">("waiting");
  const { rows, error, reload, ...more } = useRequestPages(which, approvalService[which]);
  const { number: openNumber, open, close } = useOpenRequest();
  const forget = useForgetRequest();
  const [isFolded, setIsFolded] = useState(false);

  const list = useRef<HTMLDivElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    // The row that had the focus before may be gone with the decision.
    if (wasOpen.current && !openNumber && document.activeElement === document.body) list.current?.focus();
    wasOpen.current = !!openNumber;
  }, [openNumber]);

  const goOn = async () => {
    const before = rows ?? [];
    const decided = before.find(({ od }) => od.number === openNumber);
    const next = nextAfter(before, decided?.id ?? "", await reload());
    if (next) void open(next.od.number);
    else void close();
    if (openNumber) void forget(openNumber);
  };

  const content = () => {
    if (!rows && error) return <CouldNotLoad title={t("od-requests:could_not_load")} retry={reload} />;
    if (!rows) return <ListLayoutLoader />;
    if (rows.length === 0)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey="work-item"
          assetClassName="size-40"
          title={t(`od-approvals:tab.${which}.empty`)}
          description={which === "waiting" ? t("od-approvals:tab.waiting.empty_text") : undefined}
        />
      );
    const name = t(`od-approvals:tab.${which}.group`);
    return (
      <>
        <ListGroup
          name={name}
          heading={
            <>
              {which === "waiting" && <RequestStatusIcon status="waiting_for_approval" className="size-4" />}
              <span className="truncate text-body-sm-medium text-primary">{name}</span>
              <span className="text-body-xs-medium text-tertiary">{rows.length}</span>
            </>
          }
          isExpanded={!isFolded}
          onToggle={() => setIsFolded(!isFolded)}
        >
          {rows.map((row) => (
            <OrgdeskApprovalRow
              key={row.od.assignment.id}
              row={row}
              href={requestHref(workspaceSlug, row.od.number)}
              isOpen={row.od.number === openNumber}
              onOpen={() => void open(row.od.number)}
            />
          ))}
        </ListGroup>
        <LoadMore {...more} />
      </>
    );
  };

  return (
    <div className="flex size-full flex-col overflow-hidden">
      <Row className="flex shrink-0 items-center justify-between gap-3 border-b border-subtle py-1.5">
        <p className="text-caption-md-regular text-tertiary">{t(`od-approvals:tab.${which}.order`)}</p>
        <Toggle
          size="sm"
          label={t("od-approvals:tab.filter")}
          pressed={which === "decided"}
          onPressedChange={(isPressed) => setWhich(isPressed ? "decided" : "waiting")}
        />
      </Row>
      <div
        ref={list}
        role="group"
        aria-label={t("od-requests:tab.approvals")}
        data-request-list
        tabIndex={-1}
        className="vertical-scrollbar scrollbar-lg min-h-0 flex-1 overflow-y-auto outline-none"
      >
        {content()}
      </div>
      {openNumber && <OrgdeskRequestPanel number={openNumber} onClose={() => void close()} onDone={goOn} />}
    </div>
  );
}
