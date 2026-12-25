// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TFilters, TItem } from "../types";
import { useWhoWhen } from "./single";
import { A_PAGE, useAnswers } from "./use-answers";

type Props = {
  formId: string;
  /** The questions as people see them now. */
  items: TItem[];
  isAnonymous: boolean;
  filters: TFilters;
  onClear: () => void;
  page: number;
  onPage: (page: number) => void;
  onOpen: (at: number) => void;
};

const HEAD = "sticky top-0 bg-layer-1 px-3 py-2 text-start align-bottom text-body-xs-semibold text-secondary";

/** Every answer in a line. The name opens the whole answer. */
export function AnswersTable({ formId, items, isAnonymous, filters, onClear, page, onPage, onOpen }: Props) {
  const { t } = useTranslation();
  const { who, when } = useWhoWhen();
  const { data, error, mutate } = useAnswers(formId, filters, page);
  if (error && !data) return <CouldNotLoad title={t("pz-questionnaires:one.not_loaded")} retry={() => mutate()} />;
  if (!data)
    return (
      <Loader className="flex flex-col gap-2">
        {["a", "b", "c", "d", "e", "f"].map((key) => (
          <Loader.Item key={key} height="36px" width="100%" />
        ))}
      </Loader>
    );
  if (!data.results.length)
    return (
      <EmptyStateDetailed
        align="center"
        title={t("pz-questionnaires:table.no_match")}
        actions={[{ label: t("pz-questionnaires:table.clear"), onClick: onClear }]}
      />
    );
  const questions = items.filter(({ type }) => type !== "section");
  const hasScore = data.results.some(({ score }) => score !== null);
  const pages = Math.ceil(data.count / A_PAGE);
  return (
    <div className="flex min-h-0 flex-col gap-3">
      <div className="max-h-[70vh] overflow-auto rounded-lg border border-subtle bg-surface-1">
        <table className="border-separate border-spacing-0 text-body-sm-regular text-primary">
          <thead>
            <tr>
              <th scope="col" className={cn(HEAD, "start-0 z-20 min-w-40 border-b border-subtle")}>
                {t(`pz-questionnaires:table.${isAnonymous ? "day" : "person"}`)}
              </th>
              {!isAnonymous && (
                <th scope="col" className={cn(HEAD, "z-10 min-w-40 border-b border-subtle")}>
                  {t("pz-questionnaires:table.sent")}
                </th>
              )}
              {hasScore && (
                <th scope="col" className={cn(HEAD, "z-10 border-b border-subtle")}>
                  {t("pz-questionnaires:table.score")}
                </th>
              )}
              {questions.map(({ id, title }) => (
                <th key={id} scope="col" className={cn(HEAD, "z-10 max-w-72 min-w-36 border-b border-subtle")}>
                  <span className="line-clamp-2">{title}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.results.map((answer, at) => (
              <tr key={answer.id} className="group [&>*]:border-b [&>*]:border-subtle last:[&>*]:border-b-0">
                <th scope="row" className="sticky start-0 bg-surface-1 px-3 py-2 text-start font-medium">
                  <button
                    type="button"
                    className="max-w-56 cursor-pointer truncate rounded-sm text-start text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
                    onClick={() => onOpen(page * A_PAGE + at)}
                  >
                    <bdi>{isAnonymous ? when(answer) : who(answer, false)}</bdi>
                  </button>
                </th>
                {!isAnonymous && <td className="px-3 py-2 whitespace-nowrap text-secondary">{when(answer)}</td>}
                {hasScore && <td className="px-3 py-2 tabular-nums">{answer.score}</td>}
                {questions.map(({ id }) => (
                  <td key={id} className="max-w-72 px-3 py-2">
                    <span dir="auto" className="line-clamp-2 [overflow-wrap:anywhere]">
                      {answer.values[id]?.text}
                    </span>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="flex items-center justify-end gap-2">
          <span role="status" className="text-body-sm-regular text-secondary">
            {t("pz-questionnaires:table.page", { page: page + 1, pages })}
          </span>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-questionnaires:table.previous")}
            disabled={page === 0}
            onClick={() => onPage(page - 1)}
          />
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-questionnaires:table.next")}
            disabled={page >= pages - 1}
            onClick={() => onPage(page + 1)}
          />
        </div>
      )}
    </div>
  );
}
