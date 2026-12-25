// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import useSWR from "swr";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo } from "@plane/utils";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { teamService } from "@/projectzero/services/team.service";
import type { TJoinableTeam, TTeam } from "@/projectzero/services/team.service";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2" aria-label={title}>
      <h2 className="text-body-sm-medium text-primary">{title}</h2>
      {children}
    </section>
  );
}

function Note({ children }: { children: ReactNode }) {
  return <p className="text-body-xs-regular text-tertiary">{children}</p>;
}

function Loading() {
  return (
    <Loader className="flex flex-col gap-2">
      <Loader.Item height="32px" width="100%" />
      <Loader.Item height="32px" width="100%" />
    </Loader>
  );
}

/** Where a team is, and how many are in it. */
function About({ team }: { team: TTeam }) {
  const { t } = useTranslation();
  return (
    <span className="text-caption-md-regular text-tertiary">
      {team.department ? <bdi>{team.department.name.label}</bdi> : t("pz-teams:organization")}
      {" · "}
      {t("pz-teams:members", { count: team.member_count })}
    </span>
  );
}

/** "Teams" in the profile menu: one's own teams, one's requests that wait, and the teams one may ask to join
 *. */
export function OwnTeams({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const own = useSWR("pz-own-teams", () => teamService.own());
  const waiting = useSWR("pz-own-join-requests", () => teamService.ownRequests());
  const joinable = useSWR("pz-joinable-teams", () => teamService.joinable());
  const [asking, setAsking] = useState<string | null>(null);

  const ask = async (team: TJoinableTeam) => {
    setAsking(team.id);
    try {
      await teamService.ask(team.id);
      setToast({ type: "success", title: t("pz-teams:joinable.sent", { team: team.name.label }) });
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({ type: "error", title: t("pz-teams:joinable.not_sent"), message: message || t("pz-common:try_again") });
    }
    await Promise.all([joinable.mutate(), waiting.mutate()]);
    setAsking(null);
  };

  return (
    <div className="flex flex-col gap-8">
      <Section title={t("pz-teams:own.title")}>
        {!own.data && !own.error && <Loading />}
        {own.error && <Note>{t("pz-teams:could_not_load")}</Note>}
        {own.data?.length === 0 && <Note>{t("pz-teams:own.empty")}</Note>}
        <ul className="flex flex-col divide-y divide-subtle">
          {own.data?.map((team) => (
            <li key={team.id} className="flex min-h-12 items-center gap-2 py-1.5">
              <div className="flex min-w-0 flex-1 flex-col">
                <Link
                  href={`/${workspaceSlug}/teams/${team.id}`}
                  className="w-fit max-w-full truncate rounded-xs text-body-xs-medium text-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
                >
                  <bdi>{team.name.label}</bdi>
                </Link>
                <About team={team} />
              </div>
              {!!team.waiting && (
                <Badge variant="neutral" size="sm" label={t("pz-teams:pending", { count: team.waiting })} />
              )}
              {team.is_lead && <Badge variant="neutral" size="sm" label={t("pz-teams:lead")} />}
            </li>
          ))}
        </ul>
      </Section>
      {waiting.error && <Note>{t("pz-teams:could_not_load")}</Note>}
      {!!waiting.data?.length && (
        <Section title={t("pz-teams:waiting.title")}>
          <ul className="flex flex-col divide-y divide-subtle">
            {waiting.data.map((row) => (
              <li key={row.id} className="flex min-h-12 flex-col justify-center py-1.5">
                <bdi className="truncate text-body-xs-medium text-primary">{row.team?.name.label}</bdi>
                <span className="text-caption-md-regular text-tertiary">
                  {t("pz-teams:waiting.since", { time: calculateTimeAgo(row.asked_at) })}
                </span>
              </li>
            ))}
          </ul>
        </Section>
      )}
      <Section title={t("pz-teams:joinable.title")}>
        {!joinable.data && !joinable.error && <Loading />}
        {joinable.error && <Note>{t("pz-teams:could_not_load")}</Note>}
        {joinable.data?.length === 0 && <Note>{t("pz-teams:joinable.empty")}</Note>}
        <ul className="flex flex-col divide-y divide-subtle">
          {joinable.data?.map((team) => (
            <li key={team.id} className="flex min-h-12 items-center gap-2 py-1.5">
              <div className="flex min-w-0 flex-1 flex-col">
                <bdi className="truncate text-body-xs-medium text-primary">{team.name.label}</bdi>
                <About team={team} />
              </div>
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                label={t(team.asked ? "pz-teams:joinable.asked" : "pz-teams:joinable.ask")}
                aria-label={team.asked ? undefined : t("pz-teams:joinable.ask_for", { name: team.name.label })}
                disabled={team.asked || asking === team.id}
                onClick={() => void ask(team)}
              />
            </li>
          ))}
        </ul>
      </Section>
    </div>
  );
}
