/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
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
import { DirectoryProjectPicker } from "@/projectzero/components/directory-project-picker";
import { ProjectPageService } from "@/services/page";
import { docHref, docPayload } from "./directory";
import type { TDocVisibility } from "./directory";

const pages = new ProjectPageService();

type Props = {
  workspaceSlug: string;
  destinations: ReadonlySet<string>;
  initialProject: string | null;
  onClose: () => void;
};

export function CreateDocDialog({ workspaceSlug, destinations, initialProject, onClose }: Props) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const [title, setTitle] = useState("");
  const [selected, setSelected] = useState(initialProject && destinations.has(initialProject) ? initialProject : null);
  const [visibility, setVisibility] = useState<TDocVisibility>("private");
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);
  const projectId = selected && destinations.has(selected) ? selected : null;
  const payload = docPayload(title, visibility);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!projectId || !payload || saving) return;
    setSaving(true);
    setFailed(false);
    try {
      const page = await pages.create(workspaceSlug, projectId, payload);
      if (!page?.id) throw new Error("The page service returned no doc ID.");
      router.push(docHref(workspaceSlug, { id: page.id, project: { id: projectId } }));
    } catch {
      setFailed(true);
      setSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !saving && onClose()}>
      <DialogContent size="md">
        <form onSubmit={(event) => void submit(event)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-docs:new")}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4">
                <InputField
                  size="lg"
                  orientation="vertical"
                  type="text"
                  dir="auto"
                  label={t("pz-docs:create.title")}
                  value={title}
                  disabled={saving}
                  onChange={(event) => setTitle(event.target.value)}
                />
                <DirectoryProjectPicker
                  requiredLabel={t("pz-docs:create.choose")}
                  projectIds={destinations}
                  value={projectId}
                  onChange={setSelected}
                  disabled={saving}
                />
                <RadioGroupField<TDocVisibility>
                  name="visibility"
                  size="lg"
                  density="comfortable"
                  orientation="vertical"
                  label={t("pz-docs:create.visibility")}
                  value={visibility}
                  onValueChange={setVisibility}
                  disabled={saving}
                >
                  <RadioGroupFieldOption value="private" label={t("pz-docs:create.private")} />
                  <RadioGroupFieldOption value="shared" label={t("pz-docs:create.shared")} />
                </RadioGroupField>
                {((selected && !projectId) || failed) && (
                  <p role="alert" className="text-body-xs-regular text-danger-primary">
                    {t(selected && !projectId ? "pz-docs:unavailable" : "pz-docs:create.failed")}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              type="button"
              disabled={saving}
              onClick={onClose}
              label={t("common.cancel")}
            />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={saving}
              disabled={!payload || !projectId || saving}
              label={t("pz-docs:create.action")}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
