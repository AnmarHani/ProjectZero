// SPDX-License-Identifier: AGPL-3.0-only

import { useContext } from "react";
import { StoreContext } from "@/lib/store-context";
import type { OrgdeskRootStore } from "./root.store";

export const useOrgdesk = (): OrgdeskRootStore => useContext(StoreContext).orgdesk;
