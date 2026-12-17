// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { resolveService } from "@/orgdesk/services/resolve.service";
import type { TRequestDetail } from "../types";
import { useChosen } from "./use-chosen";

/** Who resolves the request: one of those who may, or nobody. */
export function AssignSelect({ request: { id, assignee_ids, od } }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const [resolver, choose] = useChosen<string | null>(assignee_ids[0] ?? null, (person) =>
    resolveService.assign(id, person)
  );
  return (
    <MemberSelect
      memberIds={od.assignable.map((person) => person.id)}
      value={resolver}
      onChange={(person) => void choose(person || null)}
      clearable
      clearLabel={t("od-to-resolve:nobody")}
      placeholder={t("od-requests:not_assigned")}
      variant="select-ghost-md"
      className="h-8"
      tooltip={{ heading: t("od-requests:resolver"), emptyContent: t("od-requests:not_assigned") }}
    />
  );
}
