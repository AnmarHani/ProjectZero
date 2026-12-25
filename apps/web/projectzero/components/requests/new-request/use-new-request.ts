// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { isEqual, pick, pickBy } from "lodash-es";
import { useParams } from "react-router";
import { useFormContext } from "react-hook-form";
import useSWR from "swr";
import { v4 as uuidv4 } from "uuid";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { useUser } from "@/hooks/store/user";
import { inputId } from "@/projectzero/components/forms/field-input";
import type { TAnswerErrors, TAnswers, TForm } from "@/projectzero/components/forms/types";
import { firstInvalid, validateAnswers } from "@/projectzero/components/forms/validate";
import { formAfter } from "@/projectzero/components/request-types/conditions";
import { isEmptyValue } from "@/projectzero/fields/format";
import { filesOf } from "@/projectzero/fields/types";
import { chosenFile, forget, isUnsent } from "@/projectzero/fields/uploads";
import { label } from "@/projectzero/i18n/label";
import { approvalService } from "@/projectzero/services/approval.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { portalService } from "@/projectzero/services/portal.service";
import type { TPortalStep, TPortalTypeDetail, TRequestDraft } from "@/projectzero/services/portal.service";
import { requestFileService } from "@/projectzero/services/request-file.service";
import { useRefreshRequests } from "../detail/use-request";
import { requestHref } from "../detail/which-item";
import { changeFiles, filesIn, isLost } from "../files/answer-files";
import { useNames } from "../route/stop";
import type { TPerson } from "../types";
import type { TOpening } from "./open";
import { useNewWorkWindow } from "./use-new-work";
import { useRequestTypes } from "./use-request-types";

export type TWanted = TOpening;

type TNewRequest = Omit<TPortalTypeDetail, "version" | "form" | "steps" | "help_links" | "for_you" | "for_others"> & {
  for_you?: boolean;
  for_others?: boolean;
  /** Not known of a request that was sent back. */
  help_links?: TPortalTypeDetail["help_links"];
  /** Null when the request was sent in the meantime. */
  form: TForm | null;
  /** Null when the type is no longer open. */
  steps: TPortalStep[] | null;
  draft?: TRequestDraft;
};

const load = async ({ typeId = "", requestId }: TWanted, requesterId?: string): Promise<TNewRequest> => {
  if (!requestId) return portalService.type(typeId, requesterId);
  const draft = await portalService.draft(requestId);
  if (draft.sentBack) return { ...draft.type, steps: draft.sentBack.steps, form: draft.form, draft };
  const type = await portalService.type(draft.type.id, requesterId ?? draft.requester?.id).catch((error: TPzError) => {
    if (error.code === "not_found") return null;
    throw error;
  });
  return { ...draft.type, steps: null, ...type, form: (requesterId && type?.form) || draft.form, draft };
};

/** The form of a type, or a request that was begun with the form it was begun with. Every window reads that again.
 * `requesterId` is somebody else whom it is for: what is asked, and who approves, can depend on that. */
export function useRequestForm({ typeId, requestId }: TWanted, windowId: string, requesterId?: string) {
  const { data: currentUser } = useUser();
  const what = requestId ? [requestId, windowId] : typeId ? [typeId] : null;
  return useSWR<TNewRequest, TPzError>(
    currentUser && what ? ["pz-new-request", currentUser.id, ...what, requesterId ?? ""] : null,
    () => load({ typeId, requestId }, requesterId),
    // The form does not change under the hands of the person who fills it in.
    {
      revalidateOnFocus: false,
      revalidateOnReconnect: false,
      shouldRetryOnError: false,
      keepPreviousData: !!requesterId,
    }
  );
}

type TKept = {
  /** One for everything this window sends of one type, so that it is sent once however often it is tried. */
  key: string;
  requestId?: string;
  answers?: TAnswers;
  title?: string;
  /** Somebody else whom it is for. Null is the person themselves. */
  requester?: TPerson | null;
  /** What the server has of it. */
  saved?: { title: string; answers: TAnswers; requester?: string };
};

/** The file that is on its way, and its place among those that have to go. */
export type TSending = { name: string; at: number; of: number; percent: number };

const isGiven = (answer: TAnswers[string]) => !isEmptyValue(answer) && answer !== false;

