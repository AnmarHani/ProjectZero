// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  ChevronLeftOutline,
  ChevronRightOutline,
  CloseOutline,
  DeleteOutline,
  TickOutline,
} from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { dateAndTime, dayAndYear } from "@/projectzero/i18n/dates";
import { answerFileUrl } from "../form.service";
import type { TAnswer, TFilters, TItem } from "../types";
import { A_PAGE, useAnswer, useAnswers } from "./use-answers";

type Props = {
  formId: string;
  filters: TFilters;
  /** The place in the list, from 0. */
  at: number;
  onMove: (at: number) => void;
  canDelete: boolean;
  onDelete: (answer: TAnswer) => void;
};

/** Who and when, as far as it is known. */
export function useWhoWhen() {
  const { t } = useTranslation();
  return {
    who: ({ person }: Pick<TAnswer, "person">, isAnonymous: boolean) =>
      person?.display_name ?? t(`pz-questionnaires:one.${isAnonymous ? "anonymous" : "visitor"}`),
    // Of an anonymous answer the day is all there is.
    when: ({ sent_at, day }: Pick<TAnswer, "sent_at" | "day">) => (sent_at ? dateAndTime(sent_at) : dayAndYear(day)),
  };
}

/** One answer after the other, each read like a page. The arrow keys turn it. */
export function Single({ formId, filters, at, onMove, canDelete, onDelete }: Props) {
  const { t } = useTranslation();
  const { who, when } = useWhoWhen();
  const list = useAnswers(formId, filters, Math.floor(at / A_PAGE));
  const row = list.data?.results[at % A_PAGE];
  const { data, error, mutate } = useAnswer(formId, row?.id);
  const count = list.data?.count ?? 0;

  useEffect(() => {
    const turn = (event: KeyboardEvent) => {
      if ((event.target as HTMLElement).closest("input, textarea, select, [role=menu], [role=dialog], [role=tab]"))
        return;
      const isBack = event.key === (document.dir === "rtl" ? "ArrowRight" : "ArrowLeft");
      const isOn = event.key === (document.dir === "rtl" ? "ArrowLeft" : "ArrowRight");
      if (isBack && at > 0) onMove(at - 1);
      if (isOn && at < count - 1) onMove(at + 1);
    };
    window.addEventListener("keydown", turn);
    return () => window.removeEventListener("keydown", turn);
  }, [at, count, onMove]);

  if ((list.error && !list.data) || (error && !data))
    return (
      <CouldNotLoad
        title={t("pz-questionnaires:one.not_loaded")}
        retry={() => Promise.all([list.mutate(), mutate()])}
      />
    );
  if (!data || !row)
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="40px" width="100%" />
        <Loader.Item height="320px" width="100%" />
      </Loader>
    );
  return (
    <article className="mx-auto flex w-full max-w-3xl flex-col rounded-lg border border-subtle bg-surface-1">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-subtle px-4 py-3 sm:px-6">
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-body-md-semibold text-primary">
            <bdi>{who(data, !data.sent_at)}</bdi>
          </h3>
          <p className="text-body-xs-regular text-secondary">
            {when(data)}
            {data.changed_at && `${t("pz-questionnaires:comma")}${t("pz-questionnaires:one.changed")}`}
          </p>
        </div>
        {data.score !== null && (
          <span className="rounded-full bg-accent-subtle px-3 py-1 text-body-sm-semibold text-accent-primary">
            {t("pz-questionnaires:one.score", { score: data.score, most: data.out_of ?? 0 })}
          </span>
        )}
        <div className="flex items-center gap-1">
          <IconButton
            variant="ghost"
            size="md"
            disabled={at === 0}
            aria-label={t("pz-questionnaires:one.previous")}
            icon={
              <span className="pz-mirror-inline">
                <Icon icon={ChevronLeftOutline} />
              </span>
            }
            onClick={() => onMove(at - 1)}
          />
          <span role="status" className="min-w-16 text-center text-body-sm-regular text-secondary tabular-nums">
            {t("pz-questionnaires:one.place", { at: at + 1, count })}
          </span>
          <IconButton
            variant="ghost"
            size="md"
            disabled={at >= count - 1}
            aria-label={t("pz-questionnaires:one.next")}
            icon={
              <span className="pz-mirror-inline">
                <Icon icon={ChevronRightOutline} />
              </span>
            }
            onClick={() => onMove(at + 1)}
          />
          {canDelete && (
            <IconButton
              variant="ghost"
              size="md"
              aria-label={t("pz-questionnaires:one.delete")}
              icon={<Icon icon={DeleteOutline} />}
              onClick={() => onDelete(data)}
            />
          )}
        </div>
      </header>
      <dl className="flex flex-col divide-y divide-subtle px-4 sm:px-6">
        {data.items.map((item) =>
          item.type === "section" ? (
            <div key={item.id} className="py-4">
              <dt className="text-h6-semibold text-primary">{item.title}</dt>
            </div>
          ) : (
            <Given key={item.id} formId={formId} item={item} answer={data} />
          )
        )}
      </dl>
    </article>
  );
}

function Given({ formId, item, answer }: { formId: string; item: TItem; answer: TAnswer }) {
  const { t } = useTranslation();
  const given = answer.values[item.id];
  const right = answer.right?.[item.id];
  const files = item.type === "file" && Array.isArray(given?.value) ? (given.value as string[]) : [];
  return (
    <div className="flex flex-col gap-1 py-4">
      <dt className="text-body-sm-regular [overflow-wrap:anywhere] text-secondary">{item.title}</dt>
      <dd className="flex items-start gap-2 text-body-md-medium text-primary">
        {right !== undefined && (
          <span
            role="img"
            aria-label={t(`pz-questionnaires:one.${right ? "right" : "wrong"}`)}
            className={cn(
              "mt-0.5 grid size-5 shrink-0 place-items-center rounded-full",
              right ? "bg-success-subtle text-success-primary" : "bg-danger-subtle text-danger-primary"
            )}
          >
            {right ? <TickOutline className="size-3.5" /> : <CloseOutline className="size-3.5" />}
          </span>
        )}
        {files.length ? (
          <span className="flex flex-col gap-1">
            {files.map((id) => (
              <a key={id} href={answerFileUrl(formId, id)} className="text-accent-primary underline">
                <bdi>{answer.files.find((file) => file.id === id)?.name}</bdi>
              </a>
            ))}
          </span>
        ) : given ? (
          <span dir="auto" className="min-w-0 [overflow-wrap:anywhere] whitespace-pre-line">
            {given.text}
          </span>
        ) : (
          <span className="font-normal text-placeholder">{t("pz-questionnaires:end.no_answer")}</span>
        )}
      </dd>
    </div>
  );
}
