/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { Control } from "react-hook-form";
import { Controller } from "react-hook-form";
// constants
import { useTranslation } from "@plane/i18n"; // ORGDESK-PATCH(W20)
import type { IWebhook } from "@plane/types";
import { Switch } from "@makeplane/propel/components/switch";

interface IWebHookToggle {
  control: Control<IWebhook, any>;
}

export function WebhookToggle({ control }: IWebHookToggle) {
  const { t } = useTranslation(); // ORGDESK-PATCH(W20)
  return (
    <div className="flex gap-6">
      {/* ORGDESK-PATCH(W20) */}
      <div className="text-body-xs-medium">{t("od-screens:webhooks.enable")}</div>
      <Controller
        control={control}
        name="is_active"
        render={({ field: { onChange, value } }) => (
          <Switch
            size="sm"
            checked={value}
            onCheckedChange={onChange}
            aria-label={t("od-screens:webhooks.enable")} // ORGDESK-PATCH(W20)
          />
        )}
      />
    </div>
  );
}
