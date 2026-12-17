// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuTrigger } from "@makeplane/propel/components/menu";
import { MoreHorizontalOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";

/** The three dots of a place. `name` is that of the place. */
export function PlaceMenu({ name, children }: { name: string; children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <Menu>
      <MenuTrigger
        render={
          <IconButton
            variant="ghost"
            size="xs"
            icon={<Icon icon={MoreHorizontalOutline} />}
            aria-label={t("od-places:more", { name })}
          />
        }
      />
      <MenuContent side="bottom" align="start">
        {children}
      </MenuContent>
    </Menu>
  );
}
