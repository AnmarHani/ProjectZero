// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { LanguageScope, useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { useUser } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TRemote } from "./answer-field-remote";
import { EndScreen } from "./end-screen";
import { fitting, keep, readKept } from "./kept-answers";
import type { TProof } from "./proof";
import { publicFormService, publicPictureUrl } from "./public.service";
import type { TSent } from "./public.service";
import { FormSheet, Frame } from "./sheet";
import type { TAsked, TEnd, TLook, TPage, TValues } from "./types";

/** These change what the page shows. */
const GONE = new Set(["closed", "answered_before", "result_seen", "not_found"]);
const SAID = new Set([...GONE, "not_checked", "too_many", "no_answers", "too_much", "network"]);

/** Asks for a sum and has it worked out beside the page. */
async function proveOnce(key: string): Promise<TProof | null> {
  const asked = await publicFormService.challenge(key);
  const worker = new Worker(new URL("./proof.worker.ts", import.meta.url), { type: "module" });
  try {
    return await new Promise((resolve, reject) => {
      worker.addEventListener("message", ({ data }: MessageEvent<TProof | null>) => resolve(data));
      worker.addEventListener("error", reject);
      // oxlint-disable-next-line unicorn/require-post-message-target-origin -- a worker has no origin
      worker.postMessage(asked);
    });
  } finally {
    worker.terminate();
  }
}

/** The page behind the link of a form. */
export const PublicForm = observer(function PublicForm({ formKey }: { formKey: string }) {
  // For a visitor it holds the refusal of the server, which has no id.
  const { data: user } = useUser();
  const page = useSWR<TPage, TPzError>(
    ["pz-form-page", formKey, user?.id ?? "visitor"],
    () => publicFormService.page(formKey),
    // While somebody fills it in, nothing may change under their hands.
    {
      revalidateOnFocus: false,
      revalidateOnReconnect: false,
      revalidateIfStale: false,
      shouldRetryOnError: false,
    }
  );
  const { data, error } = page;

  return (
    <div className="h-dvh w-full overflow-hidden bg-surface-1">
      {error ? (
        <NotThere isUnknown={error.code === "not_found"} isVisitor={!user?.id} formKey={formKey} retry={page.mutate} />
      ) : !data ? (
        <Waiting />
      ) : data.state === "closed" ? (
        <Said text={data.text} />
      ) : (
        <LanguageScope language={data.state === "open" ? data.form.language : data.language}>
          <Answering key={data.state} formKey={formKey} page={data} reload={() => page.mutate()} />
        </LanguageScope>
      )}
    </div>
  );
});

type TAnswering = {
  formKey: string;
  page: Exclude<TPage, { state: "closed" }>;
  reload: () => Promise<TPage | undefined>;
};

function Answering({ formKey, page, reload }: TAnswering) {
  const { t } = useTranslation();
  const [end, setEnd] = useState<TEnd | null>(null);
  const [isChanging, setIsChanging] = useState(false);
  const [round, setRound] = useState(0);
  const title = page.state === "open" ? page.form.title : page.title;
  const language = page.state === "open" ? page.form.language : page.language;
  const before = page.state === "answered" ? page : undefined;
  // Everything there is to fill it in, or to change what one sent.
  const asked = page.state === "open" || page.form ? (page as TAsked & TLook) : undefined;

  const again = async () => {
    // What was sent just now is what one changes.
    await reload();
    setEnd(null);
    setIsChanging(true);
    setRound((count) => count + 1);
  };

  if (asked && !end && (page.state === "open" || isChanging))
    return (
      <>
        <PageHead title={title} />
        <Sheet
          key={round}
          formKey={formKey}
          asked={asked}
          mine={isChanging ? before : undefined}
          reload={reload}
          onEnd={(done) => {
            setIsChanging(false);
            setEnd(done);
          }}
        />
      </>
    );
  const mayChange = end ? end.may_change : !!asked;
  return (
    <>
      <PageHead title={title} />
      <EndScreen
        look={page}
        title={title}
        language={language}
        items={asked?.form.items ?? []}
        end={end}
        result={end ? end.result : before?.result}
        action={
          mayChange ? (
            <Button
              variant="secondary"
              size="lg"
              stretch="auto"
              label={t("pz-questionnaires:end.change")}
              onClick={() => void again()}
            />
          ) : (
            end &&
            asked &&
            !asked.once && (
              <Button
                variant="secondary"
                size="lg"
                stretch="auto"
                label={t("pz-questionnaires:end.another")}
                onClick={() => {
                  setEnd(null);
                  setRound((count) => count + 1);
                }}
              />
            )
          )
        }
      />
    </>
  );
}

type TSheet = {
  formKey: string;
  asked: TAsked & TLook;
  mine?: { mine?: TValues; files?: Record<string, string> };
  reload: () => Promise<TPage | undefined>;
  onEnd: (end: TEnd) => void;
};

