// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { CircularProgress } from "@makeplane/propel/components/circular-progress";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { AiStar1Outline, TickOutline, WarningTriangleOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useInstance } from "@/hooks/store/use-instance";
import { useProjectZero } from "@/projectzero/store/use-projectzero";

const MARK =
  "pointer-events-none absolute -end-0.5 -top-0.5 grid size-4.5 place-items-center rounded-full border-2 border-surface-1 text-on-color [&_svg]:size-2.5";

/**
 * The assistant's button in the bottom corner of every page. What else stands in that corner: styles/index.css. A phone
 * has no room to spare there, so it stands in the bar at the top (`isInBar`), and the corner stays empty.
 */
export const AssistantLauncher = observer(function AssistantLauncher({ isInBar = false }: { isInBar?: boolean }) {
  const { assistant } = useProjectZero();
  const { t } = useTranslation();
  const { isBusy, isNews, status, seconds, last } = assistant;

  const hasFailed = isNews && status === "failed";
  const isReady = isNews && status === "ready";
  const name = () => {
    if (isBusy) return t("pz-assistant:state.waiting");
    if (hasFailed) return t("pz-assistant:state.failed");
    if (isReady) return t(last?.answer.plan ? "pz-assistant:state.plan_ready" : "pz-assistant:state.ready");
    return t("pz-assistant:title");
  };

  return (
    <div
      data-assistant-button={assistant.open || isInBar ? undefined : ""}
      data-assistant-in-bar={isInBar ? "" : undefined}
      data-prevent-outside-click
      hidden={assistant.open && !isInBar}
      className={cn(
        isInBar
          ? "relative md:hidden"
          : "rounded-full shadow-overlay-100 [--border-strong:var(--border-subtle-1)] [--control-glyph-lg:1.25rem] [--control-height-lg:2.5rem] [--control-radius-lg:9999px] max-md:[--control-height-lg:2.75rem]"
      )}
    >
      <Tooltip
        label={isBusy ? t("pz-assistant:waiting", { seconds }) : name()}
        shortcut={isBusy ? undefined : "O A"}
        side={isInBar ? "bottom" : "inline-start"}
      >
        <IconButton
          variant={isInBar ? "ghost" : "secondary"}
          size={isInBar ? "md" : "lg"}
          showTooltip={false}
          aria-label={name()}
          aria-keyshortcuts="O A"
          onClick={assistant.show}
          icon={
            <Icon
              icon={
                <AiStar1Outline
                  className={cn("text-accent-primary", isInBar && isBusy && "motion-safe:animate-pulse")}
                />
              }
            />
          }
        />
      </Tooltip>
      {isBusy && !isInBar && (
        <span
          aria-hidden="true"
          className="pointer-events-none absolute -inset-1.5 *:size-full [&_circle]:[stroke-width:1.2] motion-reduce:[&_svg]:animate-none"
        >
          <CircularProgress indeterminate value={0} size="md" variant="brand" aria-label={t("pz-assistant:title")} />
        </span>
      )}
      {isReady && (
        <span aria-hidden="true" className={cn(MARK, "bg-accent-primary")}>
          <TickOutline />
        </span>
      )}
      {hasFailed && (
        <span aria-hidden="true" className={cn(MARK, "bg-danger-primary")}>
          <WarningTriangleOutline />
        </span>
      )}
    </div>
  );
});

/** For the bar at the top. Only where the assistant is connected. */
export const AssistantInBar = observer(function AssistantInBar() {
  const { config } = useInstance();
  return config?.has_llm_configured ? <AssistantLauncher isInBar /> : null;
});
