// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import { dateAndTime, dayText } from "@/projectzero/i18n/dates";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { input } from "../flow/fields/frame";
import { OutcomeIcon } from "../flow/run-look";
import type { Question as TQuestion } from "../model";
import { automation } from "../service";

/** The questions of automations that wait for the reader's answer. */
export function useQuestions() {
  const { data: user } = useUser();
  return useSWR(user ? ["pz-automation-questions", user.id] : null, automation.questions, {
    shouldRetryOnError: false,
  });
}

/** What an automation asks the reader, with the two answers. In the inbox, and on a page of its own. */
export function Question({ id }: { id: string }) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { mutate: reload } = useSWRConfig();
  const { data, error, mutate } = useSWR(
    user ? ["pz-automation-question", user.id, id] : null,
    () => automation.question(id),
    { shouldRetryOnError: false }
  );
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<boolean | null>(null);
  const [failure, setFailure] = useState("");
  if (error && !data)
    return (error as TPzError).code === "not_found" ? (
      <NotFound />
    ) : (
      <CouldNotLoad title={t("pz-flow:question.could_not_load")} retry={mutate} />
    );
  if (!data)
    return (
      <Loader className="flex max-w-xl flex-col gap-3">
        <Loader.Item height="28px" width="60%" />
        <Loader.Item height="72px" />
      </Loader>
    );
  const answer = async (approve: boolean) => {
    setBusy(approve);
    setFailure("");
    try {
      await mutate(await automation.answer(id, approve, note.trim()), { revalidate: false });
      void reload((key) => Array.isArray(key) && key[0] === "pz-automation-questions");
    } catch (problem) {
      const { code, message } = problem as TPzError;
      setFailure(message || t("pz-common:try_again"));
      // Somebody else was faster, or the time ran out.
      if (code === "already_answered") void mutate();
    } finally {
      setBusy(null);
    }
  };
  return (
    <article className="flex w-full max-w-xl flex-col gap-5">
      <header className="flex flex-col gap-1">
        <h2 className="text-h5-medium wrap-anywhere text-primary">
          <bdi>{data.title}</bdi>
        </h2>
        <p className="text-body-xs-regular text-tertiary">
          {t("pz-flow:question.by", { name: data.by.display_name, time: dateAndTime(data.asked_at) })}
        </p>
      </header>
      {data.text && (
        <p dir="auto" className="text-body-sm-regular wrap-anywhere whitespace-pre-line text-primary">
          {data.text}
        </p>
      )}
      {data.answer || data.closed ? (
        <Answered question={data} />
      ) : (
        <>
          <p className="text-body-xs-regular text-secondary">
            {[
              data.asked > 1 && t(`pz-flow:question.need_${data.need}`, { n: data.asked }),
              data.due_at && t("pz-flow:question.until", { date: dayText(data.due_at, currentLocale) }),
            ]
              .filter(Boolean)
              .join(" ")}
          </p>
          <label className="flex flex-col gap-1.5">
            <span className="text-body-xs-medium text-primary">{t("pz-flow:question.note")}</span>
            <textarea
              dir="auto"
              rows={3}
              maxLength={2000}
              className={input}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          </label>
          {failure && (
            <p role="alert" className="text-body-xs-regular text-danger-primary">
              {failure}
            </p>
          )}
          <div className="flex gap-2">
            <Button
              variant="primary"
              size="lg"
              stretch="auto"
              label={t("pz-flow:question.approve")}
              loading={busy === true}
              disabled={busy !== null}
              onClick={() => void answer(true)}
            />
            <Button
              variant="secondary"
              size="lg"
              stretch="auto"
              label={t("pz-flow:question.reject")}
              loading={busy === false}
              disabled={busy !== null}
              onClick={() => void answer(false)}
            />
          </div>
        </>
      )}
    </article>
  );
}

function Answered({ question: { answer } }: { question: TQuestion }) {
  const { t } = useTranslation();
  if (!answer) return <p className="text-body-sm-regular text-secondary">{t("pz-flow:question.closed")}</p>;
  return (
    <div role="status" className="flex flex-col gap-1.5 rounded-lg bg-layer-1 px-4 py-3">
      <p className="flex items-center gap-2 text-body-sm-medium text-primary">
        <OutcomeIcon outcome={answer.approve ? "done" : "failed"} />
        {t(answer.approve ? "pz-flow:question.approved" : "pz-flow:question.rejected", {
          time: dateAndTime(answer.at),
        })}
      </p>
      {answer.note && (
        <bdi className="text-body-sm-regular wrap-anywhere whitespace-pre-line text-secondary">{answer.note}</bdi>
      )}
    </div>
  );
}
