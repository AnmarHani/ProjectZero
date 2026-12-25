// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo, getFileURL } from "@plane/utils";
import { SettingsHeading } from "@/components/settings/heading";
import { useAppRouter } from "@/hooks/use-app-router";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { useReloadServiceAccounts } from "@/projectzero/people/use-service-accounts";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { tokensService } from "@/projectzero/services/tokens.service";
import { AccountDialog } from "./account-dialog";
import type { TServiceAccount } from "./types";

/** Accounts that no person signs in to. */
export function ServiceAccounts() {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { workspaceSlug } = useParams();
  const {
    data: accounts,
    error,
    mutate,
  } = useSWR<TServiceAccount[], TPzError>("pz-service-accounts", tokensService.accounts);
  const reload = useReloadServiceAccounts();
  const [isMaking, setIsMaking] = useState(false);
  const pageOf = (id: string) => `/${workspaceSlug?.toString()}/settings/api/${id}/`;

  const make = (
    <Button
      variant="primary"
      size="md"
      stretch="auto"
      label={t("pz-tokens:account.new")}
      onClick={() => setIsMaking(true)}
    />
  );

  const body = () => {
    if (accounts?.length)
      return (
        <ul
          aria-label={t("pz-tokens:settings.accounts")}
          className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle"
        >
          {accounts.map((account) => (
            <AccountRow key={account.id} account={account} href={pageOf(account.id)} />
          ))}
        </ul>
      );
    if (accounts)
      return (
        <EmptyStateCompact
          assetKey="members"
          title={t("pz-tokens:account.empty")}
          description={t("pz-tokens:account.empty_about")}
        />
      );
    if (error) return <CouldNotLoad title={t("pz-tokens:account.could_not_load_all")} retry={mutate} />;
    return (
      <Loader className="flex flex-col gap-3">
        <Loader.Item height="72px" />
        <Loader.Item height="72px" />
      </Loader>
    );
  };

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("pz-tokens:settings.accounts")}
        description={t("pz-tokens:account.about")}
        control={accounts && make}
      />
      {body()}
      {isMaking && (
        <AccountDialog
          onSaved={({ id }) => {
            void reload();
            router.push(pageOf(id));
          }}
          onClose={() => setIsMaking(false)}
        />
      )}
    </section>
  );
}

function AccountRow({ account, href }: { account: TServiceAccount; href: string }) {
  const { t } = useTranslation();
  const { name, purpose, picture, responsible, state, tokens, last_used_at: used } = account;
  return (
    <li className="relative flex items-start gap-3 px-4 py-3 hover:bg-layer-transparent-hover">
      <Avatar size="lg" src={getFileURL(picture ?? "")} fallback={name[0]?.toUpperCase()} aria-hidden="true" />
      <div className="flex min-w-0 flex-1 flex-col gap-x-6 gap-y-2 text-body-xs-regular text-secondary sm:flex-row">
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            {/* The whole row opens the page, and only the name is read out as the link. */}
            <Link
              href={href}
              className="min-w-0 text-body-sm-medium break-words text-primary after:absolute after:inset-0"
            >
              <bdi>{name}</bdi>
            </Link>
            {state === "paused" && <Badge size="sm" variant="warning" label={t("pz-tokens:state.paused")} />}
          </div>
          <p dir="auto" className="line-clamp-2 break-words">
            {purpose}
          </p>
          <p className="text-tertiary">
            {responsible?.is_active ? (
              <>
                {t("pz-tokens:account.responsible")}: <bdi>{responsible.display_name}</bdi>
              </>
            ) : (
              <span className="text-warning-primary">{t("pz-tokens:account.nobody")}</span>
            )}
          </p>
        </div>
        <div className="flex shrink-0 flex-col gap-1 text-tertiary sm:w-48">
          <p>{t("pz-tokens:account.tokens", { count: tokens })}</p>
          <p>{used ? t("pz-tokens:used", { when: calculateTimeAgo(used) }) : t("pz-tokens:never_used")}</p>
        </div>
      </div>
    </li>
  );
}
