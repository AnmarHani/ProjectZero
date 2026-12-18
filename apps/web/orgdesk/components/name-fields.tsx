// SPDX-License-Identifier: AGPL-3.0-only

import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";

type TNames = { en: string; ar: string };

type Props = {
  value: TNames;
  onChange: (value: TNames) => void;
  error?: string;
  /** The sides that the Translate button filled in and nobody has changed since. */
  proposed?: Partial<Record<keyof TNames, boolean>>;
};

/** A name in English and in Arabic. One of the two is enough. */
export function NameFields({ value, onChange, error, proposed }: Props) {
  const { t } = useTranslation();
  const mark = (side: keyof TNames) => (proposed?.[side] ? t("od-ai:fill.proposed") : undefined);
  return (
    <>
      <InputField
        size="lg"
        orientation="vertical"
        type="text"
        maxLength={255}
        dir="ltr"
        label={t("od-common:name.en")}
        hint={mark("en")}
        value={value.en}
        onChange={(event) => onChange({ ...value, en: event.target.value })}
        error={error}
      />
      <InputField
        size="lg"
        orientation="vertical"
        type="text"
        maxLength={255}
        dir="rtl"
        lang="ar"
        label={t("od-common:name.ar")}
        hint={mark("ar")}
        value={value.ar}
        onChange={(event) => onChange({ ...value, ar: event.target.value })}
      />
    </>
  );
}

export const trimNames = ({ en, ar }: TNames): TNames => ({ en: en.trim(), ar: ar.trim() });
