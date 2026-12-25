// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback } from "react";
import useSWR, { useSWRConfig } from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestService } from "@/projectzero/services/request.service";

const isNotFound = (error?: TPzError) => error?.code === "not_found";

/** One request by its ID or number. `isMissing`: it does not exist, or this person may not open it. */
export function useRequest(ref: string | undefined) {
  const { data: currentUser } = useUser();
  const { data, error, mutate } = useSWR(
    currentUser && ref ? ["pz-request", currentUser.id, ref.toUpperCase()] : null,
    ([, , key]) => requestService.find(key),
    { shouldRetryOnError: (refusal: TPzError) => !isNotFound(refusal) }
  );
  const isMissing = isNotFound(error);
  // Whoever may no longer open it does not keep the copy from before either.
  return { request: isMissing ? undefined : data, isMissing, error: error as TPzError | undefined, retry: mutate };
}

/** Plane's inbox and the number on it: a command may have dealt with what a notice asks for. */
const IS_INBOX = /^WORKSPACE_(UNREAD_)?NOTIFICATION_/;

/** Loads again what is on screen about requests: the open one, the lists and the counts. Use it after a command. */
export function useRefreshRequests() {
  const { cache, mutate } = useSWRConfig();
  return useCallback(
    () =>
      Promise.all(
        [...cache.keys()]
          .filter((key) => key.includes('"pz-request') || key.includes('"pz-tree"') || IS_INBOX.test(key))
          .map((key) => mutate(key))
      ),
    [cache, mutate]
  );
}

/** Forgets a request that is left after a decision. Otherwise it would come back for a moment as it was before. */
export function useForgetRequest() {
  const { data: currentUser } = useUser();
  const { mutate } = useSWRConfig();
  return (number: string) =>
    mutate(["pz-request", currentUser?.id, number.toUpperCase()], undefined, { revalidate: false });
}

const openRequest = () => document.querySelector<HTMLElement>("[data-request-state]");

/** Runs a command on a request. When the server refuses, its sentence is the toast. Either way the screen shows what
 * is true now. What was pressed may be gone then: the keyboard goes on at `next` and not at the top of the page. */
export function useRequestCommand(next: () => HTMLElement | null = openRequest) {
  const { t } = useTranslation();
  const refresh = useRefreshRequests();
  return async (run: () => unknown) => {
    try {
      await run();
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({ type: "error", title: t("pz-requests:not_done"), message: message || t("pz-common:try_again") });
    }
    await refresh();
    setTimeout(() => document.activeElement === document.body && next()?.focus());
  };
}
