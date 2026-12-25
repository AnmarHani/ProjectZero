// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { Logo } from "@plane/blocks/emoji-icon-picker";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { decimalsOf } from "@/projectzero/fields/format";
import type { TProjectRow } from "@/projectzero/services/projects-overview.service";
import { HealthMark, dayText, useReasons } from "./health";
import { healthOf } from "./query";

type Props = { project: TProjectRow };

export function NameCell({ project, workspaceSlug }: Props & { workspaceSlug: string }) {
  return (
    <span className="flex min-w-0 items-center gap-2.5">
      <span className="grid size-7 shrink-0 place-items-center rounded-md bg-layer-2">
        <Logo logo={project.logo_props} size={16} />
      </span>
      <span className="flex min-w-0 flex-col">
        <Link
          href={`/${workspaceSlug}/projects/${project.id}/issues`}
          className="truncate text-body-sm-medium text-primary hover:underline"
        >
          <bdi>{project.name}</bdi>
        </Link>
        <span dir="ltr" className="self-start text-body-xs-regular text-tertiary">
          {project.identifier}
        </span>
      </span>
    </span>
  );
}

/** How the project is doing and why. Whoever manages it changes that here. */
export function HealthCell({ project, onChange }: Props & { onChange: () => void }) {
  const { t } = useTranslation();
  const reasonsOf = useReasons();
  const { health } = project;
  const reason = health.chosen?.reason ?? reasonsOf(health);
  const content = (
    <>
      <HealthMark health={healthOf(project)} />
      {reason && (
        <span dir="auto" className="line-clamp-2 text-start text-body-xs-regular whitespace-normal text-tertiary">
          {reason}
        </span>
      )}
    </>
  );
  if (!project.can.includes("set_health"))
    return (
      <span className="flex min-w-0 flex-col items-start gap-0.5" title={reason || undefined}>
        {content}
      </span>
    );
  return (
    <button
      type="button"
      title={reason || undefined}
      aria-label={t("pz-projects-overview:change.open", {
        name: project.name,
        health: t(`pz-projects-overview:health.${healthOf(project)}`),
      })}
      onClick={onChange}
      className="-mx-2 flex min-w-0 cursor-pointer flex-col items-start gap-0.5 rounded-md px-2 py-1 outline-none hover:bg-layer-2 focus-visible:ring-2 focus-visible:ring-accent-strong"
    >
      {content}
    </button>
  );
}

const Bar = ({ share, isOver }: { share: number; isOver?: boolean }) => (
  // The words beside it say the same, so the bar itself is not read out.
  <span aria-hidden className="block h-1.5 w-full overflow-hidden rounded-full bg-layer-3">
    <span
      className={cn("block h-full rounded-full", isOver ? "bg-danger-primary" : "bg-accent-primary")}
      style={{ width: `${Math.min(100, share * 100)}%` }}
    />
  </span>
);

export function ProgressCell({ project: { done, total, late } }: Props) {
  const { t } = useTranslation();
  if (!total) return <span className="text-body-sm-regular text-tertiary">{t("pz-projects-overview:no_tasks")}</span>;
  return (
    <span className="flex w-36 flex-col gap-1.5">
      <Bar share={done / total} />
      <span className="flex justify-between gap-2 text-body-xs-regular text-secondary tabular-nums">
        <span>{t("pz-projects-overview:progress", { done, total })}</span>
        {late > 0 && <span className="text-danger-primary">{t("pz-projects-overview:late", { count: late })}</span>}
      </span>
    </span>
  );
}

export function DatesCell({ project: { starts, ends } }: Props) {
  const { t, currentLocale } = useTranslation();
  if (!starts && !ends)
    return <span className="text-body-sm-regular text-tertiary">{t("pz-projects-overview:no_dates")}</span>;
  return (
    <span className="flex flex-col text-body-sm-regular whitespace-nowrap text-secondary">
      {ends && <span>{dayText(ends, currentLocale)}</span>}
      {starts && (
        <span className="text-body-xs-regular text-tertiary">
          {t("pz-projects-overview:since", { date: dayText(starts, currentLocale) })}
        </span>
      )}
    </span>
  );
}

const amount = (value: string, currency: string, locale: string, isBare = false) =>
  new Intl.NumberFormat(locale, {
    style: isBare ? "decimal" : "currency",
    currency,
    // The sign of a currency turns around between Arabic words.
    currencyDisplay: locale === "ar" ? "code" : "narrowSymbol",
    maximumFractionDigits: Math.abs(Number(value)) >= 1000 ? 0 : decimalsOf(currency),
    minimumFractionDigits: 0,
    numberingSystem: "latn",
  }).format(Number(value));

export function BudgetCell({ project: { money } }: Props) {
  const { t, currentLocale } = useTranslation();
  if (!money) return <span className="text-body-sm-regular text-tertiary">–</span>;
  const share = money.share ?? 0;
  return (
    <span className="flex min-w-40 flex-col gap-1.5">
      <Bar share={share} isOver={share > 1} />
      <span className="text-body-xs-regular whitespace-nowrap text-secondary tabular-nums">
        {t("pz-projects-overview:spent", {
          spent: amount(money.spent, money.currency, currentLocale),
          // The currency stands once, so that both amounts fit.
          amount: amount(money.amount, money.currency, currentLocale, true),
        })}
      </span>
    </span>
  );
}

export function ClientsCell({ project, workspaceSlug }: Props & { workspaceSlug: string }) {
  if (!project.clients.length) return <span className="text-body-sm-regular text-tertiary">–</span>;
  return (
    <span className="flex min-w-0 flex-col">
      {project.clients.map(({ id, name }) => (
        <Link
          key={id}
          href={`/${workspaceSlug}/clients/${id}`}
          className="truncate text-body-sm-regular text-secondary hover:underline"
        >
          <bdi>{name}</bdi>
        </Link>
      ))}
    </span>
  );
}
