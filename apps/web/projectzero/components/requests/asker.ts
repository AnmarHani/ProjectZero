// SPDX-License-Identifier: AGPL-3.0-only

import { AUTOMATION_ID } from "@/projectzero/people/automation";
import { serviceAccount } from "@/projectzero/people/service-accounts";
import type { TRequestDetail } from "./types";

/** Who changes it when it is sent back. A program cannot, so there it is the person who looks after it. */
export const askerOf = ({ requester, looked_after_by }: Pick<TRequestDetail["pz"], "requester" | "looked_after_by">) =>
  requester && (requester.id === AUTOMATION_ID || serviceAccount(requester.id))
    ? (looked_after_by ?? requester)
    : requester;
