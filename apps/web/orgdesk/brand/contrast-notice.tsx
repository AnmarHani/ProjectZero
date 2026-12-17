// SPDX-License-Identifier: AGPL-3.0-only

import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";

type Props = { colour: string; suggestion: string; onUse: () => void; onKeep: () => void };

/** The main colour is too light or too strong for white text, and what buttons and links use instead. */
export function ContrastNotice({ colour, suggestion, onUse, onKeep }: Props) {
  const { t } = useTranslation();
  return (
    <div role="status">
      <Banner
        variant="warning"
        placement="inline"
        title={t("od-branding:contrast.title")}
        description={t("od-branding:contrast.text", { colour: suggestion })}
        actions={
          <>
            <Button
              variant="secondary"
              size="xs"
              stretch="auto"
              label={t("od-branding:contrast.use", { colour: suggestion })}
              onClick={onUse}
            />
            <Button
              variant="ghost"
              size="xs"
              stretch="auto"
              label={t("od-branding:contrast.keep", { colour })}
              onClick={onKeep}
            />
          </>
        }
      />
    </div>
  );
}
