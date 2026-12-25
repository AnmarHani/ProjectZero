// SPDX-License-Identifier: AGPL-3.0-only

import { createContext, useContext } from "react";
import { NO_QUICK } from "./quick";
import type { TQuick } from "./quick";

/** The choices of the bar above the widgets, for whatever asks the server about one of them. */
export const QuickContext = createContext<TQuick>(NO_QUICK);

export const useQuick = () => useContext(QuickContext);
