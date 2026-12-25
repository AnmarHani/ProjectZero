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
import { Icon } from "@makeplane/propel/components/icon";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { AddOutline, AiStar1Outline, UploadOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { FormDrawing } from "./drawing";
import { ImportDialog } from "./import/dialog";
import { useExamples, useMakeForm } from "./use-forms";

type TMake = ReturnType<typeof useMakeForm>;

/** Ready-made forms to start from. One click makes a form of one's own. */
export function Examples({ make }: { make: TMake }) {
  const { t, currentLocale } = useTranslation();
  const { data, error, mutate } = useExamples();
  const { busy, fromExample } = make;
  if (error && !data) return <CouldNotLoad title={t("pz-questionnaires:start.not_loaded")} retry={() => mutate()} />;
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,200px),1fr))] gap-3">
      {!data &&
        Array.from({ length: 8 }, (_, at) => (
          // oxlint-disable-next-line react/no-array-index-key -- frames without data
          <div key={at} className="aspect-[4/3] animate-pulse rounded-lg bg-layer-3 motion-reduce:animate-none" />
        ))}
      {data?.results.map(({ key, name, about, drawing }) => (
        <button
          key={key}
          type="button"
          disabled={!!busy}
          aria-busy={busy === key}
          onClick={() => void fromExample(key)}
          className={cn(
            "flex min-w-0 cursor-pointer flex-col overflow-hidden rounded-lg border border-subtle bg-surface-1 text-start transition-colors outline-none",
            "hover:border-accent-strong focus-visible:ring-2 focus-visible:ring-accent-strong disabled:cursor-default",
            busy && busy !== key && "opacity-50"
          )}
        >
          <FormDrawing drawing={drawing} language={currentLocale} className="border-b border-subtle" />
          <span className="flex flex-col gap-0.5 p-3">
            <span className="text-body-sm-medium text-primary">{name}</span>
            <span className="text-body-xs-regular text-tertiary">
              {busy === key ? t("pz-questionnaires:start.making") : about}
            </span>
          </span>
        </button>
      ))}
    </div>
  );
}

/** Start with nothing, one of the examples, a few words about what one wants to know, or a form from elsewhere. */
export function StartDialog({ workspaceSlug, onClose }: { workspaceSlug: string; onClose: () => void }) {
  const { t } = useTranslation();
  const { data } = useExamples();
  const make = useMakeForm(workspaceSlug);
  const { busy, describe, startEmpty } = make;
  const [text, setText] = useState<string | null>(null);
  const [isImporting, setIsImporting] = useState(false);
  const isDescribing = text !== null;
  if (isImporting) return <ImportDialog make={make} onClose={() => setIsImporting(false)} />;
  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size={isDescribing ? "md" : "xl"}>
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t(`pz-questionnaires:start.${isDescribing ? "describe_title" : "title"}`)}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            {isDescribing ? (
              <TextAreaField
                size="lg"
                label={t("pz-questionnaires:start.describe_label")}
                hint={t("pz-questionnaires:start.describe_hint")}
                placeholder={t("pz-questionnaires:start.describe_example")}
                rows={5}
                maxLength={4000}
                value={text}
                disabled={!!busy}
                onChange={(event) => setText(event.target.value)}
                // oxlint-disable-next-line jsx-a11y/no-autofocus -- the one thing to do here
                autoFocus
              />
            ) : (
              <Examples make={make} />
            )}
          </DialogBody>
        </DialogMain>
        <DialogActions>
          {isDescribing ? (
            <>
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-questionnaires:start.back")}
                disabled={!!busy}
                onClick={() => setText(null)}
              />
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t("pz-questionnaires:start.draft")}
                loading={busy === "describe"}
                disabled={!text.trim()}
                onClick={() => void describe(text.trim())}
              />
            </>
          ) : (
            <div className="flex flex-wrap justify-end gap-2">
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                icon={<Icon icon={UploadOutline} />}
                label={t("pz-questionnaires:import.title")}
                disabled={!!busy}
                onClick={() => setIsImporting(true)}
              />
              {data?.can_describe && (
                <Button
                  variant="secondary"
                  size="md"
                  stretch="auto"
                  icon={<Icon icon={AiStar1Outline} />}
                  label={t("pz-questionnaires:start.describe")}
                  disabled={!!busy}
                  onClick={() => setText("")}
                />
              )}
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                icon={<Icon icon={AddOutline} />}
                label={t("pz-questionnaires:start.empty")}
                loading={busy === "empty"}
                disabled={!!busy && busy !== "empty"}
                onClick={() => void startEmpty()}
              />
            </div>
          )}
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
