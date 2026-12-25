// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Badge } from "@makeplane/propel/components/badge";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { SelectField } from "@makeplane/propel/components/select-field";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { aiSettingsService } from "@/projectzero/services/ai-settings.service";
import type { TAiCapability, TAiCapabilityItem, TAiConnection } from "@/projectzero/services/ai-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";

const OFF_VALUE = "__off__";

type Props = {
  types: TAiCapabilityItem[] | undefined;
  connections: TAiConnection[] | undefined;
  error: unknown;
  onRetry: () => void;
  onChanged: () => Promise<void>;
  onOpenConnections: () => void;
};

/** Which saved connection each kind of AI work uses, with one button to use the same for all. */
export function TypesView({ types, connections, error, onRetry, onChanged, onOpenConnections }: Props) {
  const { t } = useTranslation();
  const [bulkValue, setBulkValue] = useState<string>(OFF_VALUE);
  const [isAssigningAll, setIsAssigningAll] = useState(false);

  if (error) {
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("pz-ai-settings:could_not_load")}
        rootClassName="rounded-lg border border-subtle py-10"
        actions={[{ label: t("common.retry"), onClick: onRetry, variant: "secondary" }]}
      />
    );
  }

  if (!types || !connections) {
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="88px" width="100%" />
        <div className="grid gap-4 @min-[48rem]:grid-cols-2">
          <Loader.Item height="180px" width="100%" />
          <Loader.Item height="180px" width="100%" />
          <Loader.Item height="180px" width="100%" />
          <Loader.Item height="180px" width="100%" />
        </div>
      </Loader>
    );
  }

  const connectionOptions = [
    { value: OFF_VALUE, label: t("pz-ai-settings:types.off_option") },
    ...connections.map((conn) => ({
      value: conn.id,
      label: `${conn.name} · ${conn.model}`,
      description: t(`pz-ai-settings:providers.${conn.provider}`),
    })),
  ];

  const assignAll = async () => {
    setIsAssigningAll(true);
    try {
      await aiSettingsService.assignAllTypes(bulkValue === OFF_VALUE ? null : bulkValue);
      await onChanged();
    } catch (err) {
      setToast({
        type: "error",
        title: t("pz-settings:not_saved"),
        message: (err as Partial<TPzError>).message || t("pz-settings:try_again"),
      });
    } finally {
      setIsAssigningAll(false);
    }
  };

  return (
    <section className="flex min-w-0 flex-col gap-6">
      <SettingsHeading
        variant="h6"
        title={t("pz-ai-settings:types.title")}
        description={t("pz-ai-settings:types.about")}
      />

      {connections.length === 0 ? (
        <Banner
          variant="info"
          placement="inline"
          title={t("pz-ai-settings:types.empty_connections")}
          description={
            <div className="pt-1">
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                label={t("pz-ai-settings:types.go_to_connections")}
                onClick={onOpenConnections}
              />
            </div>
          }
        />
      ) : (
        <div className="flex min-w-0 flex-col gap-3 rounded-lg border border-subtle bg-layer-1 p-4 @min-[48rem]:flex-row @min-[48rem]:items-end @min-[48rem]:justify-between">
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <h3 className="text-body-sm-semibold text-primary">{t("pz-ai-settings:assign_all.title")}</h3>
            <p className="text-caption-md-regular text-secondary">{t("pz-ai-settings:assign_all.about")}</p>
          </div>
          <div className="flex min-w-0 flex-col gap-2 @min-[36rem]:flex-row @min-[36rem]:items-end">
            <div className="w-full min-w-0 @min-[48rem]:w-72 [&_*]:min-w-0">
              <SelectField<string>
                size="md"
                label={t("pz-ai-settings:assign_all.label")}
                value={bulkValue}
                onValueChange={(value) => value && setBulkValue(value)}
                options={connectionOptions}
              />
            </div>
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-ai-settings:assign_all.button")}
              loading={isAssigningAll}
              onClick={() => void assignAll()}
            />
          </div>
        </div>
      )}

      <div className="grid min-w-0 items-start gap-4 @min-[48rem]:grid-cols-2">
        {types.map((item) => (
          <CapabilityCard key={item.capability} item={item} options={connectionOptions} onChanged={onChanged} />
        ))}
      </div>
    </section>
  );
}

