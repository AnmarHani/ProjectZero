// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import useSWR, { useSWRConfig } from "swr";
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
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { ProjectZeroAudiencePicker } from "@/projectzero/components/audience-picker";
import { toBody } from "@/projectzero/services/access.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { docsService } from "./service";
import type { TDocShareMode, TDocSharing } from "./service";

type Props = { pageId: string; projectId: string; onSaved: (mode: TDocShareMode) => void; onClose: () => void };

export function ShareDocDialog(props: Props) {
  const { t } = useTranslation();
  const { data: viewer } = useUser();
  const { data, error, mutate } = useSWR(
    viewer ? ["pz-doc-sharing", viewer.id, props.pageId, props.projectId] : null,
    () => docsService.sharing(props.pageId, props.projectId),
    { revalidateOnMount: true, shouldRetryOnError: false }
  );
  return (
    <Dialog open onOpenChange={(open) => !open && props.onClose()}>
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-docs:share.title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          {viewer && data?.can_share && !error ? (
            <EditSharing initial={data} userId={viewer.id} {...props} />
          ) : (
            <DialogBody>
              {error || data ? (
                <div className="flex flex-col items-start gap-2">
                  <p role="alert">{t("pz-docs:share.failed")}</p>
                  {error && (
                    <Button
                      size="md"
                      variant="secondary"
                      stretch="auto"
                      label={t("common.retry")}
                      onClick={() => void mutate()}
                    />
                  )}
                </div>
              ) : (
                <p role="status">{t("common.loading")}</p>
              )}
            </DialogBody>
          )}
        </DialogMain>
      </DialogContent>
    </Dialog>
  );
}

function EditSharing({
  initial,
  pageId,
  projectId,
  onSaved,
  onClose,
  userId,
}: Props & { initial: TDocSharing; userId: string }) {
  const { t } = useTranslation();
  const { mutate } = useSWRConfig();
  const [mode, setMode] = useState(initial.sharing);
  const [entries, setEntries] = useState(initial.audience);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    if (saving || (mode === "audience" && !entries.length)) return;
    setSaving(true);
    setError("");
    try {
      const result = await docsService.share(pageId, projectId, {
        sharing: mode,
        audience: mode === "audience" ? toBody(entries) : [],
      });
      await mutate(["pz-doc-sharing", userId, pageId, projectId], result, { revalidate: false });
      void mutate((key) => Array.isArray(key) && key[0] === "pz-docs");
      onSaved(result.sharing);
      onClose();
    } catch (refusal) {
      setError((refusal as TPzError).message || t("pz-docs:share.failed"));
      setSaving(false);
    }
  };
  return (
    <form onSubmit={(event) => void save(event)} className="flex min-h-0 flex-1 flex-col">
      <DialogBody>
        <div className="flex flex-col gap-4">
          <RadioGroupField<TDocShareMode>
            name="sharing"
            size="lg"
            orientation="vertical"
            density="comfortable"
            label={t("pz-docs:create.visibility")}
            value={mode}
            onValueChange={setMode}
            disabled={saving}
          >
            <RadioGroupFieldOption value="private" label={t("pz-docs:create.private")} />
            <RadioGroupFieldOption value="project" label={t("pz-docs:create.shared")} />
            <RadioGroupFieldOption value="audience" label={t("pz-docs:share.selected")} />
          </RadioGroupField>
          {mode === "audience" && (
            <ProjectZeroAudiencePicker
              kinds={["person", "team", "department"]}
              label={t("pz-docs:share.recipients")}
              value={entries}
              onChange={setEntries}
              disabled={saving}
            />
          )}
          <p className="text-body-xs-regular text-secondary">{t("pz-docs:share.hint")}</p>
          {error && (
            <p role="alert" className="text-body-xs-regular text-danger-primary">
              {error}
            </p>
          )}
        </div>
      </DialogBody>
      <DialogActions>
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          onClick={onClose}
          disabled={saving}
          label={t("common.cancel")}
        />
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          loading={saving}
          disabled={mode === "audience" && !entries.length}
          label={t("save")}
        />
      </DialogActions>
    </form>
  );
}
