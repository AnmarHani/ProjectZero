// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import { observer } from "mobx-react";
import { Banner } from "@makeplane/propel/components/banner";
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
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useProject } from "@/hooks/store/use-project";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { CheckStep } from "./check-step";
import { ColumnsStep } from "./columns-step";
import { FileStep } from "./file-step";
import { optionsOf } from "./options";
import { RunStep } from "./run-step";
import { importService } from "./service";
import type { TImportOptions, TImportReview } from "./service";

const STEPS = ["file", "columns", "check", "done"] as const;
type TStep = (typeof STEPS)[number];

type Props = {
  projectId: string;
  /** An import that is running or has ended, to show it. */
  opened: string | null;
  onClose: () => void;
};

/**
 * Work items from a CSV or Excel file: the file, the field of each column, what the rows become, and the import itself.
 * The server reads the file again after each change, so what stands here is what will be made.
 */
export const ImportWindow = observer(function ImportWindow({ projectId, opened, onClose }: Props) {
  const { t } = useTranslation();
  const { isMobile } = usePlatformOS();
  const project = useProject().getProjectById(projectId);
  const [step, setStep] = useState<TStep>(opened ? "done" : "file");
  const [importId, setImportId] = useState(opened);
  const [review, setReview] = useState<TImportReview>();
  const [options, setOptions] = useState<TImportOptions>();
  const [leavesOut, setLeavesOut] = useState(false);
  const [automations, setAutomations] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const latest = useRef(0);

  /** Only the answer to the newest question counts. */
  const ask = async <T,>(question: () => Promise<T>, take: (answer: T) => void) => {
    const mine = ++latest.current;
    setBusy(true);
    setProblem("");
    try {
      const answer = await question();
      if (mine === latest.current) take(answer);
    } catch (refusal) {
      if (mine === latest.current) setProblem((refusal as TPzError).message || t("pz-common:try_again"));
    }
    if (mine === latest.current) setBusy(false);
  };

  const begin = (file: File) =>
    void ask(
      () => importService.begin(projectId, file),
      (found) => {
        setReview(found);
        setOptions(optionsOf(found));
        setLeavesOut(false);
        setStep("columns");
      }
    );

  const change = (next: TImportOptions) => {
    if (!review) return;
    const before = options;
    setOptions(next);
    void ask(
      () =>
        importService.review(projectId, review.id, next).catch((refusal) => {
          // The file cannot be read in this way, so what stood here stays.
          if (next.columns === null) setOptions(before);
          throw refusal;
        }),
      (found) => {
        setReview(found);
        if (next.columns === null) setOptions(optionsOf(found));
      }
    );
  };

  const start = () => {
    if (!review || !options) return;
    void ask(
      () => importService.start(projectId, review.id, { ...options, leave_out: leavesOut, automations }),
      ({ id }) => {
        setImportId(id);
        setStep("done");
      }
    );
  };

  const go = (to: TStep) => {
    setProblem("");
    setStep(to);
  };

  const undecided = review?.columns.some(({ date_order }) => date_order === "ask") ?? false;
  const { all = 0, ready = 0 } = review?.row_counts ?? {};
  const canStart = ready > 0 && (ready === all || leavesOut);

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()} disablePointerDismissal={step !== "file"}>
      <DialogContent size={isMobile ? "full" : "xl"} density={isMobile ? "compact" : undefined}>
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-imports:title", { project: isolated(project?.name ?? "") })}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          {/* Each step begins at its top. */}
          <DialogBody key={step}>
            <div className="flex flex-col gap-5 pb-2" aria-busy={busy}>
              <ol className="flex flex-wrap gap-x-4 gap-y-1 text-body-xs-medium">
                {STEPS.map((name, index) => (
                  <li
                    key={name}
                    aria-current={name === step ? "step" : undefined}
                    className={cn(
                      "flex items-center gap-1.5",
                      name === step
                        ? "text-accent-primary"
                        : index < STEPS.indexOf(step)
                          ? "text-secondary"
                          : "text-tertiary"
                    )}
                  >
                    <span className="tabular-nums">{index + 1}</span>
                    {t(`pz-imports:step.${name}`)}
                  </li>
                ))}
              </ol>
              {problem && <Banner variant="danger" placement="inline" title={problem} />}
              {step === "file" && (
                <FileStep
                  projectId={projectId}
                  busy={busy}
                  onChoose={begin}
                  onOpen={(id) => {
                    setImportId(id);
                    go("done");
                  }}
                />
              )}
              {step === "columns" && review && options && (
                <ColumnsStep review={review} options={options} onChange={change} />
              )}
              {step === "check" && review && (
                <CheckStep
                  projectId={projectId}
                  review={review}
                  leavesOut={leavesOut}
                  onLeavesOut={setLeavesOut}
                  automations={automations}
                  onAutomations={setAutomations}
                />
              )}
              {step === "done" && importId && <RunStep projectId={projectId} id={importId} />}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          {(step === "file" || step === "done") && (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t(step === "file" ? "cancel" : "pz-imports:close")}
              onClick={onClose}
            />
          )}
          {step === "columns" && (
            <>
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("common.back")}
                onClick={() => go("file")}
              />
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("pz-imports:to_check")}
                loading={busy}
                disabled={busy || !review?.has_title || undecided}
                onClick={() => go("check")}
              />
            </>
          )}
          {step === "check" && (
            <>
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("common.back")}
                disabled={busy}
                onClick={() => go("columns")}
              />
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("pz-imports:start", { count: ready })}
                loading={busy}
                disabled={busy || !canStart}
                onClick={start}
              />
            </>
          )}
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
});
