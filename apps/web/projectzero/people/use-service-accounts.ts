// SPDX-License-Identifier: AGPL-3.0-only

import useSWR, { useSWRConfig } from "swr";
import type { IUserLite } from "@plane/types";
import { useUser } from "@/hooks/store/user";
import { tokensService } from "@/projectzero/services/tokens.service";
import { keepServiceAccounts } from "./service-accounts";

const KEY = "pz-service-account-names";
const NONE: IUserLite[] = [];

const load = async (): Promise<IUserLite[]> => {
  const accounts = (await tokensService.names()).map(({ id, display_name: name, avatar_url: picture }) => ({
    id,
    display_name: name,
    first_name: name,
    last_name: "",
    avatar_url: picture ?? "",
    is_bot: true,
  }));
  keepServiceAccounts(accounts);
  return accounts;
};

/** Reads their names once. Called above all pages, so that `serviceAccount` finds them. */
export function useServiceAccounts(): IUserLite[] {
  const { data: currentUser } = useUser();
  const { data } = useSWR(currentUser ? [KEY, currentUser.id] : null, load, {
    revalidateIfStale: false,
    revalidateOnFocus: false,
  });
  return data ?? NONE;
}

/** After one was made, renamed or deleted. */
export function useReloadServiceAccounts() {
  const { mutate } = useSWRConfig();
  return () => mutate((key) => key === "pz-service-accounts" || (Array.isArray(key) && key[0] === KEY));
}
