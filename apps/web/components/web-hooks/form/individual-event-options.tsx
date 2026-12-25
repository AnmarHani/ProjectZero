/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { Control } from "react-hook-form";
import { Controller } from "react-hook-form";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
import type { IWebhook } from "@plane/types";

export const INDIVIDUAL_WEBHOOK_OPTIONS: {
  key: keyof IWebhook;
  label: string;
  description: string;
}[] = [
  {
    key: "project",
    label: "projects", // PROJECTZERO-PATCH(W20)
    description: "pz-screens:webhooks.events.project", // PROJECTZERO-PATCH(W20)
  },
  {
    key: "cycle",
    label: "cycles", // PROJECTZERO-PATCH(W20)
    description: "pz-screens:webhooks.events.cycle", // PROJECTZERO-PATCH(W20)
  },
  {
    key: "issue",
    label: "work_items", // PROJECTZERO-PATCH(W20)
    description: "pz-screens:webhooks.events.issue", // PROJECTZERO-PATCH(W20)
  },
  {
    key: "module",
    label: "modules", // PROJECTZERO-PATCH(W20)
    description: "pz-screens:webhooks.events.module", // PROJECTZERO-PATCH(W20)
  },
  {
    key: "issue_comment",
    label: "pz-screens:webhooks.events.comments", // PROJECTZERO-PATCH(W20)
    description: "pz-screens:webhooks.events.comment", // PROJECTZERO-PATCH(W20)
  },
];

type Props = {
  control: Control<IWebhook, any>;
};

export function WebhookIndividualEventOptions({ control }: Props) {
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)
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
              label={t(option.label)} // PROJECTZERO-PATCH(W20)
              size="lg"
              description={t(option.description)} // PROJECTZERO-PATCH(W20)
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
