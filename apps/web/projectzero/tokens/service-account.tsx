// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useSWRConfig } from "swr";
import { Avatar } from "@makeplane/propel/components/avatar";
import { Badge } from "@makeplane/propel/components/badge";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getFileURL, renderFormattedDate } from "@plane/utils";
import { SettingsHeading } from "@/components/settings/heading";
import { useAppRouter } from "@/hooks/use-app-router";
import { Sentence } from "@/projectzero/i18n/sentence";
import { isolated } from "@/projectzero/i18n/label";
import { useReloadServiceAccounts } from "@/projectzero/people/use-service-accounts";
import { tokensService } from "@/projectzero/services/tokens.service";
import { AccountDialog } from "./account-dialog";
import { AccountRoles } from "./account-roles";
import { AccountTokens } from "./account-tokens";
import type { TNotStarted, TServiceAccountDetail } from "./types";
import { useRefusal } from "./use-refusal";
import { ListWindow } from "./window";

/** How `revoke.kind` names them, and where each kind stands. */
const NOT_STARTED = {
  automation: { word: "rule", page: (id: string) => `automations/${id}/` },
  schedule: { word: "template_schedule", page: () => "automations/repeating/" },
};

type Props = { account: TServiceAccountDetail; onChanged: (account?: TServiceAccountDetail) => void };

