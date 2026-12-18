// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo } from "@plane/utils";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { teamService } from "@/orgdesk/services/team.service";
import type { TJoinRequest } from "@/orgdesk/services/team.service";

/** Who waits to join a team, for whoever chooses its members (FR-03.14). */
export function JoinRequests({ teamId, onDecided }: { teamId: string; onDecided: () => void }) {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR(["od-team-joins", teamId], () => teamService.waiting(teamId));
  const [deciding, setDeciding] = useState<string | null>(null);

  const decide = async (row: TJoinRequest, approves: boolean) => {
    const name = row.person.display_name || row.person.email;
    setDeciding(row.id);
    try {
      const decided = await (approves ? teamService.approve : teamService.decline)(teamId, row.id);
      const said = !approves ? "declined" : decided.person.id ? "approved" : "invited";
      setToast({ type: "success", title: t(`od-teams:requests.${said}`, { name }) });
      if (approves) onDecided();
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({
        type: "error",
        title: t("od-teams:requests.not_decided"),
        message: message || t("od-common:try_again"),
      });
    }
    await mutate();
    setDeciding(null);
  };

  return (
    <section className="flex flex-col gap-2" aria-label={t("od-teams:requests.title")}>
      <h2 className="text-body-sm-medium text-primary">{t("od-teams:requests.title")}</h2>
      {error && <p className="text-body-xs-regular text-tertiary">{t("od-teams:page.could_not_load")}</p>}
      {data?.length === 0 && <p className="text-body-xs-regular text-tertiary">{t("od-teams:requests.empty")}</p>}
      <ul className="flex flex-col divide-y divide-subtle">
        {data?.map((row) => {
          const name = row.person.display_name || row.person.email;
          const when = calculateTimeAgo(row.asked_at);
          return (
            <li key={row.id} className="flex flex-wrap items-center gap-x-3 gap-y-2 py-2">
              <div className="flex min-w-0 flex-1 flex-col">
                <span className="truncate text-body-xs-medium text-primary">
                  <bdi>{name}</bdi>
                </span>
                {row.person.display_name && (
                  <bdi className="truncate text-caption-md-regular text-tertiary">{row.person.email}</bdi>
                )}
                <span className="text-caption-md-regular text-tertiary">
                  {t(row.via === "link" ? "od-teams:requests.by_link" : "od-teams:requests.by_asking", { time: when })}
                  {!row.person.id && ` ${t("od-teams:requests.no_account")}`}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  stretch="auto"
                  label={t("od-teams:requests.decline")}
                  aria-label={t("od-teams:requests.decline_for", { name })}
                  disabled={deciding === row.id}
                  onClick={() => void decide(row, false)}
                />
                <Button
                  variant="primary"
                  size="sm"
                  stretch="auto"
                  label={t("od-teams:requests.approve")}
                  aria-label={t("od-teams:requests.approve_for", { name })}
                  disabled={deciding === row.id}
                  onClick={() => void decide(row, true)}
                />
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
