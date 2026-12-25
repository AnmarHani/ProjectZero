// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { TemplatesOutline } from "@makeplane/propel/icons";
import type { TContextMenuItem } from "@plane/blocks/context-menu";
import type { TSaveSource } from "../save-as.store";
import { maySave } from "./kinds";

type MenuContext = { can: Parameters<typeof maySave>[1]; title: string; open: (source: TSaveSource) => void };

export function saveAsTemplateItem(
  source: TSaveSource | undefined,
  { can, title, open }: MenuContext
): TContextMenuItem | null {
  if (!source || !maySave(source, can)) return null;
  return {
    key: "pz-save-as-template",
    title,
    icon: TemplatesOutline,
    shouldRender: true,
    action: () => {
      // Menus are portalled, so document.activeElement is the menu item, not the button in the row.
      const menu = document.activeElement?.closest('[role="menu"]');
      const trigger = Array.from(
        document.querySelectorAll<HTMLElement>('[aria-haspopup="menu"][aria-expanded="true"]')
      );
      const returnTo = trigger.find((button) => button.getAttribute("aria-controls") === menu?.id) ?? trigger.at(-1);
      open({ ...source, returnTo });
    },
  };
}
