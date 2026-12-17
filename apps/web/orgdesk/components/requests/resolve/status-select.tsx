// SPDX-License-Identifier: AGPL-3.0-only

import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { resolveService } from "@/orgdesk/services/resolve.service";
import { RequestStatusIcon } from "../status-chip";
import type { TRequestDetail } from "../types";
import { useChosen } from "./use-chosen";

type TOption = TRequestDetail["od"]["statuses"][number];

/** Plane's dropdown for the state of a work item, with the statuses that the person may set by hand. */
export function OrgdeskStatusSelect({ request: { id, od, assignee_ids } }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const [standard, choose] = useChosen(od.status.standard, (status) => resolveService.setStatus(id, status));
  const value = od.statuses.find((status) => status.standard === standard) ?? od.status;
  const isTaken = assignee_ids.length > 0;
  // In work without a resolver it would be in nobody's list, and nobody could take it.
  const needsResolver = ({ standard: next }: TOption) =>
    !isTaken && (next === "in_progress" || next === "waiting_for_requester");
  const consequence = (status: TOption) => {
    if (needsResolver(status)) return t("od-to-resolve:status.needs_resolver");
    return isTaken && status.standard === "open" ? t("od-to-resolve:status.open") : undefined;
  };
  return (
    <Select<TOption>
      getValues={() => od.statuses}
      value={value}
      getOptionValue={(status) => status.standard}
      getOptionLabel={(status) => status.label}
      getOptionIcon={(status) => <RequestStatusIcon status={status.standard} className="size-4" />}
      getOptionDescription={consequence}
      getOptionDisabled={needsResolver}
      onChange={(status) => void choose(status as TOption["standard"])}
      showSearch={false}
      pinSelected={false}
    >
      <Select.Trigger<TOption>
        variant="select-ghost-md"
        className="h-8"
        prependIcon={<RequestStatusIcon status={value.standard} className="size-4" />}
        tooltip={{ heading: t("common.status") }}
      >
        <bdi className="min-w-0 grow truncate text-start">{value.label}</bdi>
      </Select.Trigger>
    </Select>
  );
}