function CapabilityCard({
  item,
  options,
  onChanged,
}: {
  item: TAiCapabilityItem;
  options: { value: string; label: string; description?: string }[];
  onChanged: () => Promise<void>;
}) {
  const { t } = useTranslation();
  const [isUpdating, setIsUpdating] = useState(false);
  const [showInstructions, setShowInstructions] = useState(false);
  const [draftInstructions, setDraftInstructions] = useState(item.extra_instructions);
  const [isSavingInstructions, setIsSavingInstructions] = useState(false);

  const selected = item.connection_id ?? OFF_VALUE;
  const instructionsChanged = draftInstructions.trim() !== item.extra_instructions.trim();

  const patch = async (capability: TAiCapability, body: Parameters<typeof aiSettingsService.updateType>[1]) => {
    setIsUpdating(true);
    try {
      await aiSettingsService.updateType(capability, body);
      await onChanged();
    } catch (err) {
      setToast({
        type: "error",
        title: t("pz-settings:not_saved"),
        message: (err as Partial<TPzError>).message || t("pz-settings:try_again"),
      });
    } finally {
      setIsUpdating(false);
    }
  };

  const saveInstructions = async () => {
    setIsSavingInstructions(true);
    try {
      await aiSettingsService.updateType(item.capability, { extra_instructions: draftInstructions.trim() });
      await onChanged();
    } catch (err) {
      setToast({
        type: "error",
        title: t("pz-settings:not_saved"),
        message: (err as Partial<TPzError>).message || t("pz-settings:try_again"),
      });
    } finally {
      setIsSavingInstructions(false);
    }
  };

  return (
    <article className="flex min-w-0 flex-col gap-4 rounded-lg border border-subtle bg-surface-1 p-4">
      <div className="flex flex-col gap-1.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-body-sm-semibold text-primary">{t(`pz-ai-settings:types.${item.capability}.title`)}</h3>
          <div className="flex flex-wrap items-center gap-1.5">
            {item.connection?.is_external && (
              <Badge variant="warning" size="sm" label={t("pz-ai-settings:public.badge")} />
            )}
            <Badge
              variant={item.enabled ? "success" : "neutral"}
              size="sm"
              label={t(item.enabled ? "pz-ai-settings:status.active" : "pz-ai-settings:status.off")}
            />
          </div>
        </div>
        <p className="text-caption-md-regular text-secondary">{t(`pz-ai-settings:types.${item.capability}.about`)}</p>
      </div>

      <div className="w-full min-w-0 [&_*]:min-w-0">
        <SelectField<string>
          size="md"
          label={t("pz-ai-settings:types.connection_label")}
          value={selected}
          disabled={isUpdating}
          onValueChange={(value) => {
            if (!value || value === selected) return;
            void patch(item.capability, { connection_id: value === OFF_VALUE ? null : value });
          }}
          options={options}
        />
      </div>

      {item.supports_agentic && (
        <div className="rounded-md border border-subtle px-3 py-2">
          <SwitchField
            size="md"
            switchSize="sm"
            label={t("pz-ai-settings:agentic.label")}
            description={t(item.allow_agentic ? "pz-ai-settings:agentic.about_on" : "pz-ai-settings:agentic.about_off")}
            checked={item.allow_agentic}
            disabled={isUpdating}
            onCheckedChange={(allow_agentic) => void patch(item.capability, { allow_agentic })}
          />
        </div>
      )}

      <div className="mt-auto flex flex-col gap-3 border-t border-subtle pt-3">
        <div className="flex items-center justify-between gap-2">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            stretch="auto"
            aria-expanded={showInstructions}
            label={t("pz-ai-settings:instructions.toggle")}
            onClick={() => {
              setDraftInstructions(item.extra_instructions);
              setShowInstructions((open) => !open);
            }}
          />
          {!showInstructions && item.extra_instructions.trim() && (
            <Badge variant="neutral" size="sm" label={t("pz-ai-settings:instructions.custom_set")} />
          )}
        </div>

        {showInstructions && (
          <div className="flex flex-col gap-3">
            <div className="rounded-md bg-layer-1 p-3">
              <p className="mb-1 text-caption-sm-medium text-secondary">{t("pz-ai-settings:instructions.built_in")}</p>
              <p className="text-caption-sm-regular text-tertiary">{item.default_prompt}</p>
            </div>
            <TextAreaField
              size="lg"
              maxLength={4000}
              rows={3}
              label={t("pz-ai-settings:instructions.extra_label")}
              placeholder={t("pz-ai-settings:instructions.extra_placeholder")}
              description={t("pz-ai-settings:instructions.extra_about")}
              value={draftInstructions}
              onChange={(event) => setDraftInstructions(event.target.value)}
            />
            <div className="flex justify-end">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                stretch="auto"
                label={t("pz-ai-settings:instructions.save")}
                loading={isSavingInstructions}
                disabled={!instructionsChanged}
                onClick={() => void saveInstructions()}
              />
            </div>
          </div>
        )}
      </div>
    </article>
  );
}
