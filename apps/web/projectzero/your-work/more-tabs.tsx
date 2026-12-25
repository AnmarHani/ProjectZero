// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { ChevronDownOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";

/** The tabs that are opened less often, behind the others. Looks like one of them. */
export function MoreTabs({ tabs }: { tabs: { key: string; label: string; href: string }[] }) {
  const { t } = useTranslation();
  return (
    <Menu>
      <MenuTrigger
        render={
          <button
            type="button"
            className="flex h-7 shrink-0 cursor-pointer items-center gap-1 rounded-md px-2 text-body-sm-medium text-tertiary transition-colors outline-none hover:bg-layer-transparent-hover hover:text-secondary focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset data-popup-open:bg-layer-transparent-hover"
          />
        }
      >
        {t("sidebar.more")}
        <ChevronDownOutline className="size-3.5" aria-hidden="true" />
      </MenuTrigger>
      <MenuContent side="bottom" align="end">
        {tabs.map(({ key, label, href }) => (
          <MenuItem key={key} render={<Link href={href} />} label={label} />
        ))}
      </MenuContent>
    </Menu>
  );
}
