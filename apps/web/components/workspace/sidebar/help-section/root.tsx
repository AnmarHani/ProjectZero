/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// ORGDESK-PATCH(W19) begin
import { useState } from "react";
import { observer } from "mobx-react";
import { HelpOutline } from "@makeplane/propel/icons";
// ORGDESK-PATCH(W19) end
import { useTranslation } from "@plane/i18n";
// ui
// ORGDESK-PATCH(W19) begin
import { Menu, MenuContent, MenuTrigger } from "@makeplane/propel/components/menu";
// ORGDESK-PATCH(W19) end
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { IconButton } from "@makeplane/propel/elements/icon-button";
// ORGDESK-PATCH(W19) begin
import { AboutDialog } from "@/orgdesk/help/about-dialog";
import { OrgdeskHelpMenuItems } from "@/orgdesk/help/help-menu-items";
// ORGDESK-PATCH(W19) end

export const HelpMenuRoot = observer(function HelpMenuRoot() {
  // store hooks
  const { t } = useTranslation();
  const [isAboutOpen, setIsAboutOpen] = useState(false); // ORGDESK-PATCH(W19)

  return (
    <>
      <Menu>
        <Tooltip label={t("power_k.group_titles.help")} side="bottom">
          <MenuTrigger
            render={
              <IconButton
                variant="ghost"
                size="md"
                aria-label={t("power_k.group_titles.help")}
                render={<button type="button" className="data-popup-open:bg-layer-transparent-active" />}
              >
                <HelpOutline className="size-4.5" />
              </IconButton>
            }
          />
        </Tooltip>
        {/* ORGDESK-PATCH(W19) begin */}
        <MenuContent side="bottom" align="end">
          <OrgdeskHelpMenuItems onAbout={() => setIsAboutOpen(true)} />
        </MenuContent>
        {/* ORGDESK-PATCH(W19) end */}
      </Menu>
      {/* ORGDESK-PATCH(W19) */}
      <AboutDialog isOpen={isAboutOpen} onClose={() => setIsAboutOpen(false)} />
    </>
  );
});
