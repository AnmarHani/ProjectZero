// SPDX-License-Identifier: AGPL-3.0-only

import {
  MenuRadioGroup,
  MenuRadioItem,
  MenuSubmenu,
  MenuSubmenuContent,
  MenuSubmenuTrigger,
} from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import { DisplayFilterCurrentValue } from "@/components/issues/issue-layouts/filters/header/display-filters/current-value";

type Props<T extends string> = {
  label: string;
  value: T;
  options: readonly T[];
  /** The key of the text for each option. */
  labels: Record<T, string>;
  onChange: (value: T) => void;
};

/** One line of Plane's Display menu, such as "Group by", with its choices beside it. */
export function DisplayChoice<T extends string>({ label, value, options, labels, onChange }: Props<T>) {
  const { t } = useTranslation();
  return (
    <MenuSubmenu>
      <MenuSubmenuTrigger
        label={label}
        trailing={<DisplayFilterCurrentValue>{t(labels[value])}</DisplayFilterCurrentValue>}
      />
      <MenuSubmenuContent>
        <MenuRadioGroup value={value} onValueChange={onChange}>
          {options.map((option) => (
            <MenuRadioItem key={option} value={option} label={t(labels[option])} />
          ))}
        </MenuRadioGroup>
      </MenuSubmenuContent>
    </MenuSubmenu>
  );
}
