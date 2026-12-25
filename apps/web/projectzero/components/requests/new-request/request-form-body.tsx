// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo, useState } from "react";
import type { ReactNode } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { DialogActions, DialogBody, DialogMain } from "@makeplane/propel/components/dialog";
import { Icon } from "@makeplane/propel/components/icon";
import { ChevronDownOutline, UndoOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { ProjectZeroFormRenderer } from "@/projectzero/components/forms/form-renderer";
import { FormFiles, NO_LIMITS } from "@/projectzero/fields/uploads";
import { dayText } from "@/projectzero/i18n/dates";
import { isolated, label } from "@/projectzero/i18n/label";
import { ProjectZeroPersonPicker } from "@/projectzero/people/manager-select";
import { filesIn } from "../files/answer-files";
import { ProjectZeroWhoCanRead } from "../readers/who-can-read";
import type { TDecision } from "../types";
import { ProjectZeroAfterYouSend } from "./after-you-send";
import { ProjectZeroHelpLinks } from "./help-links";
import { LeaveButton } from "./leave";
import { useNewRequest } from "./use-new-request";
import type { TSending, TWanted } from "./use-new-request";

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
        title={t("pz-approvals:sent_back_by", {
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

function SendingFile({ name, at, of, percent }: TSending) {
  const { t } = useTranslation();
  return (
    <p className="flex shrink-0 justify-between gap-3 text-body-xs-regular text-secondary">
      <span role="status">{t("pz-new-request:sending_file", { name: isolated(name), at, of })}</span>
      <span aria-hidden="true">{percent}%</span>
    </p>
  );
}

type Props = TWanted & {
  /** The request was sent or kept for later. */
  onDone: () => void;
};

/** The questions of a request type under Plane's title, or of a request that was begun when there is a `requestId`:
 * a draft, or one that was sent back. */
export function ProjectZeroRequestFormBody({ onDone, ...wanted }: Props) {
  const { t, currentLocale } = useTranslation();
  const { request, form, steps, error, retry, answers, errors, change, notice, ...sendingIt } = useNewRequest(
    wanted,
    onDone
  );
  const { busy, sending, isChanged, saveDraft, requester, changeRequester, isLoading } = sendingIt;
  const { requestId, isAgain } = wanted;
  const what = isAgain ? "changes" : "draft";
  const sentBack = request?.draft?.sentBack;
  const limits = request?.file_limits ?? NO_LIMITS;
  const count = filesIn(answers).length;
  const files = useMemo(() => ({ limits, count }), [limits, count]);

  const questions = () => {
    if (form)
      return (
        <>
          <ProjectZeroHelpLinks links={request?.help_links ?? []} />
          {request?.for_others && !isAgain && (
            <div className="pb-5">
              <ProjectZeroPersonPicker
                label={t("pz-new-request:for.label")}
                value={requester}
                onChange={changeRequester}
                hint={t(`pz-new-request:for.${request.for_you ? "hint" : "hint_only_others"}`)}
                disabled={!!busy}
              />
            </div>
          )}
          <FormFiles.Provider value={files}>
            <ProjectZeroFormRenderer form={form} values={answers} errors={errors} onChange={change} disabled={!!busy} />
          </FormFiles.Provider>
        </>
      );
    if (request) return <p>{t("pz-new-request:was_sent")}</p>;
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
      return <p>{t(`pz-new-request:${requestId ? "no_such_request" : "no_such_type"}`)}</p>;
    return (
      <div role="alert" className="flex flex-col items-start gap-3">
        <p>{t("pz-new-request:could_not_load")}</p>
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
            {steps && (
              <Block title={t("pz-new-request:after.title")}>
                <ProjectZeroAfterYouSend steps={steps} department={label(request.department.name, currentLocale)} />
              </Block>
            )}
            <Block title={t("pz-new-request:readers.title")}>
              <ProjectZeroWhoCanRead readers={request.readers} isSent={!!isAgain} />
            </Block>
          </div>
        )}
        {sending && <SendingFile {...sending} />}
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
          label={t(`pz-new-request:${what}.${busy === "save" ? "saving" : "save"}`)}
          loading={busy === "save"}
          disabled={!form || !!busy}
          onClick={saveDraft}
        />
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          type="submit"
          label={t(`pz-new-request:${busy === "send" ? "sending" : isAgain ? "send_again" : "send"}`)}
          loading={busy === "send"}
          disabled={!form || !request?.steps || !!busy || isLoading}
        />
      </DialogActions>
    </>
  );
}
