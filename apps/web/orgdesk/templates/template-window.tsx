// SPDX-License-Identifier: AGPL-3.0-only

import { createContext, useContext, useMemo, useState } from "react";
import type { ComponentProps } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import {
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { useUser } from "@/hooks/store/user";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { TNewPlace } from "@/orgdesk/services/place.service";
import { templateService } from "@/orgdesk/services/template.service";
import type { TTemplate } from "@/orgdesk/services/template.service";
import { TemplateChip } from "./from-template";
import { useAfterRun } from "./use-after-run";
import { ReadNotice, UseTemplatePanel } from "./use-dialog";

type TChoice = {
  kind: "cycle" | "project";
  projectId: string | null;
  where?: Partial<TNewPlace>;
  template: TTemplate | null;
  onChoose: (template: TTemplate | null) => void;
  disabled: boolean;
};

const TemplateChoice = createContext<TChoice | null>(null);

/** The chip "From template" in Plane's form of a New window whose content is `OrgdeskTemplateContent`; elsewhere none. */
export function OrgdeskTemplateChip() {
  const choice = useContext(TemplateChoice);
  if (!choice) return null;
  const { kind, projectId, where, template, onChoose, disabled } = choice;
  return (
    <TemplateChip
      kind={kind}
      projectId={projectId}
      where={where && { department: where.department, folder: where.folder }}
      template={template}
      onChoose={onChoose}
      disabled={disabled}
    />
  );
}

type Props = ComponentProps<typeof DialogContent> & {
  kind: "cycle" | "project";
  /** Only a window that makes something new has the chip. */
  isNew: boolean;
  projectId?: string | null;
  onProject?: (projectId: string) => void;
  /** Where the New project window makes it. */
  where?: Partial<TNewPlace>;
  onClose: () => void;
};

/**
 * The content of Plane's New cycle or New project window, which may also make what a template holds (design 11.14, "Using a template
 * once"). Plane's content stays as it is until a template is chosen; then the window shows what the template asks
 * for beside what it would create. Removing the template brings Plane's form back, empty.
 */
export const OrgdeskTemplateContent = observer(function OrgdeskTemplateContent(props: Props) {
  const { kind, isNew, projectId = null, onProject, where, onClose, children, ...content } = props;
  const { t } = useTranslation();
  const { projectsWithCreatePermissions } = useUser();
  const [template, setTemplate] = useState<TTemplate | null>(null);
  const [busy, setBusy] = useState(false);
  const afterRun = useAfterRun();
  const { data, error, mutate } = useSWR(template ? ["od-template", template.id] : null, () =>
    templateService.read(template!.id)
  );
  const choice = useMemo<TChoice>(
    () => ({ kind, projectId, where, template, onChoose: setTemplate, disabled: busy }),
    [kind, projectId, where, template, busy]
  );
  const plane = <DialogContent {...content}>{children}</DialogContent>;
  if (!isNew) return plane;

  if (!template) return <TemplateChoice.Provider value={choice}>{plane}</TemplateChoice.Provider>;

  const header = (
    <DialogHeader>
      <div className="flex min-w-0 flex-wrap items-center gap-1">
        {kind === "cycle" && (
          <ProjectSelect
            value={projectId}
            onChange={(id) => {
              if (id) onProject?.(id);
            }}
            multiple={false}
            variant="pill-sm"
            filterOption={(id) => !!projectsWithCreatePermissions?.[id]}
            disabled={busy}
          />
        )}
        <OrgdeskTemplateChip />
      </div>
      <DialogHeading>
        <DialogTitle>{t("od-templates:use.title", { name: template.name.label })}</DialogTitle>
      </DialogHeading>
    </DialogHeader>
  );

  return (
    <TemplateChoice.Provider value={choice}>
      <DialogContent size="xl">
        {data?.payload ? (
          <UseTemplatePanel
            key={template.id}
            template={template}
            payload={data.payload}
            projectId={projectId}
            header={header}
            startPlace={where}
            onBusy={setBusy}
            onClose={onClose}
            onUsed={afterRun}
          />
        ) : (
          <>
            <DialogMain>
              {header}
              <DialogBody>
                <ReadNotice isRead={!!data} error={error as TOdError | undefined} onRetry={() => void mutate()} />
              </DialogBody>
            </DialogMain>
            <DialogActions>
              <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
            </DialogActions>
          </>
        )}
      </DialogContent>
    </TemplateChoice.Provider>
  );
});
