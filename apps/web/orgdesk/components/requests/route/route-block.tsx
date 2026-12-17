// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { sinceText } from "@/orgdesk/i18n/dates";
import { isolated, label } from "@/orgdesk/i18n/label";
import type { TRequestColumn } from "../detail/blocks";
import { RequestStatusIcon } from "../status-chip";
import type { TRequestDetail } from "../types";
import { OrgdeskApprovalRoute } from "./approval-route";
import { useNames } from "./stop";
import { toStops } from "./stops";

type Props = { request: TRequestDetail; column?: TRequestColumn };

/** Whose move it is, in a sentence, and the whole way under it. A request without approval steps has only its status. */
export const RequestRoute = observer(function RequestRoute({ request: { od }, column }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const namesText = useNames();
  const steps = od.route.filter((stop) => stop.kind === "step");
  if (steps.length === 0) return null;

  const whoseMove = () => {
    const step = steps.find(({ state }) => state === "current");
    if (step) {
      const { number, name, since } = step;
      const at = { number, of: steps.length, name: isolated(label(name, currentLocale)) };
      if (od.waiting_for.length === 0) return t("od-approvals:status.nobody", at);
      const isYours = od.waiting_for.some(({ id }) => id === currentUser?.id);
      return t(`od-approvals:status.${isYours ? "you" : "others"}`, {
        ...at,
        people: namesText(od.waiting_for.map(({ display_name }) => display_name)),
        since: since ? sinceText(since, currentLocale) : "",
      });
    }
    if (od.status.standard !== "changes_requested") return "";
    return od.group === "needs_you"
      ? t("od-approvals:status.your_changes")
      : t("od-approvals:status.changes", { name: isolated(od.requester?.display_name ?? "") });
  };

  return (
    <section
      aria-label={t("od-approvals:route")}
      className="flex flex-col gap-4 rounded-lg border border-subtle-1 p-4 text-body-xs-regular text-secondary"
    >
      <p className="flex items-start gap-2">
        <RequestStatusIcon status={od.status.standard} className="mt-0.5 size-4" />
        <span>
          <strong className="text-body-xs-semibold text-primary">{od.status.label}.</strong> {whoseMove()}
        </span>
      </p>
      <OrgdeskApprovalRoute
        stops={toStops(od.route, od.department.label)}
        direction={column === "main" ? "across" : "down"}
      />
    </section>
  );
});
