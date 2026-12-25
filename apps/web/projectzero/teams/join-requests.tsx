// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo } from "@plane/utils";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { teamService } from "@/projectzero/services/team.service";
import type { TJoinRequest } from "@/projectzero/services/team.service";

/** Who waits to join a team, for whoever chooses its members. */
export function JoinRequests({ teamId, onDecided }: { teamId: string; onDecided: () => void }) {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR(["pz-team-joins", teamId], () => teamService.waiting(teamId));
  const [deciding, setDeciding] = useState<string | null>(null);

  const decide = async (row: TJoinRequest, approves: boolean) => {
    const name = row.person.display_name || row.person.email;
    setDeciding(row.id);
    try {
      const decided = await (approves ? teamService.approve : teamService.decline)(teamId, row.id);
      const said = !approves ? "declined" : decided.has_account ? "approved" : "invited";
      setToast({ type: "success", title: t(`pz-teams:requests.${said}`, { name }) });
      onDecided();
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({
        type: "error",
        title: t("pz-teams:requests.not_decided"),
        message: message || t("pz-common:try_again"),
      });
    }
    await mutate();
    setDeciding(null);
  };

  return (
    <section className="flex flex-col gap-2" aria-label={t("pz-teams:requests.title")}>
      <h2 className="text-body-sm-medium text-primary">
        {t("pz-teams:requests.title")} {data && <span className="text-tertiary">{data.length}</span>}
      </h2>
      {error && <p className="text-body-xs-regular text-tertiary">{t("pz-teams:page.could_not_load")}</p>}
      {data?.length === 0 && <p className="text-body-xs-regular text-tertiary">{t("pz-teams:requests.empty")}</p>}
      <ul className="flex flex-col divide-y divide-subtle">
        {data?.map((row) => {
          const name = row.person.display_name || row.person.email;
          const when = calculateTimeAgo(row.asked_at);
          return (
            <li key={row.id} className="flex flex-wrap items-center gap-x-3 gap-y-2 py-2">
              <div className="flex min-w-0 grow basis-44 flex-col">
                <span className="truncate text-body-xs-medium text-primary">
                  <bdi>{name}</bdi>
                </span>
                {row.person.display_name && (
                  <bdi className="text-caption-md-regular wrap-anywhere text-tertiary" dir="ltr">
                    {row.person.email}
                  </bdi>
                )}
                <span className="text-caption-md-regular text-tertiary">
                  {t(row.via === "link" ? "pz-teams:requests.by_link" : "pz-teams:requests.by_asking", { time: when })}
                  {!row.has_account && ` ${t("pz-teams:requests.no_account")}`}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  stretch="auto"
                  label={t("pz-teams:requests.decline")}
                  aria-label={t("pz-teams:requests.decline_for", { name })}
                  disabled={deciding !== null}
                  onClick={() => void decide(row, false)}
                />
                <Button
                  variant="primary"
                  size="sm"
                  stretch="auto"
                  label={t("pz-teams:requests.approve")}
                  aria-label={t("pz-teams:requests.approve_for", { name })}
                  disabled={deciding !== null}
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
