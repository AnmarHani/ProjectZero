// SPDX-License-Identifier: AGPL-3.0-only

import { ClockOutline, CloseCircleOutline, TickCircleOutline, UndoOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { dayText, daysSince } from "@/orgdesk/i18n/dates";
import { Chip } from "../chip";
import { PersonChip, RequestRowFrame } from "../list/request-row";
import { OrgdeskMiniRoute } from "../route/mini-route";
import type { TApprovalRow, TDecision } from "../types";

const ICONS: Record<TDecision["decision"], typeof ClockOutline> = {
  approve: TickCircleOutline,
  reject: CloseCircleOutline,
  send_back: UndoOutline,
};

type Props = { row: TApprovalRow; href: string; isOpen: boolean; onOpen: () => void };

/** A request that waits for the person, or one they decided on. It has no buttons: first read, then decide. */
export function OrgdeskApprovalRow({ row: { name, od }, ...frame }: Props) {
  const { t, currentLocale } = useTranslation();
  const { step, waiting_since: since, decision: made } = od.assignment;
  const StateIcon = made ? ICONS[made.decision] : ClockOutline;
  return (
    <RequestRowFrame number={od.number} name={name} {...frame}>
      {od.requester && (
        <PersonChip
          person={od.requester}
          label={od.requester.display_name}
          tooltip={`${t("od-requests:requester")}: ${od.requester.display_name}`}
        />
      )}
      <Chip icon={<OrgdeskMiniRoute step={step} />} label={t("od-approvals:step", step)} />
      <Chip
        isWhole
        icon={<StateIcon className="size-3.5 shrink-0 rtl:-scale-x-100" aria-hidden="true" />}
        label={
          made
            ? t(`od-approvals:stop.${made.decision}`, { date: dayText(made.at, currentLocale) })
            : t("od-approvals:waiting", { n: daysSince(since) })
        }
      />
    </RequestRowFrame>
  );
}
