// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { TextButton } from "@makeplane/propel/components/text-button";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";

type Props = { text: string; locked: boolean; onLeaveOut: () => void };

/** What a new task takes along besides its title. It can hold more than the person remembers, so it is always shown. */
export function RowText({ text, locked, onLeaveOut }: Props) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const isLong = text.length > 180 || text.split("\n").length > 3;
  return (
    <div className="flex flex-col gap-1 border-s-2 border-subtle ps-2.5">
      <p
        dir="auto"
        className={cn(
          "text-caption-md-regular wrap-anywhere whitespace-pre-line text-secondary",
          isLong && !isOpen && "line-clamp-3"
        )}
      >
        <span className="sr-only">{t("pz-assistant:window.text.label")} </span>
        {text}
      </p>
      <div className="flex flex-wrap gap-3">
        {isLong && (
          <TextButton
            size="md"
            variant="primary"
            aria-expanded={isOpen}
            label={t(`pz-assistant:window.text.${isOpen ? "less" : "all"}`)}
            onClick={() => setIsOpen(!isOpen)}
          />
        )}
        {!locked && (
          <TextButton
            size="md"
            variant="primary"
            label={t("pz-assistant:window.text.leave_out")}
            onClick={onLeaveOut}
          />
        )}
      </div>
    </div>
  );
}
