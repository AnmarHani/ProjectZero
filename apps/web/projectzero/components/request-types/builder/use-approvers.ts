// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { useMember } from "@/hooks/store/use-member";
import { useAudienceOptions } from "@/projectzero/components/audience-entry";
import type { TEntry } from "@/projectzero/services/access.service";
import type { TChainStep, TStepApprover } from "../types";
import { keyOfApprover, reachesSeveral } from "./chain";

/** The approvers of a step by name. The draft keeps only their IDs. Read it inside an observer. */
export const useApprovers = () => {
  const { t, currentLocale } = useTranslation();
  const { getUserDetails } = useMember();
  const { data: options } = useAudienceOptions();

  const nameOf = (kind: TEntry["kind"], id: string) => {
    if (kind === "role") return t(`pz-access:by_role.${id}`);
    if (kind === "person") return getUserDetails(id)?.display_name ?? t("pz-access:gone");
    if (!options) return "…";
    return options.find((option) => option.kind === kind && option.id === id)?.label ?? t("pz-access:gone");
  };
  const entriesOf = (lines: TStepApprover[]): TEntry[] =>
    lines.map((approver) => {
      const id = keyOfApprover(approver);
      return { kind: approver.kind, id, label: nameOf(approver.kind, id) };
    });
  /** Who decides, in one line of words. */
  const describeStep = (step: TChainStep) => {
    const names = new Intl.ListFormat(currentLocale, { type: "unit" }).format(
      entriesOf(step.approvers).map((one) => one.label)
    );
    if (!names) return t("pz-request-types:approval.nobody");
    return reachesSeveral(step) ? t(`pz-request-types:approval.by_${step.rule}`, { names }) : names;
  };
  return {
    entriesOf,
    describeStep,
    departmentName: (id: string) => options?.find((one) => one.kind === "department" && one.id === id)?.label,
  };
};
