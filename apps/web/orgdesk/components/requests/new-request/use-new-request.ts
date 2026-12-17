// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { isEqual, pickBy } from "lodash-es";
import { useParams } from "react-router";
import { useFormContext } from "react-hook-form";
import useSWR from "swr";
import { v4 as uuidv4 } from "uuid";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { useUser } from "@/hooks/store/user";
import { inputId } from "@/orgdesk/components/forms/field-input";
import type { TAnswerErrors, TAnswers, TForm } from "@/orgdesk/components/forms/types";
import { firstInvalid, validateAnswers } from "@/orgdesk/components/forms/validate";
import { label } from "@/orgdesk/i18n/label";
import { approvalService } from "@/orgdesk/services/approval.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { portalService } from "@/orgdesk/services/portal.service";
import type { TPortalStep, TPortalTypeDetail, TRequestDraft } from "@/orgdesk/services/portal.service";
import { useRefreshRequests } from "../detail/use-request";
import { requestHref } from "../detail/which-item";
import { useNames } from "../route/stop";
import type { TOpening } from "./open";
import { useNewWorkWindow } from "./use-new-work";
import { useRequestTypes } from "./use-request-types";

export type TWanted = TOpening;

type TNewRequest = Omit<TPortalTypeDetail, "version" | "form" | "steps"> & {
  /** Null when the request was sent in the meantime. */
  form: TForm | null;
  /** Null when the type is no longer open. */
  steps: TPortalStep[] | null;
  draft?: TRequestDraft;
};

const load = async ({ typeId = "", requestId }: TWanted): Promise<TNewRequest> => {
  if (!requestId) return portalService.type(typeId);
  const draft = await portalService.draft(requestId);
  if (draft.sentBack) return { ...draft.type, steps: draft.sentBack.steps, form: draft.form, draft };
  const type = await portalService.type(draft.type.id).catch((error: TOdError) => {
    if (error.code === "not_found") return null;
    throw error;
  });
  return { ...draft.type, steps: null, ...type, form: draft.form, draft };
};

/** The form of a type, or a request that was begun with the form it was begun with. Every window reads that again. */
export function useRequestForm({ typeId, requestId }: TWanted, windowId: string) {
  const { data: currentUser } = useUser();
  const what = requestId ? [requestId, windowId] : typeId ? [typeId] : null;
  return useSWR<TNewRequest, TOdError>(
    currentUser && what ? ["od-new-request", currentUser.id, ...what] : null,
    () => load({ typeId, requestId }),
    // The form does not change under the hands of the person who fills it in.
    { revalidateOnFocus: false, revalidateOnReconnect: false, shouldRetryOnError: false }
  );
}

type TKept = {
  /** One for everything this window sends of one type, so that it is sent once however often it is tried. */
  key: string;
  requestId?: string;
  answers?: TAnswers;
  title?: string;
  /** What the server has of it. */
  saved?: { title: string; answers: TAnswers };
};

const isGiven = (answer: TAnswers[string]) => answer !== null && answer !== "" && answer !== false;

