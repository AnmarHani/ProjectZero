// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import Link from "next/link";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CircularProgress } from "@makeplane/propel/components/circular-progress";
import { TextButton } from "@makeplane/propel/components/text-button";
import { CloseCircleOutline, StickyNoteOutline, TickCircleOutline } from "@makeplane/propel/icons";
import { StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { useProjectState } from "@/hooks/store/use-project-state";
import { Sentence } from "@/orgdesk/i18n/sentence";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import { SupportLink } from "@/orgdesk/support/support-contact";
import type { TAction, THelp, TResult } from "./ask";
import type { TMessage } from "./assistant.store";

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

/** The help text, word for word. */
function HelpText({ help }: { help: THelp }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-1">
      <p className={QUIET}>{t("od-assistant:from_help")}</p>
      <div className="flex flex-col gap-1 border-s-2 border-subtle-1 ps-3">
        <p className="text-body-xs-medium">{help.title}</p>
        <p className="whitespace-pre-line">{help.body}</p>
      </div>
    </div>
  );
}

function NoHelp() {
  const { t } = useTranslation();
  const { label, target } = useBrand().support;
  if (!target) return <p>{t("od-assistant:no_help_no_contact")}</p>;
  return (
    <p>
      <Sentence id="od-assistant:no_help" parts={{ support: <SupportLink label={label} target={target} /> }} />
    </p>
  );
}

/** What will be proposed. It is confirmed in a window of its own, so nothing here can be changed. */
const Steps = observer(function Steps({ steps }: { steps: TAction[] }) {
  const { t } = useTranslation();
  const { getStateById } = useProjectState();

  const verb = ({ kind, fields, thing }: TAction) =>
    t(`od-assistant:verb.${kind === "personal.change" && fields.done ? "personal_done" : kind.replace(".", "_")}`, {
      ref: thing?.ref ?? "",
    });

  return (
    <ol
      aria-label={t("od-assistant:plan")}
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
      aria-label={t("od-assistant:results")}
      className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle"
    >
      {results.map((result) => {
        const step = steps.find(({ n }) => n === result.n);
        const isDone = result.state === "done";
        const Sign = isDone ? TickCircleOutline : CloseCircleOutline;
        return (
          <li key={result.n} className="flex gap-2 px-2.5 py-2">
            <Sign
              className={`mt-0.5 size-3.5 shrink-0 ${isDone ? "text-success-primary" : "text-danger-primary"}`}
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
                      t("od-assistant:window.open_personal")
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
  const { assistant } = useOrgdesk();
  const { t } = useTranslation();
  const { text: sentence, answer, seconds } = message;
  const { status, isStopped, kind, others, position, help, text, read, notes, plan, error } = answer;
  const isBusy = status === "waiting" || status === "arriving";
  const steps = plan?.steps ?? [];
  const page = PAGES[help?.page?.split("/")[2] ?? ""];

  const progress = () => {
    if (steps.length) return t("od-assistant:planning", { n: steps.length, seconds });
    return t(text ? "od-assistant:writing" : "od-assistant:waiting", { seconds });
  };
  const hint = () => {
    if (seconds >= 60) return t("od-assistant:go_on");
    return seconds >= 10 && status === "waiting" ? t("od-ai:slow") : "";
  };

  return (
    <div className="flex flex-col gap-2.5 text-body-xs-regular text-secondary">
      <div className="ms-9 self-end rounded-lg border border-subtle bg-layer-1 px-2.5 py-2 text-primary">
        <span className="sr-only">{t("od-assistant:you_wrote")}</span>
        <p dir="auto" className="wrap-anywhere whitespace-pre-wrap">
          {sentence}
        </p>
      </div>

      {kind && (
        <div className="flex flex-col items-start gap-0.5">
          <p className={QUIET}>{t(`od-assistant:taken.${kind}`)}</p>
          {isLast && (
            <div className="flex flex-wrap gap-x-3 gap-y-0.5">
              {others.map((other) => (
                <TextButton
                  key={other}
                  size="md"
                  variant="primary"
                  label={t(`od-assistant:instead.${other}`)}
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
          {t(`od-assistant:read.${what === "stickies" || what === "personal" ? what : "other"}`, { used, of })}
          {used < of && ` ${t("od-assistant:read_more")}`}
        </p>
      ))}

      {text && (
        <p dir="auto" className="wrap-anywhere whitespace-pre-wrap text-primary">
          {text.trim()}
        </p>
      )}
      {help && <HelpText help={help} />}
      {help === null && <NoHelp />}
      {steps.length > 0 && !message.results && <Steps steps={steps} />}
      {message.results && <Results steps={steps} results={message.results} />}
      {notes
        .filter(({ code }) => code === "dropped")
        .map(({ code, used, of }) => (
          <p key={code} className={QUIET}>
            {t("od-assistant:dropped", { count: of - used })}
          </p>
        ))}

      {isBusy && (
        <div className="flex gap-2">
          <CircularProgress indeterminate value={0} size="sm" variant="brand" aria-label={t("od-assistant:title")} />
          <div className="flex flex-col gap-0.5">
            <p className="tabular-nums">{progress()}</p>
            {status === "waiting" && position > 0 && (
              <p className={QUIET}>{t("od-ai:ahead", { count: position - 1 })}</p>
            )}
            {hint() && <p className={QUIET}>{hint()}</p>}
          </div>
        </div>
      )}

      {isStopped && <p>{t("od-assistant:stopped", { seconds, count: steps.length })}</p>}
      {status === "failed" ? (
        <Banner
          placement="inline"
          size="sm"
          variant="danger"
          description={error?.message || t("od-assistant:failed")}
          actions={
            isLast && (
              <Button
                size="sm"
                variant="secondary"
                stretch="auto"
                label={t("od-ai:again")}
                onClick={() => assistant.askAgain(kind)}
              />
            )
          }
        />
      ) : (
        error && <p>{error.message}</p>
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
              {page ? t("od-assistant:open", { page: t(page) }) : t("od-assistant:open_page")}
            </Link>
          )}
          {isLast && !text && (
            <TextButton
              size="md"
              variant="primary"
              label={t("od-assistant:write")}
              onClick={() => assistant.askAgain("help", true)}
            />
          )}
        </div>
      )}
    </div>
  );
});
