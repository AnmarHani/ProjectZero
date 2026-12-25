// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TFieldType } from "@/projectzero/fields/types";
import { FIELD_TYPES } from "./type-panels";

type Props = { value: TFieldType; onChange: (type: TFieldType) => void; error?: string };

/** Every type at once, because a person who looks for one often does not know its name. */
export function TypePicker({ value, onChange, error }: Props) {
  const { t } = useTranslation();
  const id = useId();
  return (
    <fieldset
      tabIndex={-1}
      data-pz-invalid={error ? true : undefined}
      aria-describedby={error && id}
      className="outline-none"
    >
      <legend className="mb-1.5 text-body-xs-medium text-primary">{t("pz-field-settings:type.title")}</legend>
      <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
        {FIELD_TYPES.map(([type, icon]) => (
          <label
            key={type}
            className={cn(
              "flex min-h-8 items-center gap-2 rounded-md border border-subtle px-2 py-1 text-body-xs-medium text-secondary",
              "has-focus-visible:ring-2 has-focus-visible:ring-accent-strong",
              "cursor-pointer hover:bg-layer-transparent-hover",
              type === value && "border-accent-strong bg-accent-subtle text-primary hover:bg-accent-subtle"
            )}
          >
            <input
              type="radio"
              name={id}
              className="sr-only"
              checked={type === value}
              onChange={() => onChange(type)}
            />
            <Icon icon={icon} tint="tertiary" />
            <span className="min-w-0 truncate">{t(`pz-field-settings:type.${type}`)}</span>
          </label>
        ))}
      </div>
      {error && (
        <p id={id} role="alert" className="mt-1.5 text-body-2xs-regular text-danger-primary">
          {error}
        </p>
      )}
    </fieldset>
  );
}
