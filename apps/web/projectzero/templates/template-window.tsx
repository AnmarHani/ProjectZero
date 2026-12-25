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
import { UseInCycleModal } from "./cycle/use-in-cycle-modal";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { templateService } from "@/projectzero/services/template.service";
import type { TTemplate } from "@/projectzero/services/template.service";
import { useAfterRun } from "./use-after-run";
import { ReadNotice, UseTemplatePanel } from "./use-dialog";

type TChoice = {
  kind: "cycle";
  projectId: string | null;
  template: TTemplate | null;
  onChoose: (template: TTemplate | null) => void;
  disabled: boolean;
  onProject?: (id: string) => void;
};

const TemplateChoice = createContext<TChoice | null>(null);

/** The chip "From template" in Plane's form of a New window whose content is `ProjectZeroTemplateContent`; elsewhere none. */
export function ProjectZeroTemplateChip() {
  const choice = useContext(TemplateChoice);
  if (!choice) return null;
  return <UseInCycleModal {...choice} />;
}

type Props = ComponentProps<typeof DialogContent> & {
  kind: "cycle";
  /** Only a window that makes something new has the chip. */
  isNew: boolean;
  projectId?: string | null;
  onProject?: (projectId: string) => void;
  onClose: () => void;
};

/**
 * The content of Plane's New cycle window, which may also make what a template holds. Plane's content stays as it is until a template is chosen; then the window shows what the template asks
 * for beside what it would create. Removing the template brings Plane's form back, empty.
 */
export const ProjectZeroTemplateContent = observer(function ProjectZeroTemplateContent(props: Props) {
  const { kind, isNew, projectId = null, onProject, onClose, children, ...content } = props;
  const { t } = useTranslation();
  const [template, setTemplate] = useState<TTemplate | null>(null);
  const [busy, setBusy] = useState(false);
  const afterRun = useAfterRun();
  const { data, error, mutate } = useSWR(template ? ["pz-template", template.id] : null, () =>
    templateService.read(template!.id)
  );
  const choice = useMemo<TChoice>(
    () => ({ kind, projectId, onProject, template, onChoose: setTemplate, disabled: busy }),
    [kind, projectId, onProject, template, busy]
  );
  const plane = <DialogContent {...content}>{children}</DialogContent>;
  if (!isNew) return plane;

  if (!template) return <TemplateChoice.Provider value={choice}>{plane}</TemplateChoice.Provider>;

  const header = (
    <DialogHeader>
      <div className="flex min-w-0 flex-wrap items-center gap-1">
        <ProjectZeroTemplateChip />
      </div>
      <DialogHeading>
        <DialogTitle>{t("pz-templates:use.title", { name: template.name.label })}</DialogTitle>
      </DialogHeading>
    </DialogHeader>
  );

  return (
    <TemplateChoice.Provider value={choice}>
      <DialogContent size="xl">
        {data?.payload ? (
          <UseTemplatePanel
            key={template.id}
            template={data}
            payload={data.payload}
            projectId={projectId}
            header={header}
            onBusy={setBusy}
            onClose={onClose}
            onUsed={afterRun}
          />
        ) : (
          <>
            <DialogMain>
              {header}
              <DialogBody>
                <ReadNotice isRead={!!data} error={error as TPzError | undefined} onRetry={() => void mutate()} />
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
