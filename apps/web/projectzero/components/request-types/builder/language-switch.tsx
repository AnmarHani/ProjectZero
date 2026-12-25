// SPDX-License-Identifier: AGPL-3.0-only

import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { SUPPORTED_LANGUAGES, useTranslation } from "@plane/i18n";
import type { TBuilderLanguage } from "./texts-input";

type Props = { value: TBuilderLanguage; onChange: (language: TBuilderLanguage) => void };

/** Which of the two languages of a form is shown. */
export function LanguageSwitch({ value, onChange }: Props) {
  const { t } = useTranslation();
  return (
    <Tabs variant="contained" stretch="auto" value={value} onValueChange={onChange}>
      <TabsList aria-label={t("pz-request-types:form.language")}>
        {SUPPORTED_LANGUAGES.map((language) => (
          <Tab key={language.value} value={language.value} label={language.label} />
        ))}
      </TabsList>
    </Tabs>
  );
}