/** Everything between choosing a request type and sending the request. */
export function useNewRequest({ typeId, requestId: openedId, isAgain }: TWanted, onDone: () => void) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const refreshRequests = useRefreshRequests();
  const namesText = useNames();
  const { windowId, read, keep, fillIn, goToTitle, submit, run, busy, setBusy } = useNewWorkWindow();
  const { watch, setValue, trigger, clearErrors } = useFormContext<TIssue>();
  const { data: types, mutate: loadTypes } = useRequestTypes();
  const { data: currentUser } = useUser();

  const place = openedId ?? typeId ?? "";
  const [keptBefore] = useState(() => read<TKept>(place));
  const [kept, setKept] = useState<TKept>(() => ({
    key: uuidv4(),
    requestId: openedId,
    ...keptBefore,
    answers: keptBefore.answers && changeFiles(keptBefore.answers, (file) => (isLost(file) ? null : file)),
  }));
  const {
    data: request,
    error,
    isLoading,
    mutate,
  } = useRequestForm({ typeId, requestId: openedId }, windowId, kept.requester?.id);
  const [sending, setSending] = useState<TSending | null>(null);
  const [errors, setErrors] = useState<TAnswerErrors>({});
  const [notice, setNotice] = useState(() =>
    // A reload of the page keeps the answers and not the files that were chosen for them.
    filesIn(keptBefore.answers ?? {}).some(isLost) ? t("pz-new-request:files_lost") : ""
  );

  const known = request ?? types?.flatMap((group) => group.types).find(({ id }) => id === typeId);
  const name = known ? label(known.name, currentLocale) : "";
  const title = (watch("name") ?? "").trim();
  const before = kept.saved ?? request?.draft;
  const answers = kept.answers ?? before?.answers ?? {};
  // What was written stays on the page while its question is hidden, in case the question comes back.
  const shown = request?.form ? formAfter(request.form, answers) : null;
  const given = (all: TAnswers) =>
    shown
      ? pick(
          all,
          shown.form.sections.flatMap(({ questions }) => questions.map(({ field_id }) => field_id))
        )
      : all;
  // A draft can be for somebody else already.
  const drafted = request?.draft?.requester;
  const requester = kept.requester === undefined && drafted?.id !== currentUser?.id ? drafted : kept.requester;
  // Whoever may send it only for others has to say for whom.
  const isForNobody = !!request && request.for_you === false && !requester;
  const requesterId = requester?.id ?? currentUser?.id;
  const isChanged =
    (kept.requester !== undefined && kept.requester?.id !== kept.saved?.requester && requesterId !== drafted?.id) ||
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

  /** The answers with the files that the storage has now. What was sent is not sent again after a failure. */
  const sendFiles = async (requestId: string) => {
    const fresh = Object.entries(given(answers)).flatMap(([fieldId, value]) =>
      filesOf(value)
        .filter(isUnsent)
        .map((file) => ({ fieldId, file }))
    );
    let now = answers;
    try {
      for (const [index, { fieldId, file }] of fresh.entries()) {
        const progress = { name: file.name, at: index + 1, of: fresh.length };
        setSending({ ...progress, percent: 0 });
        // One after the other, so that a slow line is not shared.
        // oxlint-disable-next-line no-await-in-loop
        const sent = await requestFileService.send(requestId, chosenFile(file)!, { field_id: fieldId }, (percent) =>
          setSending({ ...progress, percent })
        );
        now = changeFiles(now, (each) => (each.id === file.id ? sent : each));
        setKept((last) => ({ ...last, answers: now }));
        forget(file);
      }
    } finally {
      setSending(null);
    }
    return now;
  };

  const save = async () => {
    const content = { title: title || name, answers: given(answers), ...(!isAgain && { requester: requesterId }) };
    // A file is sent to a request, so that comes first.
    const id = kept.requestId ?? (await portalService.createDraft({ type: typeId ?? "", ...content })).id;
    setKept((now) => ({ ...now, requestId: id }));
    const sent = await sendFiles(id);
    const saved = { ...content, answers: given(sent) };
    if (kept.requestId || sent !== answers) await portalService.saveDraft(id, saved);
    setKept((now) => ({ ...now, saved }));
    return id;
  };

  const refused = async (refusal: TPzError, ifLost: string) => {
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
        setNotice(t(`pz-new-request:${refusal.code}`));
        void loadTypes();
        return;
      default:
        setNotice(refusal.message || t(`pz-new-request:${ifLost}`));
    }
  };

  const finish = (toast: Parameters<typeof setToast>[0]) => {
    void refreshRequests();
    onDone();
    setToast(toast);
  };

  const send = () =>
    run(async () => {
      if (!shown || !request?.steps) return;
      setNotice("");
      if (isForNobody) return setNotice(t("pz-new-request:for.missing"));
      const isComplete = show(shown.form, validateAnswers(shown.form, answers));
      if (!(await trigger("name"))) return goToTitle();
      if (!isComplete) return;
      setBusy("send");
      try {
        const id = await save().catch((refusal: TPzError) => {
          // It was sent, and only the answer to that was lost. The key brings the answer.
          if (refusal.code === "not_editable" && kept.requestId) return kept.requestId;
          throw refusal;
        });
        const sendIt = isAgain ? approvalService.resubmit : portalService.submit;
        const { number, next } = await sendIt(id, kept.key);
        const approvers = next.kind === "approval" ? next.waiting_for.map(({ display_name }) => display_name) : [];
        finish({
          type: "success",
          title: t(`pz-new-request:${isAgain ? "sent_again" : "sent"}`, { number }),
          message:
            approvers.length > 0 ? t("pz-new-request:sent_waiting", { people: namesText(approvers) }) : undefined,
          actionItems: [{ label: t("pz-new-request:open"), href: requestHref(workspaceSlug, number), primary: true }],
        });
      } catch (refusal) {
        await refused(refusal as TPzError, "not_sent");
      }
    });

  const saveDraft = () =>
    run(async () => {
      setNotice(isForNobody ? t("pz-new-request:for.missing") : "");
      if (isForNobody) return;
      setBusy("save");
      try {
        await save();
        finish({
          type: "success",
          title: t(`pz-new-request:${isAgain ? "changes" : "draft"}.saved`),
          message: t(`pz-new-request:${isAgain ? "changes" : "draft"}.where`),
        });
      } catch (refusal) {
        await refused(refusal as TPzError, "not_saved");
      }
    });

  useEffect(() => {
    submit.current = () => void send();
  });

  return {
    request,
    form: shown?.form ?? null,
    steps: request?.steps?.map((step) => ({ ...step, isSkipped: !!shown && !shown.meets(step.only_when) })) ?? null,
    error,
    retry: () => void mutate(),
    answers,
    errors,
    change,
    requester: requester ?? null,
    changeRequester: (person: TPerson | null) =>
      setKept((now) => ({ ...now, requester: person?.id === currentUser?.id ? null : person })),
    isLoading,
    notice: notice || (request && !request.steps && request.form ? t("pz-new-request:type_closed") : ""),
    busy,
    sending,
    isChanged,
    saveDraft: () => void saveDraft(),
  };
}
