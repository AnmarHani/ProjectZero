// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline, StarFilled, StarOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { FieldFrame } from "./frame";
import type { TInputProps } from "./frame";

export const STARS = [1, 2, 3, 4, 5];

/** Five stars, as a group of radio buttons: the arrow keys change the number. */
export function RatingInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, description } = props;
  const { t } = useTranslation();
  const rating = Number(value ?? 0);
  const name = useId();

  return (
    <FieldFrame
      compact={compact}
      id={id}
      label={label}
      description={description}
      required={field.required}
      error={error}
    >
      <div
        className={cn(
          "group/rating flex h-8 items-center",
          compact && "px-2",
          compact === "cell" && "h-full px-page-x"
        )}
      >
        {/* The first star stands where the text of other fields begins. */}
        <div role="radiogroup" aria-label={label} className="-ms-1 flex items-center">
          {STARS.map((star) => (
            <label
              key={star}
              className={cn(
                "rounded-sm p-1 has-focus-visible:ring-2 has-focus-visible:ring-accent-strong",
                disabled ? "cursor-not-allowed" : "cursor-pointer"
              )}
            >
              <input
                type="radio"
                name={name}
                className="sr-only"
                aria-label={t("pz-fields:rating", { value: star })}
                checked={rating === star}
                disabled={disabled}
                onChange={() => onChange(star)}
              />
              <Icon
                icon={star <= rating ? StarFilled : StarOutline}
                tint={star <= rating ? undefined : "placeholder"}
              />
            </label>
          ))}
        </div>
        {rating > 0 && !field.required && !disabled && (
          <span className="opacity-0 group-focus-within/rating:opacity-100 group-hover/rating:opacity-100 pointer-coarse:opacity-100">
            <IconButton
              variant="ghost"
              size="sm"
              aria-label={t("common.clear")}
              icon={<Icon icon={CloseOutline} />}
              onClick={() => onChange(null)}
            />
          </span>
        )}
      </div>
    </FieldFrame>
  );
}
