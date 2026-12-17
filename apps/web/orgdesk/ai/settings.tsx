// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { isEqual, pick } from "lodash-es";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { Switch } from "@makeplane/propel/components/switch";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsControlItem } from "@/components/settings/control-item";
import { SettingsHeading } from "@/components/settings/heading";
import { useInstance } from "@/hooks/store/use-instance";
import { AI_LIMITS, aiSettingsService } from "@/orgdesk/services/ai-settings.service";
import type { TAiChanges, TAiLimit, TAiServer, TAiSettings } from "@/orgdesk/services/ai-settings.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { ConnectionTest } from "./connection-test";

/** The same limits as in the server's `SettingsRequest`. */
const RANGES: Record<TAiLimit, [number, number]> = {
  first_word_seconds: [10, 600],
  per_person_hourly: [1, 1000],
  context_tokens: [1024, 2_000_000],
  parallel: [1, 100],
};
const TYPED = ["address", "model", ...AI_LIMITS] as const;

/** The organization's own AI server. */
export const AiSettings = observer(function AiSettings() {
  const { t } = useTranslation();
  const { fetchInstanceInfo } = useInstance();
  const { data, error, mutate } = useSWR("od-ai-settings", aiSettingsService.load, {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
  });

  if (error)
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("od-ai-settings:could_not_load")}
        rootClassName="rounded-lg border border-subtle py-10"
        actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
      />
    );
  if (!data)
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="48px" width="100%" />
        <Loader.Item height="240px" width="100%" />
      </Loader>
    );

  const save = async (changes: TAiChanges) => {
    await mutate(aiSettingsService.save(changes), { revalidate: false });
    // The AI buttons in Plane's editors appear or go away at once.
    await fetchInstanceInfo();
  };

  return (
    <div className="flex flex-col gap-8">
      <HelpSwitch saved={data} onSave={save} />
      <ServerForm
        key={JSON.stringify(pick(data, TYPED))}
        saved={data}
        onSave={save}
        onReport={(last_test) => void mutate({ ...data, last_test }, { revalidate: false })}
      />
    </div>
  );
});

function HelpSwitch({ saved, onSave }: { saved: TAiSettings; onSave: (changes: TAiChanges) => Promise<void> }) {
  const { t } = useTranslation();
  const isReady = !!saved.address && !!saved.model;

  const change = async (enabled: boolean) => {
    try {
      await onSave({ enabled });
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({ type: "error", title: t("od-settings:not_saved"), message: message || t("od-settings:try_again") });
    }
  };

  return (
    <SettingsControlItem
      title={t("od-ai-settings:enabled")}
      description={t(isReady ? "od-ai-settings:enabled_about" : "od-ai-settings:enabled_needs")}
      control={
        <Switch
          size="md"
          checked={saved.enabled}
          onCheckedChange={(enabled) => void change(enabled)}
          disabled={!isReady}
          aria-label={t("od-ai-settings:enabled")}
        />
      }
    />
  );
}

/** What the typed server said about itself. */
type TFound = { models: string[]; isPublic: boolean; problem: string };
const NOTHING: TFound = { models: [], isPublic: false, problem: "" };

type FormProps = {
  saved: TAiSettings;
  onSave: (changes: TAiChanges) => Promise<void>;
  onReport: (report: NonNullable<TAiSettings["last_test"]>) => void;
};

