// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback } from "react";
import useSWR, { useSWRConfig } from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { placeService } from "@/orgdesk/services/place.service";
import type { TMove } from "@/orgdesk/services/place.service";
import { moved, withPages } from "./tree";

/** The places that the signed-in person may open, and moving one of them. */
export function useTree() {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const {
    data: tree,
    error,
    mutate,
  } = useSWR(currentUser ? ["od-tree", currentUser.id] : null, () => placeService.tree().then(withPages));

  /** Shown at once, and put back if the server refuses. */
  const move = useCallback(
    async (to: TMove) => {
      const send = async () => {
        await placeService.move(to);
        return undefined;
      };
      try {
        await mutate(send, {
          optimisticData: (now) => moved(now!, to),
          populateCache: false,
          rollbackOnError: true,
        });
      } catch (refusal) {
        setToast({
          type: "error",
          title: t("od-places:not_moved"),
          message: (refusal as TOdError).message || t("od-common:try_again"),
        });
      }
    },
    [mutate, t]
  );

  return { tree, error, reload: mutate, move };
}

/** After something was added, renamed or taken away. */
export function useReloadTree() {
  const { mutate } = useSWRConfig();
  return useCallback(() => mutate((key) => Array.isArray(key) && key[0] === "od-tree"), [mutate]);
}
