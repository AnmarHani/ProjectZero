// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import type { FormEvent, ReactNode } from "react";
import Link from "next/link";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { TickCircleFilled } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { copyTextToClipboard } from "@plane/utils";
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";
import { SettingsHeading } from "@/components/settings/heading";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { KindIcon } from "../connections/look";
import type { OutsideApp, OutsideApps } from "../model";
import { automation } from "../service";

/** The apps of the organization at Google and Microsoft. With them people connect their own accounts there. */
export function Apps({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("pz-automation-apps", automation.apps, { shouldRetryOnError: false });
  const body = () => {
    if (error && !data) return <CouldNotLoad title={t("pz-automation:settings.load_failed")} retry={mutate} />;
    if (!data)
      return (
        <Loader>
          <Loader.Item height="240px" width="100%" />
        </Loader>
      );
    return (
      <>
        <Card
          kind="google"
          app={data.google}
          control={
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-automation:settings.google_open")}
              nativeButton={false}
              render={<Link href={`/${workspaceSlug}/settings/sign-in/`} />}
            />
          }
        >
          <Callback app={data.google} name="Google" />
        </Card>
        <Card kind="microsoft" app={data.microsoft}>
          <MicrosoftForm
            key={JSON.stringify(data.microsoft)}
            app={data.microsoft}
            saved={(apps) => void mutate(apps, { revalidate: false })}
          />
        </Card>
      </>
    );
  };
  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("pz-automation:settings.apps")}
        description={t("pz-automation:settings.apps_about")}
      />
      {body()}
    </section>
  );
}

type CardProps = { kind: "google" | "microsoft"; app: OutsideApp; control?: ReactNode; children: ReactNode };

function Card({ kind, app, control, children }: CardProps) {
  const { t } = useTranslation();
  return (
    <SettingsBoxedControlItem
      icon={<KindIcon kind={kind} size="sm" />}
      title={kind === "google" ? "Google" : "Microsoft 365"}
      description={
        <span className="flex flex-col gap-1.5">
          <span>{t(`pz-automation:settings.${kind}`)}</span>
          {app.ready && (
            <span className="flex items-center gap-1.5 text-secondary">
              <TickCircleFilled className="size-4 shrink-0 text-success-primary" aria-hidden="true" />
              {t("pz-automation:settings.ready")}
            </span>
          )}
        </span>
      }
      control={control}
      footer={<div className="py-2">{children}</div>}
    />
  );
}

/** The address that the other service must know. Without it, a sign-in there ends with an error. */
function Callback({ app, name }: { app: OutsideApp; name: string }) {
  const { t } = useTranslation();
  const [isCopied, setIsCopied] = useState(false);
  const copy = async () => {
    await copyTextToClipboard(app.callback_address);
    setIsCopied(true);
  };
  return (
    <div className="flex items-end gap-2">
      <div className="min-w-0 flex-1">
        <InputField
          size="lg"
          orientation="vertical"
          dir="ltr"
          readOnly
          label={t("pz-signin:google.callback")}
          description={t("pz-automation:settings.callback_about", { name })}
          value={app.callback_address}
          onFocus={(event) => event.target.select()}
        />
      </div>
      <Button
        variant="secondary"
        size="lg"
        stretch="auto"
        label={t(isCopied ? "pz-people:links.copied" : "pz-signin:google.copy")}
        aria-label={t("pz-signin:google.callback_copy")}
        onClick={() => void copy()}
      />
    </div>
  );
}

function MicrosoftForm({ app, saved }: { app: OutsideApp; saved: (apps: OutsideApps) => void }) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState({ client_id: app.client_id, tenant: app.tenant ?? "", client_secret: "" });
  const [busy, setBusy] = useState(false);
  const [refused, setRefused] = useState<string[]>([]);
  const [problem, setProblem] = useState("");
  const isOther = typed.client_id !== app.client_id || typed.tenant !== (app.tenant ?? "");
  // The server deletes a secret that belonged to another app.
  const isSecretLost = app.secret_set && isOther && !typed.client_secret;
  const change = (values: Partial<typeof typed>) => {
    setTyped({ ...typed, ...values });
    setRefused([]);
    setProblem("");
  };
  const save = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    try {
      const { client_secret, ...others } = typed;
      saved(await automation.saveMicrosoftApp({ ...others, ...(client_secret && { client_secret }) }));
    } catch (refusal) {
      const { details, message } = refusal as TPzError;
      const given = details.fields as { microsoft?: object } | undefined;
      const fields = Object.keys(given?.microsoft ?? {});
      setRefused(fields);
      if (!fields.length) setProblem(message || t("pz-settings:try_again"));
      setBusy(false);
    }
  };
  const secretHelp = () => {
    if (isSecretLost) return t("pz-automation:settings.secret_lost");
    return t(app.secret_set ? "pz-signin:google.secret_saved" : "pz-automation:settings.secret_about");
  };
  return (
    <form className="@container flex flex-col gap-5" onSubmit={(event) => void save(event)} noValidate>
      <div className="grid items-start gap-x-6 gap-y-5 @min-[40rem]:grid-cols-2">
        <InputField
          size="lg"
          orientation="vertical"
          dir="ltr"
          autoComplete="off"
          maxLength={100}
          label={t("pz-automation:settings.client_id")}
          description={t("pz-automation:settings.client_id_about")}
          value={typed.client_id}
          error={refused.includes("client_id") ? t("pz-automation:settings.refused") : undefined}
          onChange={(event) => change({ client_id: event.target.value.trim() })}
        />
        <InputField
          size="lg"
          orientation="vertical"
          type="password"
          dir="ltr"
          autoComplete="new-password"
          maxLength={500}
          label={t("pz-signin:google.client_secret")}
          description={secretHelp()}
          value={typed.client_secret}
          onChange={(event) => change({ client_secret: event.target.value.trim() })}
        />
      </div>
      <InputField
        size="lg"
        orientation="vertical"
        dir="ltr"
        autoComplete="off"
        maxLength={100}
        label={t("pz-automation:settings.tenant")}
        description={t("pz-automation:settings.tenant_about")}
        value={typed.tenant}
        error={refused.includes("tenant") ? t("pz-automation:settings.refused") : undefined}
        onChange={(event) => change({ tenant: event.target.value.trim() })}
      />
      <Callback app={app} name="Microsoft" />
      <p className="text-caption-md-regular text-tertiary">{t("pz-automation:settings.rights")}</p>
      {problem && (
        <Banner variant="danger" placement="inline" title={t("pz-settings:not_saved")} description={problem} />
      )}
      <Button
        type="submit"
        variant="primary"
        size="md"
        stretch="auto"
        label={t("save")}
        loading={busy}
        disabled={!isOther && !typed.client_secret}
      />
    </form>
  );
}
