// SPDX-License-Identifier: AGPL-3.0-only

import { ClockOutline, CloseCircleOutline, TickCircleOutline, UndoOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { dayText, daysSince } from "@/projectzero/i18n/dates";
import { Chip } from "../chip";
import { PersonChip, RequestRowFrame } from "../list/request-row";
import { ProjectZeroMiniRoute } from "../route/mini-route";
import type { TApprovalRow, TDecision } from "../types";

const ICONS: Record<TDecision["decision"], typeof ClockOutline> = {
  approve: TickCircleOutline,
  reject: CloseCircleOutline,
  send_back: UndoOutline,
};

type Props = { row: TApprovalRow; href: string; isOpen: boolean; onOpen: () => void };

/** A request that waits for the person, or one they decided on. It has no buttons: first read, then decide. */
export function ProjectZeroApprovalRow({ row: { name, pz }, ...frame }: Props) {
  const { t, currentLocale } = useTranslation();
  const { step, waiting_since: since, decision: made } = pz.assignment;
  const StateIcon = made ? ICONS[made.decision] : ClockOutline;
  return (
    <RequestRowFrame number={pz.number} name={name} {...frame}>
      {pz.requester && (
        <PersonChip
          person={pz.requester}
          label={pz.requester.display_name}
          tooltip={`${t("pz-requests:requester")}: ${pz.requester.display_name}`}
        />
      )}
      <Chip icon={<ProjectZeroMiniRoute step={step} />} label={t("pz-approvals:step", step)} />
      <Chip
        isWhole
        icon={<StateIcon className="size-3.5 shrink-0 rtl:-scale-x-100" aria-hidden="true" />}
        label={
          made
            ? t(`pz-approvals:stop.${made.decision}`, { date: dayText(made.at, currentLocale) })
            : t("pz-approvals:waiting", { n: daysSince(since) })
        }
      />
    </RequestRowFrame>
  );
}
