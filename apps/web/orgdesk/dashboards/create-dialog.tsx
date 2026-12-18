// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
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
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { useTranslation } from "@plane/i18n";
import { useAppRouter } from "@/hooks/use-app-router";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { dashboardService } from "./dashboard.service";
import type { TStarter } from "./dashboard.service";

type TStart = TStarter | "empty";
const STARTS: TStart[] = ["work_items", "requests", "empty"];

/**
 * A name and what to start with. A new dashboard is the person's own, so one name in the language they read is enough;
 * the other is added when it is renamed.
 */
export function CreateDashboardDialog({ workspaceSlug, onClose }: { workspaceSlug: string; onClose: () => void }) {
  const { t, currentLocale } = useTranslation();
  const router = useAppRouter();
  const { mutate } = useSWRConfig();
  const [name, setName] = useState("");
  const [start, setStart] = useState<TStart>("work_items");
  const [nameError, setNameError] = useState<string>();
  const [error, setError] = useState<string>();
  const [isSaving, setIsSaving] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!name.trim()) {
      setNameError(t("od-common:name.needed"));
      return;
    }
    setIsSaving(true);
    try {
      const names = currentLocale === "ar" ? { en: "", ar: name.trim() } : { en: name.trim(), ar: "" };
      const dashboard = await dashboardService.create(names, start === "empty" ? null : start);
      void mutate((key) => Array.isArray(key) && key[0] === "od-dashboards");
      router.push(`/${workspaceSlug}/dashboards/${dashboard.id}/`);
    } catch (refusal) {
      setError((refusal as TOdError).message || t("od-common:try_again"));
      setIsSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <form onSubmit={(event) => void submit(event)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("od-dashboards:new")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4">
                <InputField
                  size="lg"
                  orientation="vertical"
                  type="text"
                  maxLength={255}
                  dir="auto"
                  label={t("od-dashboards:create.name")}
                  value={name}
                  onChange={(event) => {
                    setName(event.target.value);
                    setNameError(undefined);
                  }}
                  error={nameError}
                />
                <RadioGroupField<TStart>
                  name="start"
                  size="lg"
                  density="comfortable"
                  orientation="vertical"
                  label={t("od-dashboards:create.start")}
                  value={start}
                  onValueChange={setStart}
                >
                  {STARTS.map((each) => (
                    <RadioGroupFieldOption
                      key={each}
                      value={each}
                      label={t(`od-dashboards:create.${each}`)}
                      description={t(`od-dashboards:create.${each}_text`)}
                    />
                  ))}
                </RadioGroupField>
                {error && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {error}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button variant="secondary" size="md" stretch="auto" onClick={onClose} label={t("common.cancel")} />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={isSaving}
              label={t("od-dashboards:create.create")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
