// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { parseEffort } from "./text";
import { useEffortText, useMinutesADay } from "./use-effort";

type Props = { minutes: number | undefined; readOnly: boolean; onChange: (minutes: number | undefined) => void };

/** The time estimate of a work item in a template. What cannot be read stays in the box and is not kept. */
export function TemplateEffort({ minutes, readOnly, onChange }: Props) {
  const { t } = useTranslation();
  const day = useMinutesADay();
  const say = useEffortText();
  const [draft, setDraft] = useState<string | null>(null);
  const [isWrong, setIsWrong] = useState(false);
  return (
    <InputField
      size="md"
      orientation="vertical"
      dir="auto"
      label={t("pz-effort:estimate")}
      hint={t("pz-effort:how")}
      error={isWrong ? t("pz-fields:error.not_a_time") : undefined}
      disabled={readOnly || !day}
      maxLength={40}
      value={draft ?? (minutes && day ? say(minutes, day) : "")}
      onChange={(event) => {
        const found = parseEffort(event.target.value, day!);
        setDraft(event.target.value);
        setIsWrong(found === null);
        if (found !== null) onChange(found || undefined);
      }}
    />
  );
}
