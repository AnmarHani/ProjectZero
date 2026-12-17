// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";

/** In the place of the fields, in one line, because the rest of the window or the panel still works. */
export function FieldsNotLoaded({ retry }: { retry: () => void }) {
  const { t } = useTranslation();
  return (
    <div role="alert" className="flex flex-wrap items-center justify-between gap-2 text-body-xs-regular text-secondary">
      {t("od-item-fields:could_not_load")}
      <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={retry} />
    </div>
  );
}