function ServerForm({ saved, onSave, onReport }: FormProps) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState(() => ({
    address: saved.address,
    key: "",
    model: saved.model,
    ...(Object.fromEntries(AI_LIMITS.map((name) => [name, String(saved[name])])) as Record<TAiLimit, string>),
  }));
  const [found, setFound] = useState(NOTHING);
  const [isLooking, setIsLooking] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isConfirmed, setIsConfirmed] = useState(false);
  const [problem, setProblem] = useState("");

  const limits = Object.fromEntries(AI_LIMITS.map((name) => [name, Number(typed[name])])) as Record<TAiLimit, number>;
  const isOutside = (name: TAiLimit) => {
    const [least, most] = RANGES[name];
    return !Number.isInteger(limits[name]) || limits[name] < least || limits[name] > most;
  };
  const isChanged = !!typed.key || !isEqual({ ...pick(typed, ["address", "model"]), ...limits }, pick(saved, TYPED));
  const isOtherServer = typed.address !== saved.address;
  // A model that is no longer on offer stays in the list, so that the field shows what is saved.
  const isGone = found.models.length > 0 && !!typed.model && !found.models.includes(typed.model);

  const look = useCallback(async (server: TAiServer) => {
    if (!server.address) return setFound(NOTHING);
    setIsLooking(true);
    try {
      const { models, warning } = await aiSettingsService.models(server);
      setFound({ models, isPublic: warning === "public_address", problem: "" });
    } catch (refusal) {
      setFound({ ...NOTHING, problem: (refusal as TOdError).message || t("od-settings:try_again") });
    } finally {
      setIsLooking(false);
    }
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- `t` is a new function on every draw
  }, []);
  useEffect(() => void look({ address: saved.address, key: "" }), [look, saved.address]);

  const change = (values: Partial<typeof typed>) => {
    setTyped({ ...typed, ...values });
    setProblem("");
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (AI_LIMITS.some(isOutside)) return;
    setIsSaving(true);
    try {
      await onSave({
        address: typed.address,
        model: typed.model,
        ...limits,
        ...(typed.key && { key: typed.key }),
        ...(isConfirmed && { confirm_public: true }),
        // Without a server there is nothing to switch on.
        ...((!typed.address || !typed.model) && { enabled: false }),
      });
      change({ key: "" });
    } catch (refusal) {
      const { code, message } = refusal as TOdError;
      if (code === "public_address") setFound({ ...found, isPublic: true });
      else setProblem(message || t("od-settings:try_again"));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <form className="flex flex-col gap-6" onSubmit={(event) => void save(event)} noValidate>
      <SettingsHeading
        variant="h6"
        title={t("od-ai-settings:server")}
        description={t("od-ai-settings:server_about")}
        control={
          <Button
            type="submit"
            variant="primary"
            size="md"
            stretch="auto"
            label={t("save")}
            loading={isSaving}
            disabled={!isChanged || (found.isPublic && isOtherServer && !isConfirmed)}
          />
        }
      />
      {problem && (
        <Banner variant="danger" placement="inline" title={t("od-settings:not_saved")} description={problem} />
      )}
      <InputField
        size="lg"
        orientation="vertical"
        type="url"
        dir="ltr"
        maxLength={500}
        placeholder="http://10.0.0.5:8080"
        label={t("od-ai-settings:address")}
        description={t("od-ai-settings:address_about")}
        value={typed.address}
        onChange={(event) => {
          change({ address: event.target.value.trim() });
          setFound(NOTHING);
          setIsConfirmed(false);
        }}
        onBlur={() => isOtherServer && !found.models.length && void look(typed)}
        error={found.problem || undefined}
      />
      {found.isPublic && (
        <Banner
          variant="warning"
          placement="inline"
          title={t("od-ai-settings:public.title")}
          description={
            isOtherServer ? (
              <CheckboxField
                size="md"
                label={t("od-ai-settings:public.confirm")}
                checked={isConfirmed}
                onCheckedChange={setIsConfirmed}
              />
            ) : undefined
          }
        />
      )}
      <InputField
        size="lg"
        orientation="vertical"
        type="password"
        autoComplete="off"
        dir="ltr"
        maxLength={500}
        label={t("od-ai-settings:key")}
        description={t(
          !saved.key_set
            ? "od-ai-settings:key_none"
            : isOtherServer
              ? "od-ai-settings:key_removed"
              : "od-ai-settings:key_saved"
        )}
        value={typed.key}
        onChange={(event) => change({ key: event.target.value })}
        onBlur={() => typed.key && void look(typed)}
      />
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-0 flex-1 basis-72">
          {found.models.length > 0 ? (
            <SelectField<string>
              size="lg"
              label={t("od-ai-settings:model")}
              options={[...(isGone ? [typed.model] : []), ...found.models].map((value) => ({ value, label: value }))}
              value={typed.model || null}
              onValueChange={(model) => model && change({ model })}
              placeholder={t("od-ai-settings:model_choose")}
              error={isGone ? t("od-ai-settings:model_gone") : undefined}
            />
          ) : (
            <InputField
              size="lg"
              orientation="vertical"
              dir="ltr"
              maxLength={200}
              label={t("od-ai-settings:model")}
              value={typed.model}
              onChange={(event) => change({ model: event.target.value })}
            />
          )}
        </div>
        <Button
          variant="secondary"
          size="lg"
          stretch="auto"
          label={t("od-ai-settings:find_models")}
          onClick={() => void look(typed)}
          loading={isLooking}
          disabled={!typed.address}
        />
      </div>
      <ConnectionTest
        server={{
          address: typed.address,
          key: typed.key,
          model: typed.model,
          first_word_seconds: isOutside("first_word_seconds") ? saved.first_word_seconds : limits.first_word_seconds,
        }}
        lastReport={saved.last_test}
        onReport={onReport}
      />
      <div className="grid items-end gap-x-6 gap-y-5 @min-[40rem]:grid-cols-2">
        {AI_LIMITS.map((name) => (
          <InputField
            key={name}
            size="lg"
            orientation="vertical"
            type="number"
            min={RANGES[name][0]}
            max={RANGES[name][1]}
            label={t(`od-ai-settings:${name}`)}
            description={t(`od-ai-settings:${name}_about`)}
            value={typed[name]}
            onChange={(event) => change({ [name]: event.target.value })}
            error={
              isOutside(name) ? t("od-ai-settings:range", { least: RANGES[name][0], most: RANGES[name][1] }) : undefined
            }
          />
        ))}
      </div>
      <p className="text-caption-md-regular text-tertiary">{t("od-ai-settings:foot")}</p>
    </form>
  );
}
