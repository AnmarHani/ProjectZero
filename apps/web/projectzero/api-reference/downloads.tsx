// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { DownloadOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { apiReferenceService } from "@/projectzero/services/api-reference.service";
import { useReference } from "./reference";

/** The reference as a file, the one for assistants first. */
export function Downloads() {
  const { t } = useTranslation();
  const { language } = useReference();
  return (
    <ul className="grid gap-x-10 gap-y-6 rounded-lg border border-subtle p-5 @2xl:grid-cols-2">
      {(["text", "openapi"] as const).map((kind) => {
        const name = t("pz-api-reference:download.one", { name: t(`pz-api-reference:download.${kind}`) });
        return (
          <li key={kind} className="flex flex-col items-start gap-3">
            <div className="flex flex-1 flex-col gap-1">
              <h2 className="text-body-sm-semibold text-primary">{t(`pz-api-reference:download.${kind}`)}</h2>
              <p className="text-body-xs-regular text-secondary">{t(`pz-api-reference:download.${kind}_about`)}</p>
            </div>
            <Button
              variant={kind === "text" ? "primary" : "secondary"}
              size="md"
              stretch="auto"
              icon={<Icon icon={DownloadOutline} />}
              label={t("pz-api-reference:download.do")}
              aria-label={name}
              nativeButton={false}
              render={<a href={apiReferenceService.file(kind, language)} download aria-label={name} />}
            />
          </li>
        );
      })}
    </ul>
  );
}
