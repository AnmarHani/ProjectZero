/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useRef, useState } from "react"; // PROJECTZERO-PATCH(W5)
import { observer } from "mobx-react";
// plane helpers
import { useOutsideClickDetector } from "@plane/hooks";
import { useTranslation } from "@plane/i18n";
import { PreferencesOutline } from "@makeplane/propel/icons";
import { ScrollArea } from "@makeplane/propel/components/scroll-area";
// components
import { CustomizeNavigationDialog } from "@/components/navigation/customize-navigation-dialog";
// hooks
import { useAppTheme } from "@/hooks/store/use-app-theme";
// PROJECTZERO-PATCH(W5): StoreWrapper handles the phone breakpoint once.
// plane web components
// PROJECTZERO-PATCH(W19): the edition badge is not shown
import { AppSidebarToggleButton } from "./sidebar-toggle-button";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Icon } from "@makeplane/propel/components/icon";

type TSidebarWrapperProps = {
  children: React.ReactNode;
  quickActions?: React.ReactNode;
};

export const SidebarWrapper = observer(function SidebarWrapper(props: TSidebarWrapperProps) {
  const { children, quickActions } = props;
  // translation
  const { t } = useTranslation();
  // state
  const [isCustomizeNavDialogOpen, setIsCustomizeNavDialogOpen] = useState(false);
  // store hooks
  const { toggleSidebar, sidebarCollapsed } = useAppTheme();
  // refs
  const ref = useRef<HTMLDivElement>(null);

  // PROJECTZERO-PATCH(W5) begin
  useOutsideClickDetector(ref, () => {
    if (sidebarCollapsed === false && window.innerWidth < 768 && !ref.current?.closest("[inert]")) {
      toggleSidebar(true);
    }
  });
  // PROJECTZERO-PATCH(W5) end

  return (
    <>
      <CustomizeNavigationDialog isOpen={isCustomizeNavDialogOpen} onClose={() => setIsCustomizeNavDialogOpen(false)} />
      <div ref={ref} className="relative flex h-full w-full animate-fade-in flex-col pt-2.5">
        {/* PROJECTZERO-PATCH(W5) begin: no title, the name of the organization is above this and heads its section */}
        <div className="flex items-center gap-2 px-3">
          <div className="min-w-0 flex-1">{quickActions}</div>
          <div className="flex shrink-0 items-center gap-1">
            <IconButton
              size="md"
              variant="ghost"
              icon={<Icon icon={PreferencesOutline} />}
              aria-label={t("customize_navigation")}
              onClick={() => setIsCustomizeNavDialogOpen(true)}
            />
            <AppSidebarToggleButton />
          </div>
        </div>
        {/* PROJECTZERO-PATCH(W5) end */}

        <div className="flex min-h-0 flex-1 flex-col">
          <ScrollArea orientation="vertical" visibility="auto" size="sm">
            <div className="flex min-h-full w-full flex-col gap-3 overflow-x-hidden px-3 pt-3 pb-3">{children}</div>
          </ScrollArea>
        </div>
        {/* PROJECTZERO-PATCH(W19): the bar that held only the edition badge is gone */}
      </div>
    </>
  );
});