function Sheet({ formKey, asked, mine, reload, onEnd }: TSheet) {
  const { t } = useTranslation();
  const isAnonymous = asked.keeps === "nothing" || asked.keeps === "that_you_answered";
  const { items } = asked.form;
  // Read once. From then on the page knows better.
  const [kept, setKept] = useState(() => (mine ? undefined : readKept(formKey, isAnonymous, items)));
  const [names, setNames] = useState<Record<string, string>>({ ...kept?.names, ...mine?.files });
  const [isNewVersion, setIsNewVersion] = useState(false);
  const [startedAt] = useState(Date.now);
  const [round, setRound] = useState(0);
  const latest = useRef<TValues>(mine?.mine ?? kept?.values ?? {});
  const known = useRef(names);
  known.current = names;

  const onChange = useCallback(
    (values: TValues) => {
      latest.current = values;
      if (!mine) keep(formKey, isAnonymous, { version: asked.version, values, names: known.current });
    },
    [formKey, isAnonymous, asked.version, mine]
  );
  const remote = useMemo<TRemote>(
    () => ({
      names,
      onName: (id, name) => setNames((before) => ({ ...before, [id]: name })),
      upload: (question, file) => publicFormService.upload(formKey, question, file),
      findPeople: (query) => publicFormService.people(query).then(({ results }) => results),
    }),
    [names, formKey]
  );

  const send = async (values: TValues, { copy, fax }: { copy: boolean; fax: string }) => {
    const { version, keeps } = asked;
    const body: TSent = { version, values, keeps, copy, seconds: Math.round((Date.now() - startedAt) / 1000) };
    if (fax) body.fax = fax;
    try {
      if (asked.needs_proof) body.proof = await proveOnce(formKey);
      const done = await (mine ? publicFormService.change : publicFormService.send)(formKey, body);
      keep(formKey, isAnonymous, null);
      onEnd(done);
      return undefined;
    } catch (caught) {
      const { code, details } = caught as TPzError;
      if (code === "invalid_answers") return { wrong: details.questions as Record<string, string> };
      if (code === "form_changed") {
        // The new questions come with every answer that still fits them.
        await reload();
        setKept(undefined);
        setIsNewVersion(true);
        setRound((count) => count + 1);
        return undefined;
      }
      if (GONE.has(code)) await reload();
      // The server answers in the language of the browser, and the page is in that of the form.
      return { message: t(`pz-questionnaires:refused.${SAID.has(code) ? code : "unknown"}`) };
    }
  };

  const note = kept ? (
    <Note
      text={t(`pz-questionnaires:page.${isAnonymous ? "kept_tab" : "kept"}`)}
      action={t("pz-questionnaires:page.start_again")}
      onAction={() => {
        keep(formKey, isAnonymous, null);
        latest.current = {};
        setNames({});
        setKept(undefined);
        setRound((count) => count + 1);
      }}
    />
  ) : isNewVersion ? (
    <Note text={t("pz-questionnaires:page.changed")} />
  ) : null;

  return (
    <FormSheet
      key={`${round}.${asked.version}`}
      asked={asked}
      pictureUrl={(picture) => publicPictureUrl(formKey, picture)}
      remote={remote}
      start={fitting(items, latest.current)}
      note={note}
      onChange={onChange}
      onSend={send}
      isChange={!!mine}
    />
  );
}

const Note = ({ text, action, onAction }: { text: string; action?: string; onAction?: () => void }) => (
  <div
    role="status"
    className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg bg-layer-1 px-4 py-3 text-body-sm-regular text-secondary"
  >
    <span>{text}</span>
    {action && <Button variant="secondary" size="sm" stretch="auto" label={action} onClick={onAction} />}
  </div>
);

function Waiting() {
  return (
    <div className="flex size-full flex-col md:flex-row">
      <div className="h-48 shrink-0 animate-pulse bg-layer-2 motion-reduce:animate-none md:h-full md:w-2/5 md:max-w-xl" />
      <Loader className="mx-auto flex w-full max-w-2xl flex-col gap-10 px-5 py-8 md:px-10 md:py-14">
        {["a", "b", "c"].map((key) => (
          <div key={key} className="flex flex-col gap-4">
            <Loader.Item height="26px" width="60%" />
            <Loader.Item height="52px" width="100%" />
          </div>
        ))}
      </Loader>
    </div>
  );
}

/** One thing to say, in the look of the organization, when there is no form to show. */
function Said({ text, children }: { text: string; children?: ReactNode }) {
  const { t, currentLocale } = useTranslation();
  return (
    <Frame look={{ color: null, tokens: null }} form={{ title: "", description: "", language: currentLocale }}>
      <PageHead title={t("pz-questionnaires:page.name")} />
      <div className="mx-auto flex min-h-full max-w-xl flex-col items-start justify-center gap-6 px-5 py-10 @2xl:px-10">
        <p role="status" className="text-h5-medium [overflow-wrap:anywhere] whitespace-pre-line">
          {text}
        </p>
        {children}
      </div>
    </Frame>
  );
}

type TNotThere = { isUnknown: boolean; isVisitor: boolean; formKey: string; retry: () => Promise<unknown> };

/** Says the same of a form that never was, that is over, and that is not for this person. */
function NotThere({ isUnknown, isVisitor, formKey, retry }: TNotThere) {
  const { t } = useTranslation();
  const router = useAppRouter();
  if (!isUnknown)
    return (
      <Said text={t("pz-questionnaires:page.not_loaded")}>
        <Button
          variant="secondary"
          size="lg"
          stretch="auto"
          label={t("pz-questionnaires:retry")}
          onClick={() => void retry()}
        />
      </Said>
    );
  return (
    <Said text={t("pz-questionnaires:page.not_there")}>
      <p className="text-body-md-regular text-secondary">
        {t(isVisitor ? "pz-questionnaires:page.not_there_visitor" : "pz-questionnaires:page.not_there_member")}
      </p>
      {isVisitor && (
        <Button
          variant="secondary"
          size="lg"
          stretch="auto"
          label={t("pz-questionnaires:page.sign_in")}
          onClick={() => router.push(`/?next_path=${encodeURIComponent(`/f/${formKey}/`)}`)}
        />
      )}
    </Said>
  );
}
