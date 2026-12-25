// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { sinceText } from "@/projectzero/i18n/dates";
import { isolated, label } from "@/projectzero/i18n/label";
import { askerOf } from "../asker";
import type { TRequestColumn } from "../detail/blocks";
import { RequestStatusIcon } from "../status-chip";
import type { TRequestDetail } from "../types";
import { ProjectZeroApprovalRoute } from "./approval-route";
import { useNames } from "./stop";
import { toStops } from "./stops";

type Props = { request: TRequestDetail; column?: TRequestColumn };

/** Whose move it is, in a sentence, and the whole way under it. A request without approval steps has only its status. */
export const RequestRoute = observer(function RequestRoute({ request: { pz }, column }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const namesText = useNames();
  const steps = pz.route.filter((stop) => stop.kind === "step");
  if (steps.length === 0) return null;

  const whoseMove = () => {
    const step = steps.find(({ state }) => state === "current");
    if (step) {
      const { number, name, since } = step;
      const at = { number, of: steps.length, name: isolated(label(name, currentLocale)) };
      if (pz.waiting_for.length === 0) return t("pz-approvals:status.nobody", at);
      const isYours = pz.waiting_for.some(({ id }) => id === currentUser?.id);
      return t(`pz-approvals:status.${isYours ? "you" : "others"}`, {
        ...at,
        people: namesText(pz.waiting_for.map(({ display_name }) => display_name)),
        since: since ? sinceText(since, currentLocale) : "",
      });
    }
    if (pz.status.standard !== "changes_requested") return "";
    return pz.group === "needs_you"
      ? t("pz-approvals:status.your_changes")
      : t("pz-approvals:status.changes", { name: isolated(askerOf(pz)?.display_name ?? "") });
  };

  return (
    <section
      aria-label={t("pz-approvals:route")}
      className="flex flex-col gap-4 rounded-lg border border-subtle-1 p-4 text-body-xs-regular text-secondary"
    >
      <p className="flex items-start gap-2">
        <RequestStatusIcon status={pz.status.standard} className="mt-0.5 size-4" />
        <span>
          <strong className="text-body-xs-semibold text-primary">{pz.status.label}.</strong> {whoseMove()}
        </span>
      </p>
      <ProjectZeroApprovalRoute
        stops={toStops(pz.route, pz.department.label)}
        direction={column === "main" ? "across" : "down"}
      />
    </section>
  );
});
