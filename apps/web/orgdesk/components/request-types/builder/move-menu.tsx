// SPDX-License-Identifier: AGPL-3.0-only

import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { ArrowDownOutline, ArrowUpOutline, DeleteOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";

type Props = {
  /** Of the button, with the name of the row. */
  label: string;
  /** Null when the row is already the first or the last one. */
  onUp: (() => void) | null;
  onDown: (() => void) | null;
  remove: { label: string; onClick: () => void } | null;
};

/** What dragging does, for the keyboard, and the way to take a row out. */
export function MoveMenu({ label, onUp, onDown, remove }: Props) {
  const { t } = useTranslation();
  return (
    <Menu>
      <MenuTrigger
        render={
          <IconButton variant="ghost" size="sm" aria-label={label} icon={<Icon icon={MoreHorizontalOutline} />} />
        }
      />
      <MenuContent side="bottom" align="end">
        <MenuItem
          icon={<Icon icon={ArrowUpOutline} />}
          label={t("od-request-types:form.move_up")}
          disabled={!onUp}
          onClick={() => onUp?.()}
        />
        <MenuItem
          icon={<Icon icon={ArrowDownOutline} />}
          label={t("od-request-types:form.move_down")}
          disabled={!onDown}
          onClick={() => onDown?.()}
        />
        {remove && (
          <MenuItem
            variant="danger"
            icon={<Icon icon={DeleteOutline} />}
            label={remove.label}
            onClick={remove.onClick}
          />
        )}
      </MenuContent>
    </Menu>
  );
}
