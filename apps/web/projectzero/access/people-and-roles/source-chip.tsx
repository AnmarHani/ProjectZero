// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { Badge } from "@makeplane/propel/components/badge";
import { ArrowUpOutline, HierarchyOutline, PinOutline, TickOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TGrantRow } from "@/projectzero/services/access.service";
import { placeTargetFrom } from "./helpers";
import type { TPlaceTarget } from "./helpers";

type Props = {
  source: TGrantRow["source"];
  /** Plain inline source label for use inside a role chip (avoids nested pill borders). */
  inline?: boolean;
  onOpenPlace?: (target: TPlaceTarget) => void;
  onOpenApprovalSteps?: () => void;
  approvalStepsHref?: string;
};

/** Where a row's role comes from: given here, the department's default, from a place above, or from an approval step. */
export function SourceChip({ source, inline, onOpenPlace, onOpenApprovalSteps, approvalStepsHref }: Props) {
  const { t } = useTranslation();

  if (source.kind === "here") {
    if (inline) {
      return (
        <span className="inline-flex shrink-0 items-center gap-1 text-caption-md-regular text-tertiary">
          <PinOutline className="size-3 shrink-0" aria-hidden="true" />
          <span>{t("pz-people-and-roles:source.here")}</span>
        </span>
      );
    }
    return (
      <Badge
        size="sm"
        variant="neutral"
        startIcon={<PinOutline className="size-3" aria-hidden="true" />}
        label={t("pz-people-and-roles:source.here")}
      />
    );
  }

  if (source.kind === "default") {
    if (inline) {
      return (
        <span className="inline-flex shrink-0 items-center gap-1 text-caption-md-regular text-tertiary">
          <HierarchyOutline className="size-3 shrink-0" aria-hidden="true" />
          <span>{t("pz-people-and-roles:source.default")}</span>
        </span>
      );
    }
    return (
      <Badge
        size="sm"
        variant="neutral"
        startIcon={<HierarchyOutline className="size-3" aria-hidden="true" />}
        label={t("pz-people-and-roles:source.default")}
      />
    );
  }

  const textSize = inline ? "text-caption-md-regular" : "text-body-xs-regular";

  if (source.kind === "step") {
    const number = source.step?.number ?? 0;
    const name = source.step?.name.label;
    const text = name
      ? t("pz-people-and-roles:source.from_step", { number, name })
      : t("pz-people-and-roles:source.from_step_unnamed", { number });
    const icon = <TickOutline className="size-3 shrink-0 text-tertiary" aria-hidden="true" />;

    if (onOpenApprovalSteps) {
      return (
        <button
          type="button"
          onClick={onOpenApprovalSteps}
          className={`inline-flex min-w-0 cursor-pointer items-center gap-1 rounded-xs text-start ${textSize} text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong`}
        >
          {icon}
          <span className="min-w-0 break-words">
            <bdi>{text}</bdi>
          </span>
        </button>
      );
    }

    if (approvalStepsHref) {
      return (
        <Link
          href={approvalStepsHref}
          className={`inline-flex min-w-0 items-center gap-1 rounded-xs text-start ${textSize} text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong`}
        >
          {icon}
          <span className="min-w-0 break-words">
            <bdi>{text}</bdi>
          </span>
        </Link>
      );
    }

    return (
      <span className={`inline-flex min-w-0 items-center gap-1 ${textSize} text-tertiary`}>
        {icon}
        <span className="min-w-0 break-words">
          <bdi>{text}</bdi>
        </span>
      </span>
    );
  }

  const above = source.place;
  if (!above) return null;
  const kindLabel = t(`pz-people-and-roles:place_kind.${above.kind}`);
  const text = above.label
    ? above.kind === "organization"
      ? t("pz-people-and-roles:source.from_organization")
      : t("pz-people-and-roles:source.from_place", { place: above.label, kind: kindLabel })
    : t("pz-people-and-roles:source.from_hidden", { kind: kindLabel });
  const icon = <ArrowUpOutline className="size-3 shrink-0 text-tertiary" aria-hidden="true" />;

  if (above.label && onOpenPlace) {
    return (
      <button
        type="button"
        onClick={() => onOpenPlace(placeTargetFrom(above))}
        className={`inline-flex min-w-0 cursor-pointer items-center gap-1 rounded-xs text-start ${textSize} text-tertiary outline-none hover:text-primary hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong`}
      >
        {icon}
        <span className="min-w-0 break-words">
          <bdi>{text}</bdi>
        </span>
      </button>
    );
  }

  return (
    <span className={`inline-flex min-w-0 items-center gap-1 ${textSize} text-tertiary`}>
      {icon}
      <span className="min-w-0 break-words">
        <bdi>{text}</bdi>
      </span>
    </span>
  );
}