/** One service account: who looks after it, its roles and its tokens. */
export function ServiceAccount({ account, onChanged }: Props) {
  const { t } = useTranslation();
  const messageOf = useRefusal();
  const router = useAppRouter();
  const { mutate } = useSWRConfig();
  const reload = useReloadServiceAccounts();
  const { workspaceSlug } = useParams();
  const [open, setOpen] = useState<"change" | "pause" | "delete">();
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();
  const [notStarted, setNotStarted] = useState<TNotStarted[]>([]);
  const { id, name, purpose, picture, responsible, made_by: maker, made_at: since } = account;
  const isPaused = account.state === "paused";
  const list = `/${workspaceSlug?.toString()}/settings/api/`;

  const changed = (next?: TServiceAccountDetail) => {
    onChanged(next);
    void reload();
    // They pause and go on with the account.
    void mutate(["pz-tokens", id]);
  };
  const close = () => {
    setOpen(undefined);
    setError(undefined);
  };
  const run = async (action: () => Promise<void>) => {
    setIsSaving(true);
    setError(undefined);
    try {
      await action();
      setOpen(undefined);
    } catch (refusal) {
      const message = messageOf(refusal);
      if (open) setError(message);
      else setToast({ type: "error", title: t("pz-settings:not_saved"), message });
    }
    setIsSaving(false);
  };
  const pause = () => run(async () => changed(await tokensService.pause(id)));
  const resume = () =>
    run(async () => {
      const { not_started: left, ...next } = await tokensService.resume(id);
      changed(next);
      setNotStarted(left);
    });
  const remove = () =>
    run(async () => {
      await tokensService.deleteAccount(id);
      void reload();
      setToast({ type: "success", title: t("pz-tokens:account.deleted", { name: isolated(name) }) });
      router.push(list);
    });

  return (
    <div className="flex flex-col gap-10">
      <header className="flex flex-col gap-4">
        {/* The bar with the way back is not there on a narrow screen. */}
        <Link href={list} className="text-body-xs-medium text-accent-primary md:hidden">
          {t("pz-tokens:account.back")}
        </Link>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
          <Avatar size="3xl" src={getFileURL(picture ?? "")} fallback={name[0]?.toUpperCase()} aria-hidden="true" />
          <div className="flex min-w-0 flex-1 flex-col gap-1.5">
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              <h3 className="min-w-0 text-h4-medium break-words text-primary">
                <bdi>{name}</bdi>
              </h3>
              {isPaused && <Badge size="sm" variant="warning" label={t("pz-tokens:state.paused")} />}
            </div>
            <p dir="auto" className="text-body-sm-regular break-words whitespace-pre-line text-secondary">
              {purpose}
            </p>
            <p className="text-body-xs-regular text-tertiary">
              {responsible && (
                <>
                  {t("pz-tokens:account.responsible")}: <bdi className="text-secondary">{responsible.display_name}</bdi>
                  <br />
                </>
              )}
              {maker && (
                <Sentence
                  id="pz-tokens:account.made"
                  parts={{ name: maker.display_name, date: renderFormattedDate(since) }}
                />
              )}
            </p>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-tokens:change.do")}
              onClick={() => setOpen("change")}
            />
            {!isPaused && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-tokens:account.pause")}
                onClick={() => setOpen("pause")}
              />
            )}
            <Button
              variant="danger-outline"
              size="md"
              stretch="auto"
              label={t("delete")}
              onClick={() => setOpen("delete")}
            />
          </div>
        </div>
        {isPaused && (
          <Banner
            variant="info"
            placement="inline"
            title={t("pz-tokens:account.is_paused")}
            description={t("pz-tokens:account.is_paused_about")}
            actions={
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                label={t("pz-tokens:account.resume")}
                loading={isSaving && !open}
                onClick={() => void resume()}
              />
            }
          />
        )}
        {!responsible?.is_active && (
          <Banner
            variant="warning"
            placement="inline"
            title={t("pz-tokens:account.nobody")}
            description={t("pz-tokens:account.nobody_about")}
            actions={
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                label={t("pz-tokens:account.choose")}
                onClick={() => setOpen("change")}
              />
            }
          />
        )}
      </header>

      <AccountRoles account={account} onChanged={changed} />

      <AccountTokens
        account={account}
        about={t("pz-tokens:account.no_tokens")}
        closed={isPaused && <p className="text-body-xs-regular text-tertiary">{t("pz-tokens:account.no_new_token")}</p>}
        heading={(control) => (
          <SettingsHeading
            variant="h6"
            title={t("pz-tokens:title")}
            description={t("pz-tokens:account.tokens_about")}
            control={control}
          />
        )}
        onChanged={() => {
          onChanged();
          void mutate("pz-service-accounts");
        }}
      />

      {notStarted.length > 0 && (
        <ListWindow
          title={t("pz-tokens:account.resumed", { name: isolated(name) })}
          about={t("pz-tokens:account.not_started")}
          rows={notStarted.map(({ kind, id: which, name: what }) => ({
            name: what ?? t(which ? "pz-tokens:hidden.template" : `pz-tokens:hidden.${kind}`),
            kind: which ? t(`pz-tokens:revoke.kind.${NOT_STARTED[kind].word}`) : undefined,
            href: which ? `/${workspaceSlug?.toString()}/${NOT_STARTED[kind].page(which)}` : undefined,
          }))}
          onClose={() => setNotStarted([])}
        />
      )}
      {open === "change" && (
        <AccountDialog
          account={account}
          onSaved={(next) => {
            changed(next);
            close();
          }}
          onClose={close}
        />
      )}
      {(open === "pause" || open === "delete") && (
        <ConfirmDialog
          isOpen
          variant={open === "delete" ? "danger" : "warning"}
          title={t(`pz-tokens:account.${open}_title`, { name: isolated(name) })}
          content={
            <span className="flex flex-col gap-2">
              <span>{t(`pz-tokens:account.${open}_about`)}</span>
              {error && (
                <span role="alert" className="text-danger-primary">
                  {error}
                </span>
              )}
            </span>
          }
          primaryButtonText={
            open === "delete"
              ? { default: t("delete"), loading: t("delete") }
              : { default: t("pz-tokens:account.pause"), loading: t("pz-tokens:account.pause") }
          }
          isSubmitting={isSaving}
          handleSubmit={open === "delete" ? remove : pause}
          handleClose={close}
        />
      )}
    </div>
  );
}
