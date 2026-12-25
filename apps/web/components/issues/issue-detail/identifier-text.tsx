/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { setToast } from "@plane/blocks/toast";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W94)
import type { TIdentifierTextProps, TIdentifierTextVariant, TIssueIdentifierSize } from "@plane/types";
import { cn } from "@plane/utils";

const SIZE_MAP: Record<TIssueIdentifierSize, string> = {
  xs: "text-caption-md-medium",
  sm: "text-caption-md-medium",
  md: "text-caption-md-medium",
  lg: "text-caption-md-medium",
};

const VARIANT_MAP: Record<TIdentifierTextVariant, string> = {
  default: "text-tertiary",
  secondary: "text-secondary",
  tertiary: "text-tertiary",
  primary: "text-primary",
  "primary-subtle": "text-primary/80",
  success: "text-success-primary",
};

export function IdentifierText(props: TIdentifierTextProps) {
  const { identifier, enableClickToCopyIdentifier = false, size = "lg", variant = "default" } = props;
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W94)
  // handlers
  const handleCopyIssueIdentifier = () => {
    if (enableClickToCopyIdentifier) {
      navigator.clipboard
        .writeText(identifier)
        .then(() => {
          setToast({
            type: "success",
            title: t("pz-screens:number.copied"), // PROJECTZERO-PATCH(W94)
          });
          return;
        })
        .catch(() => {
          console.error("Failed to copy work item ID");
        });
    }
  };

  const textSizeClassName = SIZE_MAP[size];
  const variantClassName = VARIANT_MAP[variant];

  if (!enableClickToCopyIdentifier) {
    return (
      <span
        className={cn(
          "text-caption-md-medium whitespace-nowrap text-tertiary tabular-nums",
          textSizeClassName,
          variantClassName
        )}
      >
        {identifier}
      </span>
    );
  }

  return (
    <Tooltip label={t("pz-screens:number.copy")} disabled={!enableClickToCopyIdentifier}>
      <button
        type="button"
        className={cn(
          "text-caption-md-medium whitespace-nowrap text-tertiary tabular-nums",
          textSizeClassName,
          variantClassName,
          {
            "cursor-pointer": enableClickToCopyIdentifier,
          }
        )}
        onClick={handleCopyIssueIdentifier}
        disabled={!enableClickToCopyIdentifier}
      >
        {identifier}
      </button>
    </Tooltip>
  );
}
