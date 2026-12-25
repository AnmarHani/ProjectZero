// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { useTranslation } from "@plane/i18n";
import type { IIssueDisplayFilterOptions, IIssueFilters, IProjectView, IWorkspaceView } from "@plane/types";
import { CreateUpdateProjectViewModal } from "@/components/views/modal";
import { CreateUpdateWorkspaceViewModal } from "@/components/workspace/views/modal";
import { DirectoryProjectPicker } from "../directory-project-picker";
import { allowedControls, choices, copySettings } from "./controls";

export function ReaderControls({
  display,
  onChange,
  workspace = false,
}: {
  display: IIssueDisplayFilterOptions;
  onChange: (value: IIssueDisplayFilterOptions) => void;
  workspace?: boolean;
}) {
  const { t } = useTranslation();
  const selected = allowedControls({ display_filters: display });
  return (
    <details className="w-full rounded-lg border border-subtle bg-layer-1 px-3 py-2 text-body-sm-regular">
      <summary className="cursor-pointer text-body-sm-medium text-primary">{t("pz-views:controls.title")}</summary>
      <p className="mt-1 text-body-xs-regular text-secondary">{t("pz-views:controls.hint")}</p>
      <div className="mt-2 grid gap-2 sm:grid-cols-2">
        {choices
          .filter((key) => workspace || key !== "project")
          .map((key) => (
            <Checkbox
              key={key}
              checked={selected.has(key)}
              label={t(`pz-views:controls.${key}`)}
              onCheckedChange={(on) => {
                const next = new Set(selected);
                if (on) next.add(key);
                else next.delete(key);
                const settings = { ...display, pz_controls: [...next] };
                onChange(settings);
              }}
            />
          ))}
      </div>
    </details>
  );
}

type Props = {
  view: IWorkspaceView | IProjectView;
  current?: IIssueFilters;
  workspaceSlug: string;
  projectId?: string;
  selectedProject?: string;
};
export const PrivateViewCopy = observer(function PrivateViewCopy({
  view,
  current,
  workspaceSlug,
  projectId,
  selectedProject,
}: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);
  const initial = {
    ...copySettings(view, current, selectedProject),
    name: t("pz-views:copy_name", { name: view.name }),
  };
  return (
    <>
      <Button
        variant="secondary"
        size="md"
        stretch="auto"
        label={t("pz-views:private_copy")}
        onClick={() => setOpen(true)}
      />
      {open &&
        (projectId ? (
          <CreateUpdateProjectViewModal
            workspaceSlug={workspaceSlug}
            projectId={projectId}
            preLoadedData={initial}
            isOpen
            onClose={close}
          />
        ) : (
          <CreateUpdateWorkspaceViewModal preLoadedData={initial} isOpen onClose={close} />
        ))}
    </>
  );
});

export function ProjectVariable({ project, update }: { project?: string; update: (value: string | null) => void }) {
  return (
    <div className="w-40 max-w-full min-w-0">
      <DirectoryProjectPicker value={project ?? null} onChange={update} />
    </div>
  );
}
