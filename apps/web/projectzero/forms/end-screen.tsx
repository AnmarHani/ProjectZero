// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { CloseOutline, LinkOutline, TickOutline } from "@makeplane/propel/icons";
import type { TLanguage } from "@plane/i18n";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { isGiven } from "./rules";
import { Frame, Shapes } from "./sheet";
import type { TEnd, TItem, TLook, TResult, TValue } from "./types";

type Props = {
  look: TLook;
  title: string;
  language: TLanguage;
  items: TItem[];
  /** Null when somebody comes back who has answered before. */
  end: TEnd | null;
  result?: TResult;
  action?: ReactNode;
};

/** The name of the place, or null while somebody still writes the address in the editor. */
const placeOf = (address: string) => {
  try {
    return new URL(address).hostname;
  } catch {
    return null;
  }
};

/** The last thing one sees. The shapes are full, and hop once. */
export function EndScreen({ look, title, language, items, end, result, action }: Props) {
  const { t } = useTranslation();
  const shapes = items.length > 0 && <Shapes items={items} values={{}} isDone />;
  return (
    <Frame look={look} form={{ title, description: "", language }} aside={shapes} strip={shapes}>
      <div className="mx-auto flex min-h-full w-full max-w-2xl flex-col justify-center gap-8 px-5 py-10 @2xl:px-10">
        <div role="status" className="flex flex-col gap-3">
          <h2 className="text-h2-semibold text-balance [overflow-wrap:anywhere] whitespace-pre-line">
            {end?.text || t(end ? "pz-questionnaires:end.thanks" : "pz-questionnaires:end.before")}
          </h2>
          {end?.copied && <p className="text-body-md-regular text-secondary">{t("pz-questionnaires:end.copied")}</p>}
        </div>
        {result && <Result result={result} />}
        {(end?.url || action) && (
          <div className="flex flex-wrap items-center gap-3 [&_button]:h-12 [&_button]:px-5 [&_button]:text-body-md-medium">
            {end?.url && (
              <a
                href={placeOf(end.url) === null ? undefined : end.url}
                rel="noopener noreferrer nofollow"
                className="flex min-h-12 items-center gap-2 rounded-md bg-accent-primary px-5 text-body-md-medium text-on-color outline-none hover:bg-accent-primary-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-offset-2"
              >
                <LinkOutline aria-hidden className="size-4 shrink-0" />
                {t("pz-questionnaires:end.go_to", { place: placeOf(end.url) ?? end.url })}
              </a>
            )}
            {action}
          </div>
        )}
      </div>
    </Frame>
  );
}

const labelIn = (item: TItem, id: string) => item.options?.find((one) => one.id === id)?.label ?? id;

function Result({ result }: { result: TResult }) {
  const { t } = useTranslation();
  const said = (item: TItem, value: TValue | TItem["right"] | undefined): string => {
    if (!isGiven(value as TValue | undefined)) return t("pz-questionnaires:end.no_answer");
    if (typeof value === "boolean") return t(value ? "pz-questionnaires:answer.yes" : "pz-questionnaires:answer.no");
    const all = (Array.isArray(value) ? value : [value]) as (string | number | { other: string })[];
    return all
      .map((one) => (typeof one === "object" ? one.other : labelIn(item, String(one))))
      .join(t("pz-questionnaires:comma"));
  };
  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-col gap-2">
        <p className="text-h4-semibold">
          {t("pz-questionnaires:end.score", { score: result.score, most: result.most })}
        </p>
        <span aria-hidden className="block h-2.5 overflow-hidden rounded-full bg-layer-3">
          <span
            className="block h-full rounded-full bg-accent-primary"
            style={{ width: `${(result.score / Math.max(1, result.most)) * 100}%` }}
          />
        </span>
      </div>
      <ul className="flex flex-col divide-y divide-subtle">
        {result.items.map((item) => {
          const { right, answer } = result.questions[item.id];
          const Mark = right ? TickOutline : CloseOutline;
          return (
            <li key={item.id} className="flex items-start gap-3 py-3">
              <span
                className={cn(
                  "mt-0.5 grid size-6 shrink-0 place-items-center rounded-full",
                  right ? "bg-success-subtle text-success-primary" : "bg-danger-subtle text-danger-primary"
                )}
              >
                <Mark aria-hidden className="size-4" />
              </span>
              <div className="flex min-w-0 flex-col gap-0.5 [overflow-wrap:anywhere]">
                <span className="text-body-md-medium">{item.title}</span>
                <span className="text-body-sm-regular text-secondary">
                  {t(right ? "pz-questionnaires:end.right" : "pz-questionnaires:end.wrong", {
                    answer: said(item, result.values[item.id]),
                  })}
                </span>
                {!right && (
                  <span className="text-body-sm-regular text-secondary">
                    {t("pz-questionnaires:end.would_be", { answer: said(item, answer) })}
                  </span>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
