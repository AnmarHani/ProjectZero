/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  Popover,
  PopoverBody,
  PopoverClose,
  PopoverContent,
  PopoverTitle,
  PopoverTrigger,
} from "@makeplane/propel/components/popover";
import { ClockOutline, CloseOutline, PauseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { isolated } from "@/projectzero/i18n/label";
import type { TTimerEntry } from "@/projectzero/services/time.service";
import { timerClock } from "./duration";
import { TimerControls } from "./timer-controls";
import { timerMenuAfter } from "./timer-menu";
import type { TTimerMenu } from "./timer-menu";
import { useMinuteClock } from "./use-minute-clock";

type Props = { timers: TTimerEntry[] };

export function TimerPopover({ timers }: Props) {
  const { t } = useTranslation();
  const [mode, setMode] = useState<TTimerMenu>("closed");
  const running = timers.filter((timer) => timer.running).length;
  const counts = t("pz-time:bar.counts", { running, paused: timers.length - running });
  const Clock = running ? ClockOutline : PauseOutline;
  return (
    <Popover
      open={mode !== "closed"}
      onOpenChange={(open, details) => {
        const next = timerMenuAfter(mode, details.reason, open);
        if ((next !== "closed") !== open) details.cancel();
        setMode(next);
      }}
    >
      <PopoverTrigger
        openOnHover={mode !== "pinned"}
        delay={120}
        closeDelay={240}
        aria-label={`${t("pz-time:bar.title")}, ${counts}`}
        render={
          <button
            type="button"
            className={cn(
              "inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md px-2 text-body-xs-medium tabular-nums hover:bg-layer-transparent-hover focus-visible:outline-2 focus-visible:outline-accent-strong",
              running ? "text-accent-primary" : "text-secondary",
              mode !== "closed" && "bg-layer-transparent-hover"
            )}
          />
        }
      >
        <Clock className="size-4" aria-hidden />
        <span aria-hidden>{running}</span>
      </PopoverTrigger>
      <PopoverContent align="end" side="bottom" initialFocus={false}>
        <div className="flex items-start justify-between gap-2">
          <div>
            <PopoverTitle>{t("pz-time:bar.title")}</PopoverTitle>
            <p className="text-body-xs-regular text-tertiary">{counts}</p>
          </div>
          <IconButton
            variant="ghost"
            size="md"
            icon={<Icon icon={CloseOutline} />}
            aria-label={t("close")}
            render={<PopoverClose />}
          />
        </div>
        <PopoverBody>
          <TimerList timers={timers} close={() => setMode("closed")} />
        </PopoverBody>
        {timers.length > 1 && (
          <p className="max-w-80 text-body-xs-regular text-secondary">{t("pz-time:bar.overlap")}</p>
        )}
      </PopoverContent>
    </Popover>
  );
}

function TimerList({ timers, close }: Props & { close: () => void }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const now = useMinuteClock(
    timers.some((timer) => timer.running),
    1000
  );
  return (
    <ul className="w-80 max-w-full divide-y divide-subtle">
      {timers.map((entry) => {
        const { item } = entry;
        const key = item && `${item.project_identifier}-${item.sequence_id}`;
        const label = item ? t("pz-time:bar.on_item", { name: isolated(item.name) }) : t("pz-time:bar.on_hidden");
        return (
          <li key={entry.id} className="flex flex-col gap-2 py-3 first:pt-1 last:pb-1">
            {item ? (
              <Link
                href={`/${workspaceSlug?.toString()}/browse/${key}/`}
                className="flex min-w-0 items-baseline gap-2 text-body-xs-medium text-primary hover:text-accent-primary"
                onClick={close}
              >
                <bdi dir="ltr" className="shrink-0 text-tertiary">
                  {key}
                </bdi>
                <bdi className="line-clamp-2 break-words" title={item.name}>
                  {item.name}
                </bdi>
              </Link>
            ) : (
              <span className="text-body-xs-regular text-tertiary">{label}</span>
            )}
            <div role="group" aria-label={label} className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-col">
                <bdi dir="ltr" className="text-body-sm-medium text-primary tabular-nums">
                  {timerClock(entry, now)}
                </bdi>
                <span className={cn("text-caption-sm-medium", entry.running ? "text-accent-primary" : "text-tertiary")}>
                  {t(entry.running ? "pz-time:panel.running_mark" : "pz-time:panel.paused_mark")}
                </span>
              </div>
              <TimerControls entry={entry} canPause={entry.can_change} canStop={entry.can_stop} />
            </div>
          </li>
        );
      })}
    </ul>
  );
}
