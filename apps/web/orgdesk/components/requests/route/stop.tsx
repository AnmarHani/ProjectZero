// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { CloseOutline, RedoOutline, TickOutline, UndoOutline, WarningTriangleOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { listOf } from "@/orgdesk/components/personal-tasks/schedule";
import { dayText, daysSince } from "@/orgdesk/i18n/dates";
import { isolated, label } from "@/orgdesk/i18n/label";
import type { TStopState } from "../types";
import type { TStop, TStopLine } from "./stops";

const NOT_REACHED = "border-dashed border-strong-1";

/** The shape of each state, and the line from it to the next stop. A request that was stopped goes no further. */
const LOOKS: Record<TStopState, { marker: string; icon?: ReactNode; line?: string }> = {
  finished: {
    marker: "bg-accent-primary text-icon-on-color",
    icon: <TickOutline className="size-3" />,
    line: "border-accent-strong",
  },
  current: {
    marker: "border-2 border-accent-strong",
    icon: <span className="size-2 rounded-full bg-accent-primary" />,
    line: NOT_REACHED,
  },
  not_started: { marker: "border border-current text-icon-disabled", line: NOT_REACHED },
  skipped: {
    marker: "border border-dashed border-current text-icon-tertiary",
    icon: <RedoOutline className="size-3 rtl:-scale-x-100" />,
    line: NOT_REACHED,
  },
  sent_back: {
    marker: "bg-label-orange-bg-strong text-icon-on-color",
    icon: <UndoOutline className="size-3 rtl:-scale-x-100" />,
  },
  rejected: { marker: "bg-label-crimson-bg-strong text-icon-on-color", icon: <CloseOutline className="size-3" /> },
};

const COLORS: Partial<Record<TStopLine["key"], string>> = {
  waiting: "text-label-yellow-text",
  nobody: "text-label-yellow-text",
  send_back: "text-label-orange-text",
  reject: "text-label-crimson-text",
};

const MOST_NAMES = 3;

/** Several people in one line of words. */
export function useNames() {
  const { t, currentLocale } = useTranslation();
  return (names: string[]) => {
    const shown = names.slice(0, MOST_NAMES).map(isolated);
    const left = names.length - shown.length;
    return listOf(left > 0 ? [...shown, t("od-approvals:others", { n: left })] : shown, currentLocale);
  };
}

function Line({ line }: { line: TStopLine }) {
  const { t, currentLocale } = useTranslation();
  const namesText = useNames();

  const text = () => {
    switch (line.key) {
      case "people":
        return namesText(line.names);
      case "any_of":
      case "all_of":
        return t(`od-approvals:stop.${line.key}`, { names: namesText(line.names) });
      case "sent":
        return dayText(line.at, currentLocale);
      case "approve":
      case "reject":
      case "send_back":
        return t(`od-approvals:stop.${line.key}`, { date: isolated(dayText(line.at, currentLocale)) });
      case "waiting":
        return t("od-approvals:waiting", { n: daysSince(line.since) });
      case "progress":
        return t("od-approvals:stop.progress", { approved: line.approved, of: line.of });
      case "skipped":
        return line.reason
          ? t("od-approvals:stop.skipped_because", { reason: line.reason })
          : t("od-approvals:stop.skipped");
      default:
        return t(`od-approvals:stop.${line.key}`);
    }
  };

  if (line.key === "comment")
    return (
      <p dir="auto" className="my-1 border-s-2 border-subtle-1 ps-2 break-words whitespace-pre-wrap text-secondary">
        {line.text}
      </p>
    );
  return (
    <p className={cn("break-words", COLORS[line.key])}>
      {line.key === "flagged" && (
        <WarningTriangleOutline
          className="me-1 inline-block size-3.5 align-text-bottom text-label-yellow-icon"
          aria-hidden="true"
        />
      )}
      {text()}
    </p>
  );
}

type Props = {
  stop: TStop;
  isLast: boolean;
  /** Beside the others where there is room for it. */
  isAcross: boolean;
};

export function Stop({ stop: { state, title, lines }, isLast, isAcross }: Props) {
  const { t, currentLocale } = useTranslation();
  const { marker, icon, line } = LOOKS[state];

  const name = () => {
    switch (title.kind) {
      case "step":
        return `${title.number}. ${label(title.name, currentLocale)}`;
      case "work":
        return t("od-approvals:stop.work", { department: isolated(title.department) });
      default:
        return t(`od-approvals:stop.${title.kind}`);
    }
  };

  return (
    <li
      aria-current={state === "current" ? "step" : undefined}
      className={cn("flex min-w-0 gap-3", isAcross && "@[640px]:flex-1 @[640px]:flex-col @[640px]:gap-2", {
        // A reason is longer than a name.
        "@[640px]:flex-3": isAcross && lines.some(({ key }) => key === "comment"),
      })}
    >
      <span
        aria-hidden="true"
        className={cn("flex w-5 shrink-0 flex-col items-center", isAcross && "@[640px]:w-full @[640px]:flex-row")}
      >
        <span className={cn("grid size-5 shrink-0 place-items-center rounded-full", marker)}>{icon}</span>
        {!isLast && line && (
          <span
            className={cn(
              "my-1 flex-1 border-s-2",
              isAcross && "@[640px]:mx-1.5 @[640px]:my-0 @[640px]:border-s-0 @[640px]:border-t-2",
              line
            )}
          />
        )}
      </span>
      <div
        className={cn(
          "flex min-w-0 flex-1 flex-col gap-0.5 text-caption-md-regular leading-normal text-tertiary",
          !isLast && "pb-4",
          isAcross && "@[640px]:pe-3 @[640px]:pb-0"
        )}
      >
        <p
          className={cn(
            "text-body-xs-medium break-words",
            state === "not_started" || state === "skipped" ? "text-secondary" : "text-primary",
            state === "current" && "text-body-xs-semibold"
          )}
        >
          <span className="sr-only">{t(`od-approvals:state.${state}`)} </span>
          {name()}
        </p>
        {lines.map((each, at) => (
          // Nothing in it can move.
          // eslint-disable-next-line react/no-array-index-key
          <Line key={at} line={each} />
        ))}
      </div>
    </li>
  );
}
