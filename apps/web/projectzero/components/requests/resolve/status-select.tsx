// SPDX-License-Identifier: AGPL-3.0-only

import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { resolveService } from "@/projectzero/services/resolve.service";
import { RequestStatusIcon } from "../status-chip";
import type { TRequestDetail } from "../types";
import { useChosen } from "./use-chosen";

type TOption = TRequestDetail["pz"]["statuses"][number];

/** Plane's dropdown for the state of a work item, with the statuses that the person may set by hand. */
export function ProjectZeroStatusSelect({ request }: { request: TRequestDetail }) {
  const { id, pz, assignee_ids, state_id } = request;
  const { t } = useTranslation();
  const [chosen, choose] = useChosen(state_id, (next) => {
    const status = pz.statuses.find((one) => one.state_id === next);
    return status ? resolveService.setStatus(id, status.standard, status.id) : Promise.resolve();
  });
  const value = pz.statuses.find((status) => status.state_id === chosen) ?? { ...pz.status, id: "", state_id: "" };
  const isTaken = assignee_ids.length > 0;
  // In work without a resolver it would be in nobody's list, and nobody could take it.
  const needsResolver = ({ standard: next }: TOption) =>
    !isTaken && (next === "in_progress" || next === "waiting_for_requester");
  const consequence = (status: TOption) => {
    if (needsResolver(status)) return t("pz-to-resolve:status.needs_resolver");
    return isTaken && status.standard === "open" ? t("pz-to-resolve:status.open") : undefined;
  };
  return (
    <Select<TOption>
      getValues={() => pz.statuses}
      value={value}
      getOptionValue={(status) => status.state_id}
      getOptionLabel={(status) => status.label}
      getOptionIcon={(status) => <RequestStatusIcon status={status.standard} className="size-4" />}
      getOptionDescription={consequence}
      getOptionDisabled={needsResolver}
      onChange={(status) => void choose(status)}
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
