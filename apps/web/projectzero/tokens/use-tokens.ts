// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { tokensService } from "@/projectzero/services/tokens.service";
import type { TArea, TToken, TTokenRules } from "./types";

const once = { revalidateOnFocus: false };

/** The names of what a token may be used for. The server writes them in the language of the reader. */
export function useAreas() {
  const { currentLocale } = useTranslation();
  return useSWR<TArea[], TPzError>(["pz-token-areas", currentLocale], tokensService.areas, once);
}

export const useTokenRules = () => useSWR<TTokenRules, TPzError>("pz-token-rules", tokensService.rules);

/** The tokens of a service account, or the reader's own. */
export function useTokens(accountId?: string) {
  const { data: currentUser } = useUser();
  const key = accountId ?? currentUser?.id;
  return useSWR<TToken[], TPzError>(key ? ["pz-tokens", key] : null, tokensService.of(accountId).list);
}
