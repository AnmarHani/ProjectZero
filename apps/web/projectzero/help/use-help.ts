// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import useDebounce from "@/hooks/use-debounce";
import { helpService } from "@/projectzero/services/help.service";

/** Every group of the help center that this person may read. */
export const useHelpGroups = () => {
  const { currentLocale } = useTranslation();
  const { data: user } = useUser();
  return useSWR(user ? ["pz-help", user.id, currentLocale] : null, helpService.groups, { revalidateOnFocus: false });
};

/** What fits the typed words. `data` stays empty while nothing is typed. */
export const useHelpSearch = (typed: string) => {
  const { currentLocale } = useTranslation();
  const { data: user } = useUser();
  const asked = useDebounce(typed.trim(), 200);
  const isAsking = !!user && !!typed.trim() && !!asked;
  const { data, error, mutate } = useSWR(
    isAsking ? ["pz-help-search", user.id, currentLocale, asked] : null,
    () => helpService.search(asked),
    { keepPreviousData: true, revalidateOnFocus: false }
  );
  return { found: typed.trim() ? data : undefined, isSearching: !!typed.trim(), error, retry: mutate };
};
