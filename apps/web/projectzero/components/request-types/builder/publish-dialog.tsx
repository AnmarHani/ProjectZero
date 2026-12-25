// SPDX-License-Identifier: AGPL-3.0-only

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
import { TextButton } from "@makeplane/propel/components/text-button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useReason } from "@/projectzero/components/reason-dialog";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestTypeService } from "@/projectzero/services/request-type.service";
import type { TProblem, TRequestType } from "../types";
import { conditionProblem, isAboutCondition } from "./condition-problems";
import { missingLanguage } from "./missing-language";
import type { TBuilderTabProps } from "./tabs";

/** Where to put it right. All others are about the form. */
const TAB_OF: Record<string, string> = {
  no_resolver: "people",
  step_without_name: "approval",
  step_without_approver: "approval",
  approver_gone: "approval",
  hand_over_needs_target: "approval",
};

type Props = {
  type: TRequestType;
  run: TBuilderTabProps["run"];
  /** From the last try. They stay marked on the tabs until the next one. */
  problems: TProblem[];
  onProblems: (problems: TProblem[]) => void;
  openTab: (key: string) => void;
  onClose: () => void;
};

/** What publishing does, what is missing in one language, and what has to be put right first. */
export function PublishDialog({ type, run, problems, onProblems, openTab, onClose }: Props) {
  const { t, currentLocale } = useTranslation();
  const { withReason, reasonDialog } = useReason();
  const [isPublishing, setIsPublishing] = useState(false);
  const missing = missingLanguage(type.draft, type.name);
  const version = (type.version ?? 0) + 1;
  // The same words for the first version, which no request has kept.
  const kept = type.version === null ? "" : t("pz-request-types:publish.kept", { version: type.version });
  const inSteps = new Set<string | undefined>([undefined, ...type.draft.chain.steps.map(({ key }) => key)]);
  const lines = [
    ...[...new Set(problems.filter((one) => !isAboutCondition(one)).map(({ code }) => code))].map((code) => ({
      key: code,
      text: t(`pz-request-types:problem.${code}`),
      tab: code === "no_name" ? null : (TAB_OF[code] ?? "form"),
    })),
    ...problems.filter(isAboutCondition).map((problem) => ({
      key: [problem.code, problem.key, problem.operand].join(" "),
      text: conditionProblem(problem, type.draft, currentLocale, t),
      tab: inSteps.has(problem.key) ? "approval" : "form",
    })),
  ];

  const publish = async () => {
    setIsPublishing(true);
    onProblems([]);
    try {
      const answer = await withReason((reason) =>
        run(() => requestTypeService.publish(type.id, reason)).then(() => true)
      );
      if (answer) {
        setToast({ type: "success", title: t("pz-request-types:publish.done", { version }), message: kept });
        onClose();
      }
    } catch (refusal) {
      const { code, message, details } = refusal as TPzError;
      if (code === "cannot_publish" || code === "hand_over_needs_target") onProblems(details.problems as TProblem[]);
      else
        setToast({
          type: "error",
          title: t("pz-request-types:publish.failed"),
          message: message || t("pz-common:try_again"),
        });
    }
    setIsPublishing(false);
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-request-types:publish.title", { version })}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-4 pb-2 text-body-xs-regular text-secondary">
              <p>
                {t("pz-request-types:publish.text")} {kept}
              </p>
              {lines.length > 0 && (
                <div role="alert" className="flex flex-col gap-2 rounded-md bg-danger-subtle p-3">
                  <h3 className="text-body-xs-medium text-primary">{t("pz-request-types:publish.first")}</h3>
                  {lines.map(({ key, text, tab }) => (
                    <p key={key} className="flex flex-wrap items-baseline gap-x-2">
                      {text}
                      {tab && (
                        <TextButton
                          variant="primary"
                          size="md"
                          label={t("pz-request-types:publish.show")}
                          onClick={() => {
                            openTab(tab);
                            onClose();
                          }}
                        />
                      )}
                    </p>
                  ))}
                </div>
              )}
              {missing.length > 0 && (
                <div className="flex flex-col gap-2">
                  <h3 className="text-body-xs-medium text-primary">{t("pz-request-types:publish.one_language")}</h3>
                  <ul className="max-h-48 overflow-y-auto rounded-md bg-layer-1 p-3">
                    {missing.map(({ path, text, missing: language }) => (
                      // A question can be there twice, with its text and its help.
                      <li key={`${path} ${text}`} className="flex justify-between gap-3 py-0.5">
                        <bdi className="min-w-0 truncate text-primary">{text}</bdi>
                        <span className="shrink-0">{t(`pz-request-types:publish.no_${language}`)}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-request-types:publish.button")}
            loading={isPublishing}
            onClick={() => void publish()}
          />
        </DialogActions>
      </DialogContent>
      {reasonDialog}
    </Dialog>
  );
}
