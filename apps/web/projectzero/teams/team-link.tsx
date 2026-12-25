// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { copyTextToClipboard, renderFormattedDate } from "@plane/utils";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { teamService } from "@/projectzero/services/team.service";
import type { TNewTeamLink } from "@/projectzero/services/team.service";

/** A team's invite link, for whoever chooses its members. The server shows the address only once. */
export function TeamLink({ teamId }: { teamId: string }) {
  const { t, currentLocale } = useTranslation();
  const addressId = useId();
  const { data, error, mutate } = useSWR(["pz-team-link", teamId], () => teamService.link(teamId));
  const [created, setMade] = useState<TNewTeamLink | null>(null);
  const [isCopied, setIsCopied] = useState(false);
  const [isBusy, setIsBusy] = useState(false);

  const live = data?.link;
  // A second lead can replace or end the link in another window.
  const made = created && (isBusy || live?.expires_at === created.expires_at) ? created : null;
  const domains = data?.domains ?? [];
  const listed = new Intl.ListFormat(currentLocale, { type: "disjunction" }).format(
    domains.map((domain) => `\u2066@${domain}\u2069`)
  );

  const change = async (request: () => Promise<void>) => {
    setIsBusy(true);
    try {
      await request();
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({ type: "error", title: t("pz-teams:link.not_saved"), message: message || t("pz-common:try_again") });
    }
    await mutate();
    setIsBusy(false);
  };

  const create = () =>
    change(async () => {
      setMade(await teamService.makeLink(teamId));
      setIsCopied(false);
    });
  const end = () =>
    change(async () => {
      await teamService.endLink(teamId);
      setMade(null);
    });
  const copy = async (url: string) => {
    try {
      await copyTextToClipboard(url);
      setIsCopied(true);
    } catch {
      document.getElementById(addressId)?.focus();
      setToast({ type: "error", title: t("pz-teams:link.copy_manually") });
    }
  };

  return (
    <section className="flex flex-col gap-2" aria-label={t("pz-teams:link.title")}>
      <h2 className="text-body-sm-medium text-primary">{t("pz-teams:link.title")}</h2>
      {error && <p className="text-body-xs-regular text-tertiary">{t("pz-teams:page.could_not_load")}</p>}
      {data && domains.length === 0 && (
        <p className="text-body-xs-regular text-secondary">{t("pz-teams:link.no_domains")}</p>
      )}
      {data && domains.length > 0 && (
        <>
          <p className="text-body-xs-regular text-secondary">{t("pz-teams:link.works_for", { domains: listed })}</p>
          {made ? (
            <div className="flex flex-col gap-1.5">
              <div className="flex items-center gap-2">
                <input
                  id={addressId}
                  readOnly
                  dir="ltr"
                  value={made.url}
                  aria-label={t("pz-teams:link.address")}
                  onFocus={(event) => event.currentTarget.select()}
                  className="min-w-0 flex-1 rounded-md border border-subtle bg-layer-1 px-2 py-1.5 text-body-xs-regular text-primary outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
                />
                <Button
                  variant="secondary"
                  size="md"
                  stretch="auto"
                  label={t(isCopied ? "pz-teams:link.copied" : "pz-teams:link.copy")}
                  onClick={() => void copy(made.url)}
                />
              </div>
              <p className="text-caption-md-regular text-tertiary">
                {t("pz-teams:link.shown_once", { date: renderFormattedDate(made.expires_at) ?? "" })}
              </p>
            </div>
          ) : (
            <p className="text-body-xs-regular text-tertiary">
              {live
                ? t("pz-teams:link.until", { date: renderFormattedDate(live.expires_at) ?? "" })
                : t("pz-teams:link.none")}
            </p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={live ? "secondary" : "primary"}
              size="md"
              stretch="auto"
              label={t(live ? "pz-teams:link.create_new" : "pz-teams:link.create")}
              disabled={isBusy}
              onClick={() => void create()}
            />
            {live && (
              <Button
                variant="danger-outline"
                size="md"
                stretch="auto"
                label={t("pz-teams:link.end")}
                disabled={isBusy}
                onClick={() => void end()}
              />
            )}
          </div>
          {live && !made && <p className="text-caption-md-regular text-tertiary">{t("pz-teams:link.new_ends_old")}</p>}
        </>
      )}
    </section>
  );
}
