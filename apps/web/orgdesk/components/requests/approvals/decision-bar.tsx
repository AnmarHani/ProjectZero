// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { flushSync } from "react-dom";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { TickOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { isolated } from "@/orgdesk/i18n/label";
import { approvalService } from "@/orgdesk/services/approval.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { requestService } from "@/orgdesk/services/request.service";
import { RequestBarFrame } from "../detail/bar-frame";
import { useRefreshRequests } from "../detail/use-request";
import type { TDecision, TMyAssignment, TRequestDetail, TRequestRow } from "../types";
import { DecidedNotice } from "./decided-notice";

type TKind = TDecision["decision"];
type TWithReason = Exclude<TKind, "approve">;
/** `asking`: which of the two has its reason field open. */
type TUnsent = { asking: TWithReason | null; comment: string };

/** A reason that was written and not sent stays, also when the panel is closed and opened again. */
const unsent = new Map<string, TUnsent>();

const decisionsOn = ({ od }: TRequestDetail, stepNumber?: number): TDecision[] =>
  od.route.flatMap((stop) => (stop.kind === "step" && stop.number === stepNumber ? stop.decisions : []));

type Props = {
  request: TRequestDetail;
  assignment: TMyAssignment;
  /** There is nothing to decide here any more. Called before the request is loaded again. */
  onDone?: () => unknown;
};

