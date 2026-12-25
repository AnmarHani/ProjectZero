// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router";
import { Toggle } from "@makeplane/propel/components/toggle";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { ListLayoutLoader } from "@/components/ui/loader/layouts/list-layout-loader";
import { QuestionsGroup } from "@/projectzero/automations/questions/group";
import { useQuestions } from "@/projectzero/automations/questions/question";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { ListGroup } from "@/projectzero/components/list-group";
import { dateText } from "@/projectzero/i18n/dates";
import { isolated } from "@/projectzero/i18n/label";
import { AwayBanner } from "@/projectzero/leave/away-banner";
import { approvalService } from "@/projectzero/services/approval.service";
import { ProjectZeroRequestPanel } from "../detail/request-panel";
import { useOpenRequest } from "../detail/use-open-request";
import { useForgetRequest } from "../detail/use-request";
import { requestHref } from "../detail/which-item";
import { LoadMore } from "../list/load-more";
import { useRequestPages } from "../list/use-request-pages";
import { RequestStatusIcon } from "../status-chip";
import { ProjectZeroApprovalRow } from "./approval-row";
import { groupsOf } from "./groups";
import type { TAbsent } from "./groups";
import { nextAfter } from "./next";

/** What waits for the person's decision, or what they decided, and the open request beside it. */
export function ApprovalsTab() {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const [which, setWhich] = useState<"waiting" | "decided">("waiting");
  const { rows, error, reload, ...more } = useRequestPages(which, approvalService[which]);
  const { data: asked = [] } = useQuestions();
  const questions = which === "waiting" ? asked : [];
  const { number: openNumber, open, close } = useOpenRequest();
  const forget = useForgetRequest();
  const [folded, setFolded] = useState<string[]>([]);

  const list = useRef<HTMLDivElement>(null);
  const wasOpen = useRef(false);
  useEffect(() => {
    // The row that had the focus before may be gone with the decision.
    if (wasOpen.current && !openNumber && document.activeElement === document.body) list.current?.focus();
    wasOpen.current = !!openNumber;
  }, [openNumber]);

  const goOn = async () => {
    const before = rows ?? [];
    const decided = before.find(({ pz }) => pz.number === openNumber);
    const next = nextAfter(before, decided?.id ?? "", await reload());
    if (next) void open(next.pz.number);
    else void close();
    if (openNumber) void forget(openNumber);
  };

  const nameOf = (absent: TAbsent) => {
    if (!absent) return t(`pz-approvals:tab.${which}.group`);
    const name = isolated(absent.display_name);
    if (!absent.until) return t("pz-approvals:tab.waiting.for_open", { name });
    return t("pz-approvals:tab.waiting.for", { name, date: isolated(dateText(absent.until, currentLocale)) });
  };

  const content = () => {
    if (!rows && error) return <CouldNotLoad title={t("pz-requests:could_not_load")} retry={reload} />;
    if (!rows) return <ListLayoutLoader />;
    if (rows.length === 0 && questions.length) return null;
    if (rows.length === 0)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey="work-item"
          assetClassName="size-40"
          title={t(`pz-approvals:tab.${which}.empty`)}
          description={which === "waiting" ? t("pz-approvals:tab.waiting.empty_text") : undefined}
        />
      );
    return (
      <>
        {groupsOf(which, rows).map(({ key, absent, rows: inside }) => (
          <ListGroup
            key={key}
            name={nameOf(absent)}
            heading={
              <>
                {which === "waiting" && <RequestStatusIcon status="waiting_for_approval" className="size-4" />}
                <span className="truncate text-body-sm-medium text-primary">{nameOf(absent)}</span>
                <span className="text-body-xs-medium text-tertiary">{inside.length}</span>
              </>
            }
            isExpanded={!folded.includes(key)}
            onToggle={() =>
              setFolded(folded.includes(key) ? folded.filter((other) => other !== key) : [...folded, key])
            }
          >
            {inside.map((row) => (
              <ProjectZeroApprovalRow
                key={row.pz.assignment.id}
                row={row}
                href={requestHref(workspaceSlug, row.pz.number)}
                isOpen={row.pz.number === openNumber}
                onOpen={() => void open(row.pz.number)}
              />
            ))}
          </ListGroup>
        ))}
        <LoadMore {...more} />
      </>
    );
  };

  return (
    <div className="flex size-full flex-col overflow-hidden">
      <AwayBanner />
      <Row className="flex shrink-0 items-center justify-between gap-3 border-b border-subtle py-1.5">
        <p className="text-caption-md-regular text-tertiary">{t(`pz-approvals:tab.${which}.order`)}</p>
        <Toggle
          size="sm"
          label={t("pz-approvals:tab.filter")}
          pressed={which === "decided"}
          onPressedChange={(isPressed) => setWhich(isPressed ? "decided" : "waiting")}
        />
      </Row>
      <div
        ref={list}
        role="group"
        aria-label={t("pz-requests:tab.approvals")}
        data-request-list
        tabIndex={-1}
        className="vertical-scrollbar scrollbar-lg min-h-0 flex-1 overflow-y-auto outline-none"
      >
        {content()}
        {rows && questions.length > 0 && <QuestionsGroup workspaceSlug={workspaceSlug} questions={questions} />}
      </div>
      {openNumber && <ProjectZeroRequestPanel number={openNumber} onClose={() => void close()} onDone={goOn} />}
    </div>
  );
}
