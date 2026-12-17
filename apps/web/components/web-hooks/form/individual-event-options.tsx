/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { Control } from "react-hook-form";
import { Controller } from "react-hook-form";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { useTranslation } from "@plane/i18n"; // ORGDESK-PATCH(W20)
import type { IWebhook } from "@plane/types";

export const INDIVIDUAL_WEBHOOK_OPTIONS: {
  key: keyof IWebhook;
  label: string;
  description: string;
}[] = [
  {
    key: "project",
    label: "projects", // ORGDESK-PATCH(W20)
    description: "od-screens:webhooks.events.project", // ORGDESK-PATCH(W20)
  },
  {
    key: "cycle",
    label: "cycles", // ORGDESK-PATCH(W20)
    description: "od-screens:webhooks.events.cycle", // ORGDESK-PATCH(W20)
  },
  {
    key: "issue",
    label: "work_items", // ORGDESK-PATCH(W20)
    description: "od-screens:webhooks.events.issue", // ORGDESK-PATCH(W20)
  },
  {
    key: "module",
    label: "modules", // ORGDESK-PATCH(W20)
    description: "od-screens:webhooks.events.module", // ORGDESK-PATCH(W20)
  },
  {
    key: "issue_comment",
    label: "od-screens:webhooks.events.comments", // ORGDESK-PATCH(W20)
    description: "od-screens:webhooks.events.comment", // ORGDESK-PATCH(W20)
  },
];

type Props = {
  control: Control<IWebhook, any>;
};

export function WebhookIndividualEventOptions({ control }: Props) {
  const { t } = useTranslation(); // ORGDESK-PATCH(W20)
  return (
    <div className="grid grid-cols-1 gap-x-4 gap-y-8 px-6 lg:grid-cols-2">
      {INDIVIDUAL_WEBHOOK_OPTIONS.map((option) => (
        <Controller
          key={option.key}
          control={control}
          name={option.key}
          render={({ field: { onChange, value } }) => (
            <CheckboxField
              name={option.key}
              label={t(option.label)} // ORGDESK-PATCH(W20)
              size="lg"
              description={t(option.description)} // ORGDESK-PATCH(W20)
              stretch="full"
              checked={value === true}
              onCheckedChange={onChange}
            />
          )}
        />
      ))}
    </div>
  );
}
