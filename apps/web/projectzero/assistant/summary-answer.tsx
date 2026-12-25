// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { copyTextToClipboard } from "@plane/utils";
import type { TAnswer } from "./ask";

type Props = {
  answer: TAnswer;
  onReview?: () => void;
};

export function SummaryAnswer({ answer, onReview }: Props) {
  const { t } = useTranslation();
  const [notice, setNotice] = useState<"copied" | "copy_failed" | null>(null);
  const copy = async () => {
    try {
      await copyTextToClipboard(answer.text.trim());
      setNotice("copied");
    } catch {
      setNotice("copy_failed");
    }
  };
  const cuts = answer.notes.filter(({ code }) => ["text_cut", "comments_cut", "lines_cut"].includes(code));
  return (
    <div data-summary-answer className="flex flex-col gap-2">
      <p dir="auto" className="text-body-sm-regular wrap-anywhere whitespace-pre-wrap text-primary">
        {answer.text.trim()}
      </p>
      {cuts.map(({ code, used, of }) => (
        <p key={code} className="text-caption-md-regular text-secondary">
          {t(`pz-assistant:summary.${code}`, { used, of })}
        </p>
      ))}
      {answer.status === "ready" && (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="md"
            stretch="auto"
            variant="secondary"
            label={t("pz-assistant:summary.copy")}
            onClick={() => void copy()}
          />
          {onReview && answer.plan?.steps.some((step) => step.kind === "item.comment" && step.can_run) && (
            <Button
              size="md"
              stretch="auto"
              variant="primary"
              label={t("pz-assistant:summary.add")}
              onClick={onReview}
            />
          )}
          {notice && (
            <p className="text-caption-md-regular text-secondary" role="status">
              {t(`pz-assistant:summary.${notice}`)}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
