// SPDX-License-Identifier: AGPL-3.0-only

import { createContext, useContext, useEffect, useRef, useState } from "react";
import type { FormEvent, RefObject } from "react";
import { attempt } from "lodash-es";
import { flushSync } from "react-dom";
import type { UseFormReturn } from "react-hook-form";
import { v4 as uuidv4 } from "uuid";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { useIssueModal } from "@/hooks/context/use-issue-modal";
import { setToast } from "@plane/blocks/toast";
import { availableTemplate } from "@/projectzero/templates/assistant";
import { templateService } from "@/projectzero/services/template.service";
import { useUser } from "@/hooks/store/user";
import type { TTemplate } from "@/projectzero/services/template.service";
import { UNSENT } from "@/projectzero/unsent";
import { currentOpening, forgetOpening } from "./open";
import type { TOpening } from "./open";

/** What the window makes. `none`: the person has not chosen yet. */
export type TChoice = { kind: "project" | "personal" | "none" } | ({ kind: "request" } & TOpening);

type TWindow = { data?: Partial<TIssue>; isDraft?: boolean; isProjectSelectionDisabled?: boolean };

/** Not for changing or copying a work item, nor for a sub-item or one of Plane's drafts. */
export const isForSomethingNew = ({ data, isDraft, isProjectSelectionDisabled }: TWindow) =>
  !data?.id && !data?.sourceIssueId && !data?.parent_id && !isDraft && !isProjectSelectionDisabled;

type TBusy = "send" | "save" | "add";

type Props = {
  methods: UseFormReturn<TIssue>;
  titleRef: RefObject<HTMLInputElement | null>;
  /** It can also make a request or a personal task. */
  isForAll: boolean;
  hasProjects: boolean;
  onClose: () => void;
};

/**
 * What our part adds to Plane's New work item window: what is being made, and what was written for each choice, so that
 * going back to one finds it again. The title is Plane's own field.
 */
export function useNewWork({ methods, titleRef, isForAll, hasProjects, onClose }: Props) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { getValues, setValue } = methods;
  const [windowId] = useState<string>(() => uuidv4());
  const [choice, setChoice] = useState<TChoice>(() => {
    const opening = isForAll ? currentOpening() : null;
    if (opening?.typeId || opening?.requestId) return { kind: "request", ...opening };
    return { kind: !opening && (hasProjects || !isForAll) ? "project" : "none" };
  });
  const [busy, setBusy] = useState<TBusy | null>(null);
  /** A work item template in the chosen project, which makes its own work items in place of Plane's form. */
  const [template, setTemplate] = useState<TTemplate | null>(null);
  const { workItemTemplateId, setWorkItemTemplateId, setIsApplyingTemplate } = useIssueModal();
  // Consume the opening ID just once. Removing the chip must not reselect it on the next render.
  useEffect(() => {
    if (!isForAll || !workItemTemplateId || choice.kind !== "project") return;
    let active = true;
    setIsApplyingTemplate(true);
    void templateService
      .read(workItemTemplateId)
      .then((found) => {
        if (active) {
          if (availableTemplate(found) && found.payload) setTemplate(found);
          else setToast({ type: "error", title: t("pz-templates:use.not_published") });
        }
        return found;
      })
      .catch(() => {
        if (active) setToast({ type: "error", title: t("pz-templates:use.could_not_read") });
      })
      .finally(() => {
        if (active) {
          setIsApplyingTemplate(false);
          setWorkItemTemplateId(null);
        }
      });
    return () => {
      active = false;
      setIsApplyingTemplate(false);
    };
  }, [isForAll, workItemTemplateId, choice.kind, setWorkItemTemplateId, setIsApplyingTemplate, t]);
  const isRunning = useRef(false);
  const submit = useRef<() => void>(() => {});
  /** The title that the window wrote, until the person writes another. */
  const filledIn = useRef("");

  useEffect(() => forgetOpening, []);

  // What is kept outlives a reload and a session that has run out, until the person closes the window.
  const prefix = `${UNSENT}new-work:${currentUser?.id}:`;
  const close = () => {
    attempt(() =>
      Object.keys(sessionStorage)
        .filter((name) => name.startsWith(prefix))
        .forEach((name) => sessionStorage.removeItem(name))
    );
    onClose();
  };

  const fillIn = (title: string) => {
    const typed = getValues("name")?.trim();
    if (typed && typed !== filledIn.current) return;
    filledIn.current = title;
    // Drawn at once, because it is selected next.
    flushSync(() => setValue("name", title, { shouldDirty: true }));
  };

  /** After a list has closed, because it gives the focus back to its button. */
  const goToTitle = () =>
    void setTimeout(() => {
      const input = titleRef.current;
      input?.focus();
      if (input?.value && input.value === filledIn.current) input.select();
    });

  const heading = () => {
    if (choice.kind === "personal") return "pz-personal:new";
    return choice.kind === "request" && choice.isAgain ? "pz-approvals:again" : "pz-new-request:title";
  };

  return {
    windowId,
    choice,
    isProject: choice.kind === "project" && !template,
    /** Plane's title field, which a template does without: it names its own work items. */
    hasTitle: choice.kind !== "none" && !template,
    isForAll,
    hasProjects,
    heading: template ? t("pz-templates:use.title", { name: template.name.label }) : t(heading()),
    template,
    /** Removing it brings Plane's form back as it was. */
    chooseTemplate: (next: TTemplate | null) => {
      setWorkItemTemplateId(null);
      setTemplate(next);
      if (!next) goToTitle();
    },
    choose: (next: TChoice) => {
      if (next.kind !== "project") {
        setWorkItemTemplateId(null);
        setTemplate(null);
      }
      if (next.kind !== "request") fillIn("");
      setChoice(next);
      if (next.kind !== "project") goToTitle();
    },
    fillIn,
    goToTitle,
    busy,
    setBusy,
    /** One thing at a time: a second press does nothing. */
    run: async (action: () => Promise<void>) => {
      if (isRunning.current) return;
      isRunning.current = true;
      try {
        await action();
      } finally {
        isRunning.current = false;
        setBusy(null);
      }
    },
    submit,
    onSubmit: (event: FormEvent) => {
      event.preventDefault();
      submit.current();
    },
    read: <T>(name: string): Partial<T> => {
      const kept = attempt(() => JSON.parse(sessionStorage.getItem(prefix + name) ?? "{}") as Partial<T>);
      return kept instanceof Error ? {} : kept;
    },
    keep: (name: string, values: object) =>
      void attempt(() => sessionStorage.setItem(prefix + name, JSON.stringify(values))),
    close,
  };
}

export type TNewWork = ReturnType<typeof useNewWork>;

export const NewWorkContext = createContext<TNewWork | null>(null);

export const useNewWorkWindow = (): TNewWork => {
  const work = useContext(NewWorkContext);
  if (!work) throw new Error("This part belongs in Plane's New work item window");
  return work;
};
