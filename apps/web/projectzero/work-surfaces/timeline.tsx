// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { createContext, useContext, type ReactNode } from "react";
import { SIDEBAR_WIDTH } from "@/components/gantt-chart/constants";
import useSize from "@/hooks/use-window-size";

/** Only a read-only chart can shrink the sidebar. The project drag math assumes a fixed sidebar. */
const Width = createContext<number | null>(null);
export const useTimelineWidth = () => useContext(Width);
export function WorkTimeline({ children }: { children: ReactNode }) {
  const [screen] = useSize();
  const width = Math.min(SIDEBAR_WIDTH, Math.floor(screen / 2));
  return <Width.Provider value={width}>{children}</Width.Provider>;
}
