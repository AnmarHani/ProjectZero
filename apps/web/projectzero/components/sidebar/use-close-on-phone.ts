// SPDX-License-Identifier: AGPL-3.0-only

import { useAppTheme } from "@/hooks/store/use-app-theme";

/** For everything in the sidebar that opens a page. On a phone the sidebar lies over it. */
export function useCloseOnPhone() {
  const { toggleSidebar } = useAppTheme();
  return () => {
    if (window.innerWidth < 768) toggleSidebar(true);
  };
}
