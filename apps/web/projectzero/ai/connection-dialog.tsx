// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FormEvent } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import {
  AI_PROVIDERS,
  PROVIDER_DEFAULT_BASE_URLS,
  aiSettingsService,
} from "@/projectzero/services/ai-settings.service";
import type { TAiConnection, TAiProvider } from "@/projectzero/services/ai-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";

const DEFAULT_URLS_SET = new Set<string>(Object.values(PROVIDER_DEFAULT_BASE_URLS));

type Props = {
  /** Existing connection when editing; null when adding a new one. */
  connection: TAiConnection | null;
  onSaved: (saved: TAiConnection) => void;
  onClose: () => void;
};

/** Add or edit a saved multi-provider AI connection. */
export function ConnectionDialog({ connection, onSaved, onClose }: Props) {
  const { t } = useTranslation();
  const isEditing = connection !== null;

  const [name, setName] = useState(connection?.name ?? "");
  const [provider, setProvider] = useState<TAiProvider>(connection?.provider ?? "openai_compatible");
  const [baseUrl, setBaseUrl] = useState(connection?.base_url ?? "");
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState(connection?.model ?? "");
  const [confirmPublic, setConfirmPublic] = useState(false);

  const [models, setModels] = useState<string[]>([]);
  const [useManualModel, setUseManualModel] = useState(true);
  const [isPublic, setIsPublic] = useState(connection?.is_external ?? false);
  const [isFetchingModels, setIsFetchingModels] = useState(false);
  const [modelsError, setModelsError] = useState("");
  const [formError, setFormError] = useState("");
  const [fieldErrors, setFieldErrors] = useState<{ name?: string; baseUrl?: string; model?: string }>({});
  const [isSaving, setIsSaving] = useState(false);

  const providerChanged = isEditing && provider !== connection.provider;
  const urlChanged = isEditing && baseUrl.trim().replace(/\/+$/, "") !== connection.base_url.trim().replace(/\/+$/, "");
  const keyWillWipe = isEditing && connection.key_set && (providerChanged || urlChanged) && !apiKey.trim();
  const needsPublicConfirm = isPublic && (!isEditing || urlChanged || !connection.is_external);

  const changeProvider = (next: TAiProvider) => {
    setProvider(next);
    setFormError("");
    setModels([]);
    setModelsError("");
    setUseManualModel(true);
    setConfirmPublic(false);
    const trimmed = baseUrl.trim();
    if (!trimmed || DEFAULT_URLS_SET.has(trimmed)) {
      const nextUrl = PROVIDER_DEFAULT_BASE_URLS[next];
      setBaseUrl(nextUrl);
      setIsPublic(next !== "openai_compatible" && !!nextUrl);
    }
  };

  const fetchModels = async () => {
    const trimmedUrl = baseUrl.trim();
    if (!trimmedUrl && provider === "openai_compatible") {
      setFieldErrors((prev) => ({ ...prev, baseUrl: t("pz-ai-settings:dialog.url_required") }));
      return;
    }
    setIsFetchingModels(true);
    setModelsError("");
    setFormError("");
    try {
      const result = await aiSettingsService.fetchModels({
        provider,
        base_url: trimmedUrl,
        api_key: apiKey.trim(),
        connection_id: connection?.id ?? null,
      });
      setModels(result.models);
      setIsPublic(result.warning === "public_address");
      if (result.models.length > 0) {
        setUseManualModel(false);
        if (!model.trim()) setModel(result.models[0]);
      } else {
        setUseManualModel(true);
      }
    } catch (refusal) {
      setModels([]);
      setUseManualModel(true);
      setModelsError((refusal as TPzError).message || t("pz-settings:try_again"));
    } finally {
      setIsFetchingModels(false);
    }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    event.stopPropagation();
    const errors: { name?: string; baseUrl?: string; model?: string } = {};
    if (!name.trim()) errors.name = t("pz-ai-settings:dialog.name_required");
    if (!baseUrl.trim() && provider === "openai_compatible") errors.baseUrl = t("pz-ai-settings:dialog.url_required");
    if (!model.trim()) errors.model = t("pz-ai-settings:dialog.model_required");
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setIsSaving(true);
    setFormError("");
    setFieldErrors({});
    try {
      const payload = {
        name: name.trim(),
        provider,
        base_url: baseUrl.trim(),
        model: model.trim(),
        ...(apiKey.trim() ? { api_key: apiKey.trim() } : {}),
        ...(confirmPublic ? { confirm_public: true } : {}),
      };
      const saved = isEditing
        ? await aiSettingsService.updateConnection(connection.id, payload)
        : await aiSettingsService.createConnection(payload);
      onSaved(saved);
    } catch (refusal) {
      const { code, message } = refusal as TPzError;
      if (code === "public_address") {
        setIsPublic(true);
        setFormError(message || t("pz-ai-settings:public.title"));
      } else {
        setFormError(message || t("pz-settings:try_again"));
      }
      setIsSaving(false);
    }
  };

  const providerOptions = AI_PROVIDERS.map((value) => ({
    value,
    label: t(`pz-ai-settings:providers.${value}`),
    description: t(`pz-ai-settings:providers.${value}_hint`),
  }));

  const modelOptions = models.includes(model) || !model.trim() ? models : [model, ...models];

  const keyDescription = keyWillWipe
    ? t("pz-ai-settings:dialog.api_key_wiped")
    : isEditing && connection.key_set
      ? t("pz-ai-settings:dialog.api_key_saved")
      : provider === "openai_compatible"
        ? t("pz-ai-settings:dialog.api_key_optional")
        : t("pz-ai-settings:dialog.api_key_required_hint");

  return (
    <Dialog open onOpenChange={(open) => !open && !isSaving && onClose()}>
      <DialogContent size="lg">
        <form className="contents" onSubmit={(event) => void submit(event)} noValidate>
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>
                  {t(isEditing ? "pz-ai-settings:dialog.edit_title" : "pz-ai-settings:dialog.add_title")}
                </DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4 pb-2">
                {formError && <Banner variant="danger" placement="inline" title={formError} />}

                <InputField
                  size="lg"
                  orientation="vertical"
                  maxLength={120}
                  label={t("pz-ai-settings:dialog.name")}
                  placeholder={t("pz-ai-settings:dialog.name_placeholder")}
                  value={name}
                  onChange={(event) => {
                    setName(event.target.value);
                    setFieldErrors((prev) => ({ ...prev, name: undefined }));
                  }}
                  error={fieldErrors.name}
                />

                <SelectField<TAiProvider>
                  size="lg"
                  label={t("pz-ai-settings:dialog.provider")}
                  value={provider}
                  onValueChange={(value) => value && changeProvider(value)}
                  options={providerOptions}
                />

                <InputField
                  size="lg"
                  orientation="vertical"
                  type="url"
                  dir="ltr"
                  maxLength={500}
                  label={t("pz-ai-settings:dialog.base_url")}
                  placeholder={PROVIDER_DEFAULT_BASE_URLS[provider] || t("pz-ai-settings:dialog.base_url_placeholder")}
                  description={t("pz-ai-settings:dialog.base_url_about")}
                  value={baseUrl}
                  onChange={(event) => {
                    setBaseUrl(event.target.value);
                    setModels([]);
                    setModelsError("");
                    setConfirmPublic(false);
                    setFieldErrors((prev) => ({ ...prev, baseUrl: undefined }));
                  }}
                  error={fieldErrors.baseUrl || modelsError || undefined}
                />

                {isPublic && (
                  <Banner
                    variant="warning"
                    placement="inline"
                    title={t("pz-ai-settings:public.title")}
                    description={
                      needsPublicConfirm ? (
                        <CheckboxField
                          size="md"
                          label={t("pz-ai-settings:public.confirm")}
                          checked={confirmPublic}
                          onCheckedChange={setConfirmPublic}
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
                  label={t("pz-ai-settings:dialog.api_key")}
                  description={keyDescription}
                  value={apiKey}
                  onChange={(event) => setApiKey(event.target.value)}
                />

                <div className="flex flex-col gap-2">
                  <div className="flex flex-wrap items-end gap-2">
                    <div className="min-w-0 flex-1 basis-64">
                      {!useManualModel && models.length > 0 ? (
                        <SelectField<string>
                          size="lg"
                          label={t("pz-ai-settings:dialog.model")}
                          value={model || null}
                          onValueChange={(value) => {
                            if (value) {
                              setModel(value);
                              setFieldErrors((prev) => ({ ...prev, model: undefined }));
                            }
                          }}
                          options={modelOptions.map((item) => ({ value: item, label: item }))}
                          placeholder={t("pz-ai-settings:model_choose")}
                          error={fieldErrors.model}
                        />
                      ) : (
                        <InputField
                          size="lg"
                          orientation="vertical"
                          dir="ltr"
                          maxLength={200}
                          label={t("pz-ai-settings:dialog.model")}
                          placeholder={t("pz-ai-settings:dialog.model_placeholder")}
                          value={model}
                          onChange={(event) => {
                            setModel(event.target.value);
                            setFieldErrors((prev) => ({ ...prev, model: undefined }));
                          }}
                          error={fieldErrors.model}
                        />
                      )}
                    </div>
                    <Button
                      type="button"
                      variant="secondary"
                      size="lg"
                      stretch="auto"
                      label={t("pz-ai-settings:dialog.fetch_models")}
                      loading={isFetchingModels}
                      onClick={() => void fetchModels()}
                    />
                  </div>
                  {models.length > 0 && (
                    <div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        stretch="auto"
                        label={t(
                          useManualModel
                            ? "pz-ai-settings:dialog.choose_from_list"
                            : "pz-ai-settings:dialog.manual_model"
                        )}
                        onClick={() => setUseManualModel((prev) => !prev)}
                      />
                    </div>
                  )}
                </div>
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              type="button"
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("cancel")}
              disabled={isSaving}
              onClick={onClose}
            />
            <Button
              type="submit"
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-ai-settings:dialog.save")}
              loading={isSaving}
              disabled={needsPublicConfirm && !confirmPublic && isPublic}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
