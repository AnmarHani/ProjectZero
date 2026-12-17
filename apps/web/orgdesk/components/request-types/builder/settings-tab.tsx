// SPDX-License-Identifier: AGPL-3.0-only

import { SwitchField } from "@makeplane/propel/components/switch-field";
import { useTranslation } from "@plane/i18n";
import type { TBuilderTabProps } from "./tabs";

export function SettingsTab({ type, change, readOnly }: TBuilderTabProps) {
  const { t } = useTranslation();
  return (
    // The field brings 8 px of its own.
    <div className="-ms-2 max-w-2xl">
      <SwitchField
        size="lg"
        switchSize="sm"
        label={t("od-request-types:settings.admins_can_read")}
        description={t("od-request-types:settings.admins_can_read_text")}
        checked={type.admins_can_read}
        onCheckedChange={(admins_can_read) => change({ admins_can_read })}
        disabled={readOnly}
      />
    </div>
  );
}
