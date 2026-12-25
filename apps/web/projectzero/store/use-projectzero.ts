// SPDX-License-Identifier: AGPL-3.0-only

import { useContext } from "react";
import { StoreContext } from "@/lib/store-context";
import type { ProjectZeroRootStore } from "./root.store";

export const useProjectZero = (): ProjectZeroRootStore => useContext(StoreContext).projectzero;
