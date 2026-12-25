/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { Icon as PropelIcon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { MoreVerticalOutline } from "@makeplane/propel/icons";
import { getRenderableItems, resolveItemVariant } from "@plane/blocks/context-menu";
import type { TContextMenuItem } from "@plane/blocks/context-menu";
import { useTranslation } from "@plane/i18n";
import { getIconForLink } from "@plane/utils";

export type TLinkItemBlockProps = {
  title: string;
  url: string;
  createdAt?: Date | string;
  menuItems?: TContextMenuItem[];
  onClick?: () => void;
};

export function LinkItemBlock(props: TLinkItemBlockProps) {
  // props
  const { title, url, menuItems, onClick } = props; // PROJECTZERO-PATCH(W30)
  // plane hooks
  const { t } = useTranslation();
  // icons
  const Icon = getIconForLink(url);
  return (
    // PROJECTZERO-PATCH(W30) begin: a row like the others on the overview, without its age
    <div className="group flex h-11 min-w-0 items-center border-b border-subtle px-page-x last:border-b-0 hover:bg-layer-transparent-hover">
      {/* the card body is its own button so the menu trigger is not nested inside a clickable ancestor */}
      <button
        type="button"
        onClick={onClick}
        className="flex h-full min-w-0 flex-1 cursor-pointer items-center gap-2 outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset"
      >
        <Icon className="size-4 shrink-0 text-tertiary group-hover:text-primary" />
        <bdi className="min-w-0 flex-1 truncate text-start text-body-xs-medium text-primary">{title}</bdi>
      </button>
      {menuItems && (
        <div className="hidden group-focus-within:block group-hover:block has-[[data-popup-open]]:block max-md:block">
          <Menu>
            <MenuTrigger
              render={
                <IconButton
                  variant="ghost"
                  size="sm"
                  aria-label={t("aria_labels.common.more_actions")}
                  icon={<PropelIcon icon={MoreVerticalOutline} />}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              {getRenderableItems(menuItems).map((item) => (
                <MenuItem
                  key={item.key}
                  variant={resolveItemVariant(item)}
                  icon={item.icon ? <PropelIcon icon={item.icon} /> : undefined}
                  label={item.title ?? ""}
                  description={item.description}
                  disabled={item.disabled}
                  onClick={() => item.action()}
                />
              ))}
            </MenuContent>
          </Menu>
        </div>
      )}
      {/* PROJECTZERO-PATCH(W30) end */}
    </div>
  );
}