/** Everything between choosing a request type and sending the request. */
export function useNewRequest({ typeId, requestId: openedId, isAgain }: TWanted, onDone: () => void) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const refreshRequests = useRefreshRequests();
  const namesText = useNames();
  const { windowId, read, keep, fillIn, goToTitle, submit, run, busy, setBusy } = useNewWorkWindow();
  const { watch, setValue, trigger, clearErrors } = useFormContext<TIssue>();
  const { data: types, mutate: loadTypes } = useRequestTypes();
  const { data: request, error, mutate } = useRequestForm({ typeId, requestId: openedId }, windowId);

  const place = openedId ?? typeId ?? "";
  const [kept, setKept] = useState<TKept>(() => ({ key: uuidv4(), requestId: openedId, ...read<TKept>(place) }));
  const [errors, setErrors] = useState<TAnswerErrors>({});
  const [notice, setNotice] = useState("");

  const known = request ?? types?.flatMap((group) => group.types).find(({ id }) => id === typeId);
  const name = known ? label(known.name, currentLocale) : "";
  const title = (watch("name") ?? "").trim();
  const before = kept.saved ?? request?.draft;
  const answers = kept.answers ?? before?.answers ?? {};
  const isChanged =
    (!!title && title !== (before?.title ?? name)) ||
    !isEqual(pickBy(answers, isGiven), pickBy(before?.answers, isGiven));

  useEffect(() => {
    if (!name) return;
    // After Plane's form has set its own first values.
    const timer = setTimeout(() => {
      if (!openedId) fillIn(name);
      const own = kept.title ?? before?.title;
      if (own && (title === "" || title === name)) setValue("name", own);
      goToTitle();
    });
    return () => clearTimeout(timer);
    // Once for each type.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [name]);

  useEffect(() => {
    if (title) clearErrors("name");
    if (request) keep(place, { ...kept, title: title === name ? undefined : title });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kept, title, name, !request]);

  const change = (fieldId: string, value: TAnswers[string]) => {
    setKept((now) => ({ ...now, answers: { ...(now.answers ?? before?.answers), [fieldId]: value } }));
    setErrors(({ [fieldId]: _, ...others }) => others);
  };

  const show = (form: TForm, found: TAnswerErrors) => {
    setErrors(found);
    const first = firstInvalid(form, found);
    // The form may have changed, so the field may be drawn in this moment.
    if (first) setTimeout(() => document.getElementById(inputId(first))?.focus());
    return !first;
  };

  const save = async () => {
    const content = { title: title || name, answers };
    const { id } = kept.requestId
      ? await portalService.saveDraft(kept.requestId, content)
      : await portalService.createDraft({ type: typeId ?? "", ...content });
    setKept((now) => ({ ...now, requestId: id, saved: content }));
    return id;
  };

  const refused = async (refusal: TOdError, ifLost: string) => {
    switch (refusal.code) {
      case "invalid_answers": {
        const { title: missing, ...found } = (refusal.details.fields ?? {}) as TAnswerErrors;
        // The manager may have published another form since this one was opened.
        const form = (await mutate().catch(() => undefined))?.form ?? request?.form;
        if (form) show(form, found);
        if (missing && !(await trigger("name"))) goToTitle();
        return;
      }
      case "type_closed":
      case "not_found":
        setNotice(t(`od-new-request:${refusal.code}`));
        void loadTypes();
        return;
      default:
        setNotice(refusal.message || t(`od-new-request:${ifLost}`));
    }
  };

  const finish = (toast: Parameters<typeof setToast>[0]) => {
    void refreshRequests();
    onDone();
    setToast(toast);
  };

  const send = () =>
    run(async () => {
      if (!request?.form || !request.steps) return;
      setNotice("");
      const isComplete = show(request.form, validateAnswers(request.form, answers));
      if (!(await trigger("name"))) return goToTitle();
      if (!isComplete) return;
      setBusy("send");
      try {
        const id = await save().catch((refusal: TOdError) => {
          // It was sent, and only the answer to that was lost. The key brings the answer.
          if (refusal.code === "not_editable" && kept.requestId) return kept.requestId;
          throw refusal;
        });
        const sendIt = isAgain ? approvalService.resubmit : portalService.submit;
        const { number, next } = await sendIt(id, kept.key);
        const approvers = next.kind === "approval" ? next.waiting_for.map(({ display_name }) => display_name) : [];
        finish({
          type: "success",
          title: t(`od-new-request:${isAgain ? "sent_again" : "sent"}`, { number }),
          message:
            approvers.length > 0 ? t("od-new-request:sent_waiting", { people: namesText(approvers) }) : undefined,
          actionItems: [{ label: t("od-new-request:open"), href: requestHref(workspaceSlug, number), primary: true }],
        });
      } catch (refusal) {
        await refused(refusal as TOdError, "not_sent");
      }
    });

  const saveDraft = () =>
    run(async () => {
      setNotice("");
      setBusy("save");
      try {
        await save();
        finish({
          type: "success",
          title: t(`od-new-request:${isAgain ? "changes" : "draft"}.saved`),
          message: t(`od-new-request:${isAgain ? "changes" : "draft"}.where`),
        });
      } catch (refusal) {
        await refused(refusal as TOdError, "not_saved");
      }
    });

  useEffect(() => {
    submit.current = () => void send();
  });

  return {
    request,
    error,
    retry: () => void mutate(),
    answers,
    errors,
    change,
    notice: notice || (request && !request.steps && request.form ? t("od-new-request:type_closed") : ""),
    busy,
    isChanged,
    saveDraft: () => void saveDraft(),
  };
}
