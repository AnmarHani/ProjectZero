// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { WarningTriangleFilled } from "@makeplane/propel/icons";
import { PriorityIcon } from "@plane/blocks/icons";
import { ControlLink, ERowVariant, Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { Chip } from "@/projectzero/components/requests/chip";
import { PersonChip } from "@/projectzero/components/requests/list/request-row";
import { TakeButton } from "@/projectzero/components/requests/resolve/take-action";
import { ProjectZeroMiniRoute } from "@/projectzero/components/requests/route/mini-route";
import { ProjectZeroStatusChip } from "@/projectzero/components/requests/status-chip";
import { RequestTypeIcon } from "@/projectzero/components/requests/type-icon";
import { sinceText } from "@/projectzero/i18n/dates";
import { isolated } from "@/projectzero/i18n/label";
import type { TRow } from "./groups";

type TTargetProps = { step?: { late_minutes?: number | null } | null; target?: TRow["target"] };

/** Its time target, or how late its approval step is. Also on the page of the request. */
export function RequestTarget({ step, target }: TTargetProps) {
  const { t, currentLocale } = useTranslation();
  const lateStep = step?.late_minutes != null;
  if (!lateStep && !target) return null;
  const minutes = Math.abs(step?.late_minutes ?? target?.minutes ?? 0);
  const parts = [Math.floor(minutes / 60), minutes % 60];
  const time = parts
    .flatMap((n, at) =>
      n || (!minutes && at) ? [t(at ? "pz-department-requests:minutes" : "pz-department-requests:hours", { n })] : []
    )
    .join(currentLocale === "ar" ? " و" : " ");
  const late = lateStep || target?.state === "late";
  const key = lateStep
    ? "step_late"
    : late
      ? "late"
      : target?.state === "paused" || target?.state === "met"
        ? target.state
        : target?.kind;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 text-body-xs-medium",
        late ? "text-danger-primary" : "text-secondary"
      )}
    >
      {late && <WarningTriangleFilled aria-hidden="true" className="size-3.5 shrink-0" />}
      {t(`pz-department-requests:target.${key}`, { time })}
    </span>
  );
}

export function Step({ step }: { step: NonNullable<TRow["step"]> }) {
  const { t, currentLocale } = useTranslation();
  const names = new Intl.ListFormat(currentLocale).format(step.waiting_for.map(isolated));
  const text = t(names ? "pz-department-requests:waiting" : "pz-department-requests:step", {
    number: step.number,
    of: step.of,
    name: isolated(step.name),
    names,
    since: sinceText(step.since, currentLocale),
  });
  return (
    <span className="flex items-center gap-1 text-body-xs-regular text-tertiary">
      <ProjectZeroMiniRoute step={step} />
      <span>{text}</span>
    </span>
  );
}

type Props = { row: TRow; href: string; onOpen: () => void; isOpen: boolean };

export function DepartmentRequestRow({ row, href, onOpen, isOpen }: Props) {
  const { t } = useTranslation();
  const { id, ref, name, type, status, step, requester, team, assignees, priority, can } = row;
  const take = can.includes("take");
  return (
    <Row
      variant={ERowVariant.HUGGING}
      data-request-row={ref}
      className={cn(
        "flex items-center border-b border-subtle hover:bg-layer-transparent-hover",
        isOpen && "bg-layer-transparent-hover"
      )}
    >
      <ControlLink
        href={href}
        onClick={onOpen}
        className="flex min-w-0 flex-1 flex-col gap-1 px-page-x py-2 outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset md:flex-row md:items-center md:gap-3"
      >
        <span className="flex min-w-0 items-center gap-2 md:w-1/4">
          <bdi dir="ltr" className="shrink-0 text-caption-md-medium text-tertiary tabular-nums">
            {ref}
          </bdi>
          <span className="flex min-w-0 flex-1 items-center gap-2 md:flex-col md:items-start md:gap-1">
            <bdi className="min-w-0 truncate text-body-xs-medium text-primary md:w-full">{name}</bdi>
            <span className="inline-flex min-w-0 items-center gap-1 text-body-xs-regular text-tertiary md:w-full">
              <RequestTypeIcon type={{ ...type, icon: type.logo_props }} size={14} />
              <bdi className="truncate">{type.label}</bdi>
            </span>
          </span>
        </span>
        <span className="flex min-w-0 flex-1 items-center gap-x-2 gap-y-1 max-md:flex-wrap md:gap-3">
          <span className="flex items-center gap-1 md:w-1/3 md:flex-col md:items-start">
            <ProjectZeroStatusChip status={{ ...status, phrase: status.label }} />
            {step && <Step step={step} />}
          </span>
          {requester && (
            <PersonChip
              person={requester}
              label={requester.display_name}
              tooltip={`${t("pz-requests:requester")} · ${requester.display_name}`}
            />
          )}
          <span className="flex items-center gap-1 text-body-xs-regular text-tertiary md:min-w-0 md:flex-1 md:flex-col md:items-start">
            {team && <Chip label={team.label} />}
            {assignees.map((person) => (
              <PersonChip key={person.id} person={person} label={person.display_name} />
            ))}
            {/* On a phone the button beside it says as much. */}
            {!assignees.length && (
              <span className={cn(take && "max-md:hidden")}>
                {step ? t("pz-department-requests:not_open") : t("pz-department-requests:nobody")}
              </span>
            )}
          </span>
          <RequestTarget step={step} target={row.target} />
          <span className={cn("contents", (!priority || priority === "none") && "max-md:hidden")}>
            <Chip icon={<PriorityIcon priority={priority ?? "none"} />} label={t(priority ?? "none")} isWhole />
          </span>
        </span>
      </ControlLink>
      {take && (
        <span className="shrink-0 pe-page-x max-md:[--control-height-sm:2.75rem]">
          <TakeButton id={id} number={ref} />
        </span>
      )}
    </Row>
  );
}
