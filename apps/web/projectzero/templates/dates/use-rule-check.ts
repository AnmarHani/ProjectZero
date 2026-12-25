/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useMemo } from "react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { renderFormattedPayloadDate } from "@plane/utils";
import useDebounce from "@/hooks/use-debounce";
import { templateService } from "@/projectzero/services/template.service";
import type { TPayload, TRuleAsk } from "@/projectzero/services/template.service";
import { itemsOf } from "../draft";

export type RuleSentence = { text: string; sentence: string; locale: string };

const NO_NAMES: Pick<TRuleAsk, "variables" | "items" | "cycles"> = { variables: [], items: [], cycles: [] };

/** What a rule may name: the variables, the work items by number and the cycles. */
export function namesOf(doc: TPayload): Pick<TRuleAsk, "variables" | "items" | "cycles"> {
  return {
    variables: doc.variables.map(({ key, type, name, currency }) => ({
      ...(type === "money" && /^[A-Z]{3}$/.test(currency ?? "") ? { currency } : {}),
      key,
      type,
      name: { en: name.en ?? "", ar: name.ar ?? "" },
    })),
    items: itemsOf(doc).map(({ n }) => n),
    cycles: (doc.cycles ?? []).map(({ n, name }) => ({ n, name: name ?? "" })),
  };
}

export function useRuleCheck(
  text: string,
  doc?: TPayload,
  example?: TRuleAsk["sample"],
  start?: string,
  wants: TRuleAsk["wants"] = "date"
) {
  const { currentLocale } = useTranslation();
  const names = useMemo(() => JSON.stringify(doc ? namesOf(doc) : NO_NAMES), [doc]);
  const asked = useDebounce(text.trim(), 300);
  const sampleStart = example?.start || start || renderFormattedPayloadDate(new Date()) || undefined;
  const sample = { ...example, start: sampleStart };
  const { data } = useSWR(asked ? ["pz-template-rule", currentLocale, asked, names, sample, wants] : null, () =>
    templateService.checkRule({
      rule: asked,
      wants,
      ...(JSON.parse(names) as ReturnType<typeof namesOf>),
      sample,
    })
  );
  const isCurrent = asked === text.trim();

  return { data, isCurrent };
}
