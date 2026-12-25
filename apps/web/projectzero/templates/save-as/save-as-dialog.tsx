// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useRef } from "react";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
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
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { NameFields } from "@/projectzero/components/name-fields";
import { isolated } from "@/projectzero/i18n/label";
import type { TSaveSource } from "../save-as.store";
import { lines } from "./lines";
import { useSaveAs } from "./use-save-as";

function Summary({ heading, rows }: { heading: string; rows: string[] }) {
  if (!rows.length) return null;
  return (
    <section className="flex flex-col gap-1">
      <h3 className="text-body-sm-medium text-primary">{heading}</h3>
      <ul aria-label={heading} className="list-disc space-y-1 ps-5 text-body-sm-regular text-secondary">
        {rows.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
    </section>
  );
}

/** The name stays editable while the server checks which parts of the source this person can copy. */
export function SaveAsDialog({ source, onClose }: { source: TSaveSource; onClose: () => void }) {
  const { t } = useTranslation();
  const form = useRef<HTMLFormElement>(null);
  const close = () => {
    onClose();
    if (source.returnTo) requestAnimationFrame(() => source.returnTo?.focus({ preventScroll: true }));
  };
  const state = useSaveAs(source, close);
  const focus = {
    initialFocus: () =>
      form.current?.querySelector<HTMLInputElement>(state.names.ar ? 'input[dir="rtl"]' : 'input[dir="ltr"]') ?? true,
  };
  const summary = state.preview && lines(source.kind, state.preview, t);
  return (
    <Dialog open onOpenChange={(open) => !open && !state.busy && close()}>
      <DialogContent size="md" {...focus}>
        <form
          ref={form}
          className="contents"
          onSubmit={(event) => {
            event.preventDefault();
            event.stopPropagation();
            void state.save();
          }}
        >
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>
                  <span className="break-words">
                    {t("pz-templates:save.title", { name: isolated(source.title.trim()) })}
                  </span>
                </DialogTitle>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <fieldset disabled={state.busy} className="flex min-w-0 flex-col gap-4 pb-2">
                <div className="flex flex-col gap-3">
                  <NameFields value={state.names} onChange={state.setNames} />
                </div>
                {state.error ? (
                  <div className="flex flex-col items-start gap-2">
                    <p role="alert" className="text-body-sm-regular text-danger-primary">
                      {state.error}
                    </p>
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      stretch="auto"
                      label={t("common.retry")}
                      onClick={() => void state.retry()}
                    />
                  </div>
                ) : summary ? (
                  <div className="flex flex-col gap-3" aria-live="polite">
                    <Summary heading={t("pz-templates:save.copied_heading")} rows={summary.copied} />
                    <Summary heading={t("pz-templates:save.not_copied_heading")} rows={summary.omitted} />
                  </div>
                ) : (
                  <div role="status">
                    <span className="sr-only">{t("pz-templates:save.reading")}</span>
                    <Loader className="flex flex-col gap-3">
                      <Loader.Item height="56px" />
                      <Loader.Item height="56px" />
                    </Loader>
                  </div>
                )}
                {state.people > 0 && (
                  <div className="-ms-2">
                    <CheckboxField
                      size="lg"
                      label={t("pz-templates:save.people", { count: state.people })}
                      description={t("pz-templates:save.people_text")}
                      checked={state.asVariables}
                      onCheckedChange={(checked) => state.setAsVariables(!!checked)}
                    />
                  </div>
                )}
                {state.failure && (
                  <p role="alert" className="text-body-sm-regular text-danger-primary">
                    {state.failure}
                  </p>
                )}
              </fieldset>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <p className="me-auto text-body-xs-regular text-tertiary">{t("pz-templates:save.private")}</p>
            <Button
              type="button"
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("cancel")}
              disabled={state.busy}
              onClick={close}
            />
            <Button
              type="submit"
              variant="primary"
              size="md"
              stretch="auto"
              label={t(state.busy ? "pz-templates:save.saving" : "pz-templates:save.submit")}
              loading={state.busy}
              disabled={!state.ready}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
