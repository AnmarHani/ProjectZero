// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import { Button } from "@makeplane/propel/components/button";
import { DialogActions, DialogBody, DialogMain } from "@makeplane/propel/components/dialog";
import { ChevronDownOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { OrgdeskFormRenderer } from "@/orgdesk/components/forms/form-renderer";
import { label } from "@/orgdesk/i18n/label";
import { OrgdeskAfterYouSend } from "./after-you-send";
import { LeaveButton } from "./leave";
import { useNewRequest } from "./use-new-request";
import type { TWanted } from "./use-new-request";
import { OrgdeskWhoCanRead } from "./who-can-read";

/** On a phone it is one line, which opens. */
function Block({ title, children }: { title: string; children: ReactNode }) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <section aria-label={title} className="max-md:border-t max-md:border-subtle">
      <h3 className="pb-1.5 text-body-xs-medium text-primary max-md:hidden">{title}</h3>
      <button
        type="button"
        aria-expanded={isOpen}
        onClick={() => setIsOpen(!isOpen)}
        className="flex h-11 w-full items-center justify-between gap-2 rounded-sm text-body-xs-medium text-primary outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset md:hidden"
      >
        {title}
        <ChevronDownOutline
          className={cn("size-3.5 shrink-0 text-tertiary transition-transform", isOpen && "rotate-180")}
          aria-hidden="true"
        />
      </button>
      <div className={cn("max-md:max-h-40 max-md:overflow-y-auto max-md:pb-3", !isOpen && "max-md:hidden")}>
        {children}
      </div>
    </section>
  );
}

type Props = TWanted & {
  /** The request was sent or kept as a draft. */
  onDone: () => void;
};

/** The questions of a request type under Plane's title, or of a draft when there is a `requestId`. */
export function OrgdeskRequestFormBody({ typeId, requestId, onDone }: Props) {
  const { t, currentLocale } = useTranslation();
  const { request, error, retry, answers, errors, change, notice, busy, isChanged, saveDraft } = useNewRequest(
    { typeId, requestId },
    onDone
  );
  const form = request?.form;

  const questions = () => {
    if (form)
      return <OrgdeskFormRenderer form={form} values={answers} errors={errors} onChange={change} disabled={!!busy} />;
    if (request) return <p>{t("od-new-request:was_sent")}</p>;
    if (!error)
      return (
        <Loader className="flex flex-col gap-5">
          {[0, 1, 2].map((row) => (
            <div key={row} className="flex flex-col gap-1.5">
              <Loader.Item width="30%" height="20px" />
              <Loader.Item height="32px" />
            </div>
          ))}
        </Loader>
      );
    if (error.code === "not_found")
      return <p>{t(`od-new-request:${requestId ? "no_such_request" : "no_such_type"}`)}</p>;
    return (
      <div role="alert" className="flex flex-col items-start gap-3">
        <p>{t("od-new-request:could_not_load")}</p>
        <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={retry} />
      </div>
    );
  };

  return (
    <>
      <DialogMain>
        <DialogBody
          render={
            <div className="vertical-scrollbar -me-1.5 scrollbar-sm text-body-xs-regular text-secondary outline-none" />
          }
        >
          {questions()}
        </DialogBody>
        {request && form && (
          <div className="vertical-scrollbar scrollbar-sm grid shrink-0 border-subtle md:max-h-48 md:grid-cols-2 md:gap-8 md:overflow-y-auto md:border-t md:pt-4">
            {request.steps && (
              <Block title={t("od-new-request:after.title")}>
                <OrgdeskAfterYouSend steps={request.steps} department={label(request.department.name, currentLocale)} />
              </Block>
            )}
            <Block title={t("od-new-request:readers.title")}>
              <OrgdeskWhoCanRead readers={request.readers} />
            </Block>
          </div>
        )}
        {notice && (
          <p role="alert" className="shrink-0 text-body-xs-regular text-danger-primary">
            {notice}
          </p>
        )}
      </DialogMain>
      <DialogActions>
        <LeaveButton isChanged={isChanged && !!form} onSaveDraft={saveDraft} />
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t(busy === "save" ? "od-new-request:draft.saving" : "od-new-request:draft.save")}
          loading={busy === "save"}
          disabled={!form || !!busy}
          onClick={saveDraft}
        />
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          type="submit"
          label={t(busy === "send" ? "od-new-request:sending" : "od-new-request:send")}
          loading={busy === "send"}
          disabled={!form || !request?.steps || !!busy}
        />
      </DialogActions>
    </>
  );
}
