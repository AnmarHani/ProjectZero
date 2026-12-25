// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { resolveService } from "@/projectzero/services/resolve.service";
import type { TRequestDetail } from "../types";
import { useChosen } from "./use-chosen";

/** Who resolves the request: one of those who may, or nobody. */
export function AssignSelect({ request: { id, assignee_ids, pz } }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const [resolver, choose] = useChosen<string | null>(assignee_ids[0] ?? null, (person) =>
    resolveService.assign(id, person)
  );
  return (
    <MemberSelect
      memberIds={pz.assignable.map((person) => person.id)}
      value={resolver}
      onChange={(person) => void choose(person || null)}
      clearable
      clearLabel={t("pz-to-resolve:nobody")}
      placeholder={t("pz-requests:not_assigned")}
      variant="select-ghost-md"
      className="h-8"
      tooltip={{ heading: t("pz-requests:resolver"), emptyContent: t("pz-requests:not_assigned") }}
    />
  );
}
