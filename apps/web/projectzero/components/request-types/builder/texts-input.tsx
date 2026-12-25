// SPDX-License-Identifier: AGPL-3.0-only

import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { useFillMark } from "@/projectzero/ai/fill-marks";
import type { TTexts } from "../types";

export type TBuilderLanguage = keyof TTexts;

type Props = {
  label: string;
  value: TTexts;
  onChange: (value: TTexts) => void;
  language: TBuilderLanguage;
  hint?: string;
  /** Something new takes the cursor. What is only looked at leaves it in the list. */
  isNew?: boolean;
  /** Its key among the texts that the Translate button fills in, to show when the AI wrote it. */
  fillKey?: string;
};

/** A text in the language the builder shows. While it is missing, the other language stands in its place in grey. */
export const textsInput = (value: TTexts, language: TBuilderLanguage, onChange: (value: TTexts) => void) => ({
  value: value[language],
  placeholder: value[language === "en" ? "ar" : "en"],
  dir: language === "ar" ? "rtl" : "ltr",
  lang: language,
  maxLength: 255,
  onChange: (event: React.ChangeEvent<HTMLInputElement>) => onChange({ ...value, [language]: event.target.value }),
});

export function TextsInput({ label, hint, value, onChange, language, isNew = false, fillKey }: Props) {
  const { t } = useTranslation();
  const isProposed = useFillMark(fillKey, language);
  return (
    <InputField
      {...textsInput(value, language, onChange)}
      type="text"
      size="lg"
      orientation="vertical"
      label={label}
      hint={isProposed ? t("pz-ai:fill.proposed") : hint}
      // oxlint-disable-next-line jsx-a11y/no-autofocus -- the person has just asked for it
      autoFocus={isNew}
    />
  );
}
