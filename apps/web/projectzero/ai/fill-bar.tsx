// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { AiStar1Outline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useInstance } from "@/hooks/store/use-instance";
import type { TFill } from "./use-fill";

/** The Translate button of a form, with Stop, Undo and one line on how it went. Shown only while AI help is on. */
export const FillBar = observer(function FillBar({
  fill,
  onReview,
}: {
  fill: TFill;
  onReview?: (keep: boolean) => void;
}) {
  const { t } = useTranslation();
  const { config } = useInstance();
  if (!config?.has_llm_configured && !onReview && !fill.isBusy) return null;

  const lines = () => {
    const { moment, filled, failed, total, position, error } = fill;
    if (moment === "waiting") return [position ? t("pz-ai:ahead", { count: position - 1 }) : t("pz-ai:waiting")];
    if (moment === "filling") return [t("pz-ai:fill.progress", { filled, total })];
    const said = [];
    if (moment === "stopped") said.push(t("pz-ai:fill.stopped", { count: filled }));
    else if (moment === "failed")
      said.push(error || t("pz-ai:fill.unreachable"), t("pz-ai:fill.kept", { count: filled }));
    else if (moment === "done") said.push(filled ? t("pz-ai:fill.done", { count: filled }) : t("pz-ai:fill.none"));
    if (failed && moment !== "before") said.push(t("pz-ai:fill.failed", { count: failed }));
    return said;
  };
  const said = lines();

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-center gap-2">
        {fill.isBusy ? (
          <Button variant="secondary" size="sm" stretch="auto" label={t("pz-ai:stop")} onClick={fill.stop} />
        ) : onReview ? (
          <Button
            variant="primary"
            size="sm"
            stretch="auto"
            label={t("pz-ai:fill.keep")}
            onClick={() => onReview(true)}
          />
        ) : (
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            icon={<AiStar1Outline className="size-3.5" aria-hidden="true" />}
            label={t("pz-ai:fill.button", { count: fill.count })}
            disabled={!fill.count}
            onClick={() => void fill.start()}
          />
        )}
        {fill.canUndo && !fill.isBusy && (
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("pz-ai:fill.undo")}
            onClick={onReview ? () => onReview(false) : fill.undo}
          />
        )}
      </div>
      <p aria-live="polite" className="text-caption-md-regular text-secondary">
        {said.join(" ")}
      </p>
    </div>
  );
});

/** The mark under a text that the Translate button put in, until it is changed or saved. */
export function ProposedMark({ shown }: { shown: boolean }) {
  const { t } = useTranslation();
  if (!shown) return null;
  return (
    <p className="flex items-center gap-1 text-caption-md-regular text-secondary">
      <AiStar1Outline className="size-3 shrink-0" aria-hidden="true" />
      {t("pz-ai:fill.proposed")}
    </p>
  );
}

/** The same mark as an icon, where a row has no room for a line, as in a list of options. */
export function ProposedIcon({ shown }: { shown: boolean }) {
  const { t } = useTranslation();
  if (!shown) return null;
  const text = t("pz-ai:fill.proposed");
  return (
    <span role="img" aria-label={text} title={text} className="flex shrink-0 items-center text-secondary">
      <AiStar1Outline className="size-4" aria-hidden="true" />
    </span>
  );
}
