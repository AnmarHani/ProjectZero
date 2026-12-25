// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { formService } from "../form.service";
import type { TAnswer, TAnswers, TFilters, TItem, TSummary } from "../types";

export const A_PAGE = 50;
const STILL = { revalidateOnFocus: false, keepPreviousData: true };

export function useSummary(id: string) {
  const { data: user } = useUser();
  return useSWR<TSummary, TPzError>(user && ["pz-form-summary", user.id, id], () => formService.summary(id), STILL);
}

/** Asked again and again while the page is in sight, so that the number is that of this moment. */
export function useCount(id: string) {
  const { data: user } = useUser();
  return useSWR<{ count: number }, TPzError>(user && ["pz-form-count", user.id, id], () => formService.count(id), {
    refreshInterval: 10_000,
  });
}

export function useAnswers(id: string, filters: TFilters, page: number) {
  const { data: user } = useUser();
  return useSWR<TAnswers, TPzError>(
    user && ["pz-form-answers", user.id, id, filters, page],
    () => formService.answers(id, { ...filters, offset: page * A_PAGE }),
    STILL
  );
}

export function useAnswer(id: string, answerId: string | undefined) {
  const { data: user } = useUser();
  return useSWR<TAnswer & { items: TItem[] }, TPzError>(
    user && answerId && ["pz-form-answer", user.id, id, answerId],
    () => formService.answer(id, answerId!),
    { ...STILL, shouldRetryOnError: (error: TPzError) => error.code !== "not_found" }
  );
}
