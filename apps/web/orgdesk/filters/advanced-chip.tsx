// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { FilterOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";

type ChipProps = {
  count: number;
  isOpen: boolean;
  disabled?: boolean;
  onClick: () => void;
};

/** Single summary chip replacing Plane's chips when a filter uses groups, relative dates, or extra comparisons. */
export function AdvancedChip({ count, isOpen, disabled, onClick }: ChipProps) {
  const { t } = useTranslation();
  return (
    <Button
      variant={isOpen ? "primary" : "secondary"}
      size="md"
      stretch="auto"
      icon={<Icon icon={FilterOutline} size="sm" />}
      label={t("od-filters:summary_chip", { count })}
      aria-expanded={isOpen}
      disabled={disabled}
      onClick={onClick}
    />
  );
}

type ButtonProps = {
  isOpen: boolean;
  disabled?: boolean;
  onClick: () => void;
};

/** "Advanced" trigger shown beside Plane's "Add filter" button for simple filters. */
export function AdvancedFilterButton({ isOpen, disabled, onClick }: ButtonProps) {
  const { t } = useTranslation();
  return (
    <Button
      variant={isOpen ? "secondary" : "ghost"}
      size="md"
      stretch="auto"
      label={t("od-filters:advanced")}
      aria-expanded={isOpen}
      disabled={disabled}
      onClick={onClick}
    />
  );
}
