// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { DialogActions, DialogBody, DialogMain } from "@makeplane/propel/components/dialog";
import { Icon } from "@makeplane/propel/components/icon";
import { ChevronDownOutline, UndoOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { OrgdeskFormRenderer } from "@/orgdesk/components/forms/form-renderer";
import { dayText } from "@/orgdesk/i18n/dates";
import { isolated, label } from "@/orgdesk/i18n/label";
import type { TDecision } from "../types";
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

/** What the approver wrote, over the answers it is about. */
function SentBack({ decision: { by, at, comment } }: { decision: TDecision }) {
  const { t, currentLocale } = useTranslation();
  return (
    <div className="pb-5">
      <Banner
        placement="inline"
        size="sm"
        variant="warning"
        icon={<Icon icon={<UndoOutline className="rtl:-scale-x-100" />} />}
        title={t("od-approvals:sent_back_by", {
          name: isolated(by?.display_name ?? ""),
          date: isolated(dayText(at, currentLocale)),
        })}
        description={
          <span dir="auto" className="block whitespace-pre-wrap text-secondary">
            {comment}
          </span>
        }
      />
    </div>
  );
}

type Props = TWanted & {
  /** The request was sent or kept for later. */
  onDone: () => void;
};

/** The questions of a request type under Plane's title, or of a request that was begun when there is a `requestId`:
 * a draft, or one that was sent back. */
export function OrgdeskRequestFormBody({ onDone, ...wanted }: Props) {
  const { t, currentLocale } = useTranslation();
  const { request, error, retry, answers, errors, change, notice, busy, isChanged, saveDraft } = useNewRequest(
    wanted,
    onDone
  );
  const { requestId, isAgain } = wanted;
  const what = isAgain ? "changes" : "draft";
  const sentBack = request?.draft?.sentBack;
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
          {sentBack && <SentBack decision={sentBack.decision} />}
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
        <LeaveButton isChanged={isChanged && !!form} what={what} onSave={saveDraft} />
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t(`od-new-request:${what}.${busy === "save" ? "saving" : "save"}`)}
          loading={busy === "save"}
          disabled={!form || !!busy}
          onClick={saveDraft}
        />
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          type="submit"
          label={t(`od-new-request:${busy === "send" ? "sending" : isAgain ? "send_again" : "send"}`)}
          loading={busy === "send"}
          disabled={!form || !request?.steps || !!busy}
        />
      </DialogActions>
    </>
  );
}
