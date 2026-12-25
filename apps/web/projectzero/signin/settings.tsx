// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { KeyOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import GoogleLogo from "@/app/assets/logos/google-logo.svg?url";
import { SettingsHeading } from "@/components/settings/heading";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { signInSettingsService as service } from "@/projectzero/services/signin-settings.service";
import { GoogleForm } from "./google-form";
import { MethodCard } from "./method-card";

type TMethodName = "google" | "password";

/** The ways people can sign in. A method is switched on only after a test, and the last one that works stays on. */
export function SignInSettings() {
  const { t } = useTranslation();
  const [isWaiting, setIsWaiting] = useState(false);
  const [saving, setSaving] = useState<TMethodName | null>(null);
  const [closing, setClosing] = useState<TMethodName | null>(null);
  const [problem, setProblem] = useState<{ method: TMethodName; text: string } | null>(null);
  const { data, error, mutate } = useSWR("pz-sign-in-settings", service.load, {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
    // The test ends in another window.
    refreshInterval: isWaiting ? 2000 : 0,
  });

  if (!data && error)
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("pz-signin:could_not_load")}
        rootClassName="rounded-lg border border-subtle py-10"
        actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
      />
    );
  if (!data)
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="320px" width="100%" />
        <Loader.Item height="64px" width="100%" />
      </Loader>
    );

  const { google, password } = data;
  const isGoogleReady = !!google.client_id && google.secret_set;

  const turn = async (method: TMethodName, enabled: boolean) => {
    setSaving(method);
    setProblem(null);
    try {
      if (method === "google") await service.saveGoogle({ enabled });
      else {
        // Nothing opens for this test, so it runs by itself.
        const test = enabled ? (await service.testPassword()).last_test : null;
        if (test?.explanation) return setProblem({ method, text: test.explanation });
        await service.switchPassword(enabled);
      }
      await mutate();
    } catch (refusal) {
      setProblem({ method, text: (refusal as TPzError).message || t("pz-settings:try_again") });
    } finally {
      setSaving(null);
      setClosing(null);
    }
  };
  const onSwitch = (method: TMethodName) => (isOn: boolean) => (isOn ? void turn(method, true) : setClosing(method));
  const refusalOf = (method: TMethodName) =>
    problem?.method === method && (
      <Banner variant="danger" placement="inline" title={t("pz-settings:not_saved")} description={problem.text} />
    );

  const fixedBy = ({ fixed_by }: typeof google | typeof password) =>
    fixed_by.enabled && t("pz-settings:fixed_by", { variable: fixed_by.enabled });
  const whyGoogleStays = () => {
    if (google.fixed_by.enabled) return fixedBy(google);
    if (google.enabled) return password.enabled ? undefined : t("pz-signin:only_one");
    return google.last_test?.ok ? undefined : t("pz-signin:google.test_first");
  };

  return (
    <div className="flex flex-col gap-6">
      <SettingsHeading variant="h6" title={t("pz-signin:title")} description={t("pz-signin:about")} />
      <MethodCard
        icon={<img src={GoogleLogo} alt="" className="size-5" />}
        name={t("pz-signin:google.name")}
        about={t("pz-signin:google.about")}
        isOn={google.enabled}
        isSaving={saving === "google"}
        whyFixed={whyGoogleStays()}
        onSwitch={onSwitch("google")}
      >
        {refusalOf("google")}
        <GoogleForm
          key={JSON.stringify([google.client_id, google.secret_set, google.allowed_domains])}
          saved={google}
          isWaiting={isWaiting}
          onWait={setIsWaiting}
          onChanged={(saved) => void mutate({ ...data, google: saved }, { revalidate: false })}
        />
      </MethodCard>
      <MethodCard
        icon={<KeyOutline className="size-5 text-secondary" />}
        name={t("pz-signin:password.name")}
        about={t("pz-signin:password.about")}
        isOn={password.enabled}
        isSaving={saving === "password"}
        whyFixed={
          fixedBy(password) ||
          (password.enabled && !(google.enabled && isGoogleReady) ? t("pz-signin:only_one") : undefined)
        }
        onSwitch={onSwitch("password")}
      >
        {refusalOf("password")}
      </MethodCard>
      <ConfirmDialog
        isOpen={!!closing}
        variant="warning"
        title={t(`pz-signin:switch_off.${closing ?? "google"}`)}
        content={t(`pz-signin:switch_off.${closing ?? "google"}_text`)}
        primaryButtonText={{ default: t("pz-signin:switch_off.action"), loading: t("pz-signin:switch_off.action") }}
        isSubmitting={!!saving}
        handleClose={() => setClosing(null)}
        handleSubmit={() => {
          if (closing) void turn(closing, false);
        }}
      />
    </div>
  );
}
