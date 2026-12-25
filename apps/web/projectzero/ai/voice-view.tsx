// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import type { FormEvent } from "react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { InputField } from "@makeplane/propel/components/input-field";
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { aiSettingsService } from "@/projectzero/services/ai-settings.service";
import type { TSpeechServer } from "@/projectzero/services/ai-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useReloadAccess } from "@/projectzero/store/use-access";

const prefix = "pz-ai-settings:voice.";

/** Who turns speech into text: each person's browser, or a server of the organization. */
export function VoiceView() {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("pz-ai-speech", aiSettingsService.speech, { revalidateOnFocus: false });
  const body = () => {
    if (error && !data) return <CouldNotLoad title={t(prefix + "load_failed")} retry={mutate} />;
    if (!data)
      return (
        <Loader>
          <Loader.Item height="160px" width="100%" />
        </Loader>
      );
    return (
      <SpeechForm
        key={JSON.stringify(data)}
        server={data}
        saved={(server) => void mutate(server, { revalidate: false })}
      />
    );
  };
  return (
    <section className="flex min-w-0 flex-col gap-6">
      <SettingsHeading variant="h6" title={t(prefix + "title")} description={t(prefix + "about")} />
      {body()}
    </section>
  );
}

function SpeechForm({ server, saved }: { server: TSpeechServer; saved: (server: TSpeechServer) => void }) {
  const { t } = useTranslation();
  const reloadAccess = useReloadAccess();
  const [who, setWho] = useState<"browser" | "server">(server.address ? "server" : "browser");
  const [typed, setTyped] = useState({ address: server.address, model: server.model, key: "" });
  const [isPublic, setIsPublic] = useState(false);
  const [isConfirmed, setIsConfirmed] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [problem, setProblem] = useState("");
  const isOther = typed.address.trim() !== server.address;
  const change = (values: Partial<typeof typed>) => {
    setTyped({ ...typed, ...values });
    setProblem("");
    if ("address" in values) {
      setIsPublic(false);
      setIsConfirmed(false);
    }
  };
  const save = async (event: FormEvent) => {
    event.preventDefault();
    setIsSaving(true);
    setProblem("");
    try {
      const kept = await aiSettingsService.saveSpeech(
        who === "server" ? { ...typed, confirm_public: isConfirmed } : { address: "" }
      );
      setToast({ type: "success", title: t(prefix + (kept.address ? "saved" : "removed")) });
      void reloadAccess();
      saved(kept);
    } catch (refusal) {
      const { code, message } = refusal as TPzError;
      if (code === "public_address") setIsPublic(true);
      else setProblem(message || t("pz-settings:try_again"));
    } finally {
      setIsSaving(false);
    }
  };
  const keyHelp = () => {
    if (server.key_set && isOther && !typed.key) return t("pz-ai-settings:key_removed");
    return t(`pz-ai-settings:${server.key_set ? "key_saved" : "key_none"}`);
  };
  const isChanged = who === "browser" ? !!server.address : isOther || typed.model !== server.model || !!typed.key;
  return (
    <form className="flex max-w-xl flex-col gap-5" onSubmit={(event) => void save(event)} noValidate>
      <RadioGroupField<"browser" | "server">
        name="speech"
        size="lg"
        density="comfortable"
        orientation="vertical"
        label={t(prefix + "who")}
        value={who}
        onValueChange={(next) => {
          setWho(next);
          setProblem("");
        }}
      >
        {(["browser", "server"] as const).map((each) => (
          <RadioGroupFieldOption
            key={each}
            value={each}
            label={t(prefix + each)}
            description={t(`${prefix}${each}_about`)}
          />
        ))}
      </RadioGroupField>
      {who === "server" && (
        <>
          <InputField
            size="lg"
            orientation="vertical"
            type="url"
            dir="ltr"
            maxLength={500}
            placeholder="http://10.0.0.5:8000"
            label={t(prefix + "address")}
            description={t(prefix + "address_about")}
            value={typed.address}
            onChange={(event) => change({ address: event.target.value })}
          />
          <div className="grid items-start gap-5 @min-[36rem]:grid-cols-2">
            <InputField
              size="lg"
              orientation="vertical"
              dir="ltr"
              maxLength={200}
              placeholder="whisper-1"
              label={t(prefix + "model")}
              description={t(prefix + "model_about")}
              value={typed.model}
              onChange={(event) => change({ model: event.target.value })}
            />
            <InputField
              size="lg"
              orientation="vertical"
              type="password"
              dir="ltr"
              autoComplete="new-password"
              maxLength={500}
              label={t("pz-ai-settings:key")}
              description={keyHelp()}
              value={typed.key}
              onChange={(event) => change({ key: event.target.value.trim() })}
            />
          </div>
          {isPublic && (
            <Banner
              variant="warning"
              placement="inline"
              title={t(prefix + "public")}
              description={
                <CheckboxField
                  size="md"
                  label={t("pz-ai-settings:public.confirm")}
                  checked={isConfirmed}
                  onCheckedChange={setIsConfirmed}
                />
              }
            />
          )}
        </>
      )}
      {problem && <Banner variant="danger" placement="inline" title={problem} />}
      <div className="flex flex-wrap items-center gap-3">
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          label={t(who === "server" ? prefix + "save" : "save")}
          loading={isSaving}
          disabled={!isChanged || (who === "server" && !typed.address.trim()) || (isPublic && !isConfirmed)}
        />
        {who === "server" && <span className="text-caption-md-regular text-tertiary">{t(prefix + "checking")}</span>}
      </div>
    </form>
  );
}
