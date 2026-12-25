/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { useEffect, useLayoutEffect, useRef } from "react"; // PROJECTZERO-PATCH(W5)
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { useTheme } from "next-themes";
// PROJECTZERO-PATCH(W3) begin
import { DirectionProvider } from "@makeplane/propel/components/direction-provider";
import { getDirection, useTranslation } from "@plane/i18n";
// PROJECTZERO-PATCH(W3) end
// hooks
import { useAppTheme } from "@/hooks/store/use-app-theme";
import { useRouterParams } from "@/hooks/store/use-router-params";
import { useUserProfile } from "@/hooks/store/user";

type TStoreWrapper = {
  children: ReactNode;
};

function StoreWrapper(props: TStoreWrapper) {
  const { children } = props;
  const { currentLocale } = useTranslation(); // PROJECTZERO-PATCH(W3)
  // theme
  const { setTheme } = useTheme();
  // router
  const params = useParams();
  // store hooks
  const { setQuery } = useRouterParams();
  const { setSidebarViewport } = useAppTheme(); // PROJECTZERO-PATCH(W5)
  const { data: userProfile } = useUserProfile();
  // Track if we've initialized theme from server (one-time only)
  const hasInitializedThemeRef = useRef(false);
  // Track current user to reset on logout/login
  const currentUserIdRef = useRef<string | undefined>(undefined);

  // PROJECTZERO-PATCH(W5) begin
  // Own the breakpoint once. The resizable sidebar mounts two copies of its children (main and peek).
  useLayoutEffect(() => {
    const phone = window.matchMedia("(width < 768px)");
    const sync = () => setSidebarViewport(phone.matches);
    sync();
    phone.addEventListener("change", sync);
    return () => phone.removeEventListener("change", sync);
  }, [setSidebarViewport]);
  // PROJECTZERO-PATCH(W5) end

  /**
   * Effect 1: Initial theme sync from server (one-time only)
   *
   * This effect runs ONCE per user session to load theme from server.
   * After initial load, all theme changes are localStorage-driven (next-themes).
   * This prevents a feedback loop where server updates trigger UI updates in a cycle.
   */
  useEffect(() => {
    const userId = userProfile?.id;

    // Reset initialization flag when user changes (logout/login)
    // This handles both logout (userId becomes undefined) and login (userId changes)
    if (userId !== currentUserIdRef.current) {
      hasInitializedThemeRef.current = false;
      currentUserIdRef.current = userId;
    }

    // Only initialize theme from server on FIRST load for this user
    if (!userProfile?.theme?.theme || hasInitializedThemeRef.current) {
      return; // Skip if already initialized or no profile data
    }

    // Apply theme from server profile (one-time only)
    // PROJECTZERO-PATCH(W3): somebody's own colours would replace the organization's
    setTheme(userProfile.theme.theme === "custom" ? "system" : userProfile.theme.theme);

    // Mark as initialized - prevents future syncs from server
    hasInitializedThemeRef.current = true;
  }, [userProfile?.id, userProfile?.theme?.theme, setTheme]);

  useEffect(() => {
    if (!params) return;
    setQuery(params);
  }, [params, setQuery]);

  // PROJECTZERO-PATCH(W3): menus and windows open towards the right side
  return <DirectionProvider direction={getDirection(currentLocale)}>{children}</DirectionProvider>;
}

export default observer(StoreWrapper);
