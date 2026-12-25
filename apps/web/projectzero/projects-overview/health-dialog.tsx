// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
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
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { projectsOverviewService } from "@/projectzero/services/projects-overview.service";
import type { THealthStatus, TProjectRow } from "@/projectzero/services/projects-overview.service";
import { useReasons } from "./health";

const REASON_LENGTH = 500;
const SUGGESTION = "suggestion";
const STATUSES: readonly THealthStatus[] = ["on_track", "at_risk", "late"];

type Props = { project: TProjectRow; onClose: () => void; onSaved: (project: TProjectRow) => void };

/** What whoever manages the project says about it, or what its dates and budget suggest. */
export function HealthDialog({ project, onClose, onSaved }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const reasonsOf = useReasons();
  const { health } = project;
  const [status, setStatus] = useState<string>(health.chosen && health.status ? health.status : SUGGESTION);
  const [reason, setReason] = useState(health.chosen?.reason ?? "");
  const [wasTried, setWasTried] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const isChosen = status !== SUGGESTION;
  const suggested = t(`pz-projects-overview:health.${health.suggested ?? "none"}`);

  const save = async () => {
    setWasTried(true);
    if (isChosen && !reason.trim()) return;
    setIsBusy(true);
    setFailure("");
    try {
      onSaved(
        await projectsOverviewService.setHealth(
          project.id,
          isChosen ? (status as THealthStatus) : null,
          isChosen ? reason.trim() : ""
        )
      );
    } catch (refusal) {
      setFailure((refusal as TPzError).message || t("pz-common:try_again"));
      setIsBusy(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !isBusy && onClose()}>
      <DialogContent size="sm">
        <form
          className="contents"
          onSubmit={(event) => {
            event.preventDefault();
            if (!isBusy) void save();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-projects-overview:change.title", { name: isolated(project.name) })}</DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-5 pb-2">
                <RadioGroupField
                  name={`${id}-status`}
                  size="md"
                  density="comfortable"
                  label={t("pz-projects-overview:change.label")}
                  value={status}
                  onValueChange={(value: string) => setStatus(value)}
                >
                  <RadioGroupFieldOption
                    value={SUGGESTION}
                    label={t("pz-projects-overview:change.suggestion", { health: suggested })}
                    description={reasonsOf(health) || t("pz-projects-overview:change.all_well")}
                  />
                  {STATUSES.map((each) => (
                    <RadioGroupFieldOption key={each} value={each} label={t(`pz-projects-overview:health.${each}`)} />
                  ))}
                </RadioGroupField>
                {isChosen && (
                  <TextAreaField
                    size="lg"
                    rows={3}
                    dir="auto"
                    maxLength={REASON_LENGTH}
                    label={t("pz-projects-overview:change.reason")}
                    hint={t("pz-projects-overview:change.reason_about")}
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    error={wasTried && !reason.trim() ? t("pz-projects-overview:change.reason_needed") : undefined}
                  />
                )}
                {failure && (
                  <p role="alert" className="text-body-sm-regular text-danger-primary">
                    {failure}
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
              label={t("cancel")}
              disabled={isBusy}
              onClick={onClose}
            />
            <Button type="submit" variant="primary" size="md" stretch="auto" label={t("save")} loading={isBusy} />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