/** The three answers of an approver. An answer is final, so the server has the last word on what was recorded. */
export const OrgdeskDecisionBar = observer(function OrgdeskDecisionBar({ request, assignment, onDone }: Props) {
  const { id, step_number: stepNumber, step_name: stepName } = assignment;
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const refresh = useRefreshRequests();
  const [{ asking, comment }, setAnswer] = useState<TUnsent>(() => unsent.get(id) ?? { asking: null, comment: "" });
  const [isReasonMissing, setIsReasonMissing] = useState(false);
  const [busy, setBusy] = useState<TKind | null>(null);
  const [notice, setNotice] = useState("");
  const isRunning = useRef(false);
  const form = useRef<HTMLFormElement>(null);
  const buttons = useRef<Partial<Record<TWithReason, HTMLButtonElement | null>>>({});

  useEffect(() => void unsent.set(id, { asking, comment }), [id, asking, comment]);

  const requester = request.od.requester && isolated(request.od.requester.display_name);

  const goToReason = () => form.current?.querySelector("textarea")?.focus();

  const ask = (decision: TWithReason) => {
    setNotice("");
    flushSync(() => setAnswer({ asking: decision, comment }));
    goToReason();
  };

  const stopAsking = () => {
    if (busy || !asking) return;
    setIsReasonMissing(false);
    setNotice("");
    flushSync(() => setAnswer({ asking: null, comment }));
    buttons.current[asking]?.focus();
  };

  const whatNow = (decision: TKind, { od }: TRequestRow | TRequestDetail) => {
    const number = isolated(od.number);
    if (decision !== "approve") return requester ? t("od-approvals:recorded.reason", { name: requester }) : undefined;
    if (od.step?.number === stepNumber) return t("od-approvals:recorded.same_step", { number });
    if (od.step)
      return t("od-approvals:recorded.next_step", { number, step: od.step.number, name: isolated(od.step.name) });
    if (od.status.standard !== "open") return undefined;
    return t("od-approvals:recorded.work", { number, department: isolated(od.department.label) });
  };

  const leave = async (toast: Parameters<typeof setToast>[0]) => {
    unsent.delete(id);
    setToast(toast);
    await onDone?.();
    await refresh();
  };

  const finish = (decision: TKind, now: TRequestRow | TRequestDetail) =>
    leave({ type: "success", title: t(`od-approvals:recorded.${decision}`), message: whatNow(decision, now) });

  /** The answer of the server got lost, or the step was decided before. What the request says now is what counts. */
  const lookUp = async () => {
    const now = await requestService.find(request.id).catch((error: TOdError) => error);
    if ("code" in now) {
      if (now.code === "not_found") return leave({ type: "info", title: t("od-requests:missing") });
      return setNotice(t("od-approvals:decide.no_answer"));
    }
    const mine = decisionsOn(now, stepNumber).find(({ by }) => by?.id === currentUser?.id);
    if (mine) return finish(mine.decision, now);
    if (now.od.my_assignment?.id === id) return setNotice(t("od-approvals:decide.not_recorded"));
    return refresh();
  };

  const refused = ({ code, message }: TOdError) => {
    if (code === "comment_required") return setIsReasonMissing(true);
    if (code === "no_longer_asked") return leave({ type: "info", title: message });
    if (code === "already_decided" || !message) return lookUp();
    return setNotice(message);
  };

  const decide = async (decision: TKind) => {
    const reason = decision === "approve" ? "" : comment.trim();
    if (decision !== "approve" && !reason) {
      setIsReasonMissing(true);
      return goToReason();
    }
    if (isRunning.current) return;
    isRunning.current = true;
    setNotice("");
    setBusy(decision);
    try {
      await approvalService
        .decide(id, { decision, comment: reason })
        .then(({ recorded, request: now }) => finish(recorded.decision, now), refused);
    } finally {
      isRunning.current = false;
      setBusy(null);
    }
  };

  const said = notice && (
    <p role="alert" className="text-danger-primary">
      {notice}
    </p>
  );

  if (asking)
    return (
      <form
        ref={form}
        className="flex flex-col gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          void decide(asking);
        }}
        // The panel leaves this Escape alone.
        data-own-escape
        onKeyDown={({ key }) => key === "Escape" && stopAsking()}
      >
        <TextAreaField
          size="lg"
          rows={2}
          autoResize
          maxRows={6}
          required
          maxLength={10_000}
          label={t(`od-approvals:decide.reason.${asking}`)}
          description={t(`od-approvals:decide.reads.${asking}`)}
          error={isReasonMissing ? t("od-approvals:decide.reason_missing") : undefined}
          value={comment}
          readOnly={!!busy}
          onChange={(event) => {
            setIsReasonMissing(false);
            setAnswer({ asking, comment: event.target.value });
          }}
        />
        {said}
        {/* A long name wraps inside the button. */}
        <div className="flex flex-wrap justify-end gap-2 *:h-auto *:min-h-(--control-height-lg) *:max-w-full *:py-1 *:wrap-anywhere *:whitespace-normal max-md:[--control-height-lg:2.75rem] @max-md:*:last:grow">
          <Button
            variant="secondary"
            size="lg"
            stretch="auto"
            label={t("cancel")}
            disabled={!!busy}
            onClick={stopAsking}
          />
          <Button
            type="submit"
            variant={asking === "reject" ? "danger" : "primary"}
            size="lg"
            stretch="auto"
            label={
              asking === "send_back" && !requester
                ? t("od-approvals:decide.send_back")
                : t(`od-approvals:decide.confirm.${asking}`, { name: requester ?? "" })
            }
            loading={!!busy}
          />
        </div>
      </form>
    );

  return (
    <div className="flex flex-wrap items-center justify-end gap-x-6 gap-y-3">
      <div className="min-w-0 flex-1 basis-60">
        <p className="text-body-xs-semibold text-primary">
          {t("od-approvals:decide.title", { number: stepNumber, name: isolated(stepName) })}
        </p>
        <p className="text-caption-md-regular text-tertiary">{t("od-approvals:decide.final")}</p>
        {said}
      </div>
      <div className="flex max-w-full flex-wrap justify-end gap-2 *:max-w-full max-md:[--control-height-lg:2.75rem] @max-md:w-full @max-md:*:grow">
        {(["reject", "send_back"] as const).map((decision) => (
          <Button
            key={decision}
            ref={(button) => {
              buttons.current[decision] = button;
            }}
            variant={decision === "reject" ? "danger-outline" : "secondary"}
            size="lg"
            stretch="auto"
            label={t(`od-approvals:decide.${decision}`)}
            disabled={!!busy}
            onClick={() => ask(decision)}
          />
        ))}
        <Button
          variant="primary"
          size="lg"
          stretch="auto"
          icon={<Icon icon={TickOutline} />}
          label={t("od-approvals:decide.approve")}
          loading={!!busy}
          onClick={() => void decide("approve")}
        />
      </div>
    </div>
  );
});

/** The bar, and what stands in its place when somebody else was faster while the request was open. */
export const OrgdeskDecision = observer(function OrgdeskDecision({ request, onDone }: Omit<Props, "assignment">) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { my_assignment: mine } = request.od;
  const [last, setLast] = useState(mine);
  if (mine && mine.id !== last?.id) setLast(mine);

  const made = mine ? [] : decisionsOn(request, last?.step_number);
  const decision = made.some(({ by }) => by?.id === currentUser?.id) ? undefined : made.at(-1);
  if (!mine && !decision) return null;
  return (
    <RequestBarFrame key={mine?.id} label={t("od-approvals:decide.name")}>
      {mine && <OrgdeskDecisionBar request={request} assignment={mine} onDone={onDone} />}
      {decision && <DecidedNotice decision={decision} />}
    </RequestBarFrame>
  );
});
