// SPDX-License-Identifier: AGPL-3.0-only

import { TemplateAnswer } from "./template-answer";
import { ApprovalQueue } from "./approval-queue";
import { observer } from "mobx-react";
import Link from "next/link";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CircularProgress } from "@makeplane/propel/components/circular-progress";
import { TextButton } from "@makeplane/propel/components/text-button";
import {
  CloseCircleOutline,
  StickyNoteOutline,
  TickCircleOutline,
  WarningTriangleOutline,
} from "@makeplane/propel/icons";
import { StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { useProjectState } from "@/hooks/store/use-project-state";
import { openNewRequest } from "@/projectzero/components/requests/new-request/open";
import { Sentence } from "@/projectzero/i18n/sentence";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { SupportLink } from "@/projectzero/support/support-contact";
import type { TAction, THelp, TResult } from "./ask";
import type { TMessage } from "./assistant.store";
import { SummaryAnswer } from "./summary-answer";
import { FindAnswer } from "./find-answer";

const QUIET = "text-caption-md-regular text-tertiary";

/** The names of the pages that help texts lead to, by the first part of their address after the organization. */
const PAGES: Record<string, string> = {
  analytics: "sidebar.analytics",
  drafts: "sidebar.drafts",
  notifications: "sidebar.inbox",
  profile: "sidebar.your_work",
  projects: "sidebar.projects",
  settings: "settings",
  stickies: "sidebar.stickies",
};

/** The help text, word for word, as a card that opens the whole article beside the page. */
const HelpText = observer(function HelpText({ help }: { help: THelp }) {
  const { t } = useTranslation();
  const { help: panel } = useProjectZero();
  const { key, title, body } = help;
  return (
    <div className="flex flex-col gap-1">
      <p className={QUIET}>{t("pz-assistant:from_help")}</p>
      <div className="flex flex-col items-start gap-1.5 rounded-lg border border-subtle bg-layer-1 p-3">
        <p className="text-body-xs-medium text-primary">{title}</p>
        <p className="whitespace-pre-line">{body}</p>
        <TextButton
          size="md"
          variant="primary"
          label={t(key ? "pz-help:open_article" : "pz-help:contact")}
          onClick={() => panel.open(key ? { article: key } : "contact")}
        />
      </div>
    </div>
  );
});

function NoHelp() {
  const { t } = useTranslation();
  const { label, target } = useBrand().support;
  if (!target) return <p>{t("pz-assistant:no_help_no_contact")}</p>;
  return (
    <p>
      <Sentence id="pz-assistant:no_help" parts={{ support: <SupportLink label={label} target={target} /> }} />
    </p>
  );
}

/** What will be proposed. It is confirmed in a window of its own, so nothing here can be changed. */
const Steps = observer(function Steps({ steps }: { steps: TAction[] }) {
  const { t } = useTranslation();
  const { getStateById } = useProjectState();

  const verb = ({ kind, fields, thing }: TAction) =>
    t(`pz-assistant:verb.${kind === "personal.change" && fields.done ? "personal_done" : kind.replace(".", "_")}`, {
      ref: thing?.ref ?? "",
    });

  return (
    <ol
      aria-label={t("pz-assistant:plan")}
      className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle"
    >
      {steps.map((step) => {
        const state = getStateById(step.fields.state_id as string | undefined);
        return (
          <li key={step.n} className="flex gap-2 px-2.5 py-2">
            <span className={`${QUIET} min-w-4 text-center tabular-nums`}>{step.n}</span>
            <div className="min-w-0 flex-1">
              <p className="flex items-center justify-between gap-2">
                <span className={QUIET}>{verb(step)}</span>
                {state && (
                  <span className="flex min-w-0 items-center gap-1.5 rounded-md border border-subtle px-1.5 py-0.5 text-caption-md-regular text-secondary">
                    <StateGroupIcon stateGroup={state.group} color={state.color} className="size-3" />
                    <span className="truncate">{state.name}</span>
                  </span>
                )}
              </p>
              <p dir="auto" className="wrap-anywhere text-primary">
                {String(step.fields.title ?? step.fields.text ?? step.thing?.title ?? "")}
              </p>
              {step.thing?.step && (
                <p className={QUIET} dir="auto">
                  {step.thing.step}
                </p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
});

/** What a Confirm did, each with its link. It stays in the conversation. */
function Results({ steps, results }: { steps: TAction[]; results: TResult[] }) {
  const { t } = useTranslation();
  return (
    <ol
      aria-label={t("pz-assistant:results")}
      className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle"
    >
      {results.map((result) => {
        const step = steps.find(({ n }) => n === result.n);
        const isDone = result.state === "done";
        const pending = result.state === "unconfirmed";
        const Sign = isDone ? TickCircleOutline : pending ? WarningTriangleOutline : CloseCircleOutline;
        return (
          <li key={result.n} className="flex gap-2 px-2.5 py-2">
            <Sign
              className={`mt-0.5 size-3.5 shrink-0 ${isDone ? "text-success-primary" : pending ? "text-secondary" : "text-danger-primary"}`}
              aria-hidden="true"
            />
            <div className="flex min-w-0 flex-1 flex-col gap-0.5">
              <p dir="auto" className="wrap-anywhere text-primary">
                {String(step?.fields.title ?? step?.thing?.title ?? "")}
              </p>
              <p className="flex flex-wrap items-center gap-x-3">
                <span className={QUIET}>{result.message}</span>
                {result.thing && (
                  <Link
                    href={result.thing.link}
                    className="text-caption-md-medium text-link-primary hover:text-link-primary-hover"
                  >
                    {result.thing.ref ? (
                      <bdi dir="ltr">{result.thing.ref}</bdi>
                    ) : (
                      t("pz-assistant:window.open_personal")
                    )}
                  </Link>
                )}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

/** One sentence of the person and the answer. All of it is plain text, and each link is one that we built. */
export const AssistantMessage = observer(function AssistantMessage({
  message,
  isLast,
}: {
  message: TMessage;
  isLast: boolean;
}) {
  const { assistant } = useProjectZero();
  const { t } = useTranslation();
  const { text: sentence, answer, seconds } = message;
  const { status, isStopped, kind, others, position, help, text, read, notes, plan, error } = answer;
  const isBusy = status === "waiting" || status === "arriving";
  const steps = plan?.steps ?? [];
  const page = PAGES[help?.page?.split("/")[2] ?? ""];

  const progress = () => {
    if (steps.length) return t("pz-assistant:planning", { n: steps.length, seconds });
    return t(text ? "pz-assistant:writing" : "pz-assistant:waiting", { seconds });
  };
  const hint = () => {
    if (seconds >= 60) return t("pz-assistant:go_on");
    return seconds >= 10 && status === "waiting" ? t("pz-ai:slow") : "";
  };

  return (
    <div className="flex flex-col gap-2.5 text-body-xs-regular text-secondary">
      <div className="ms-9 self-end rounded-lg border border-subtle bg-layer-1 px-2.5 py-2 text-primary">
        <span className="sr-only">{t("pz-assistant:you_wrote")}</span>
        <p dir="auto" className="wrap-anywhere whitespace-pre-wrap">
          {sentence}
        </p>
      </div>

      {answer.clarify && (
        <p className="text-body-sm-medium text-primary">{t(`pz-assistant:clarify.${answer.clarify.reason}`)}</p>
      )}
      {answer.approvals && <ApprovalQueue queue={answer.approvals} active={isLast && !isBusy} />}
      {answer.template && isLast && !isBusy && (
        <TemplateAnswer
          action={answer.template.action}
          name={answer.template.name}
          projectId={answer.template.project_id}
          title={answer.template.title}
          values={answer.template.values}
        />
      )}
      {kind && !answer.clarify && !answer.approvals && !answer.template && plan?.target.kind !== "approvals" && (
        <div className="flex flex-col items-start gap-0.5">
          <p className={QUIET}>{t(`pz-assistant:taken.${kind}`)}</p>
          {isLast && (
            <div className="flex flex-wrap gap-x-3 gap-y-0.5">
              {others.map((other) => (
                <TextButton
                  key={other}
                  size="md"
                  variant="primary"
                  label={t(`pz-assistant:instead.${other}`)}
                  onClick={() => assistant.askAgain(other)}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {read.map(({ what, used, of }) => (
        <p key={what} className={`${QUIET} flex gap-1.5`}>
          {what === "stickies" && <StickyNoteOutline className="mt-px size-3.5 shrink-0" aria-hidden="true" />}
          {t(`pz-assistant:read.${what === "stickies" || what === "personal" ? what : "other"}`, { used, of })}
          {used < of && ` ${t("pz-assistant:read_more")}`}
        </p>
      ))}

      {kind !== "summary" && notes.some(({ code }) => code === "lines_cut") && (
        <p className={QUIET}>{t("pz-assistant:summary.lines_cut")}</p>
      )}
      {text && kind === "summary" && (
        <SummaryAnswer
          answer={answer}
          onReview={isLast && !isBusy && !message.results ? assistant.review : undefined}
        />
      )}
      {text && kind !== "summary" && (
        <p dir="auto" className="wrap-anywhere whitespace-pre-wrap text-primary">
          {text.trim()}
        </p>
      )}
      {answer.filter && <FindAnswer filter={answer.filter} messageId={message.id} />}
      {help && <HelpText help={help} />}
      {help === null && <NoHelp />}
      {kind !== "summary" && steps.length > 0 && !message.results && <Steps steps={steps} />}
      {message.results && <Results steps={steps} results={message.results} />}
      {plan?.target.kind === "request" &&
        message.results?.some((r) => r.n === 1 && r.state === "done") &&
        !message.results.some((r) => r.n === 2) && <p className={QUIET}>{t("pz-assistant:request.stays")}</p>}
      {notes
        .filter(({ code }) => code === "dropped")
        .map(({ code, used, of }) => (
          <p key={code} className={QUIET}>
            {t("pz-assistant:dropped", { count: of - used })}
          </p>
        ))}

      {isBusy && (
        <div className="flex gap-2">
          <CircularProgress indeterminate value={0} size="sm" variant="brand" aria-label={t("pz-assistant:title")} />
          <div className="flex flex-col gap-0.5">
            <p className="tabular-nums">{progress()}</p>
            {status === "waiting" && position > 0 && (
              <p className={QUIET}>{t("pz-ai:ahead", { count: position - 1 })}</p>
            )}
            {hint() && <p className={QUIET}>{hint()}</p>}
          </div>
        </div>
      )}

      {isStopped && <p>{t("pz-assistant:stopped", { seconds, count: steps.length })}</p>}
      {status === "failed" ? (
        <Banner
          placement="inline"
          size="sm"
          variant="danger"
          description={error?.message || t("pz-assistant:failed")}
          actions={
            isLast && (
              <Button
                size="sm"
                variant="secondary"
                stretch="auto"
                label={t("pz-ai:again")}
                onClick={() => assistant.askAgain(kind)}
              />
            )
          }
        />
      ) : (
        error && <p>{error.code === "not_a_filter" ? t("pz-assistant:find.not_a_filter") : error.message}</p>
      )}
      {error?.code === "request_type_no_match" && isLast && (
        <Button
          size="md"
          stretch="auto"
          variant="secondary"
          label={t("pz-new-request:choose")}
          onClick={() => {
            assistant.close();
            openNewRequest();
          }}
        />
      )}
      {help && !isBusy && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          {help.page && (
            <Link
              href={help.page}
              // On a phone the panel covers the page that opens.
              onClick={() => matchMedia("(max-width: 767px)").matches && assistant.close()}
              className="text-body-xs-medium text-link-primary hover:text-link-primary-hover"
            >
              {page ? t("pz-assistant:open", { page: t(page) }) : t("pz-assistant:open_page")}
            </Link>
          )}
          {isLast && !text && (
            <TextButton
              size="md"
              variant="primary"
              label={t("pz-assistant:write")}
              onClick={() => assistant.askAgain("help", true)}
            />
          )}
        </div>
      )}
    </div>
  );
});
