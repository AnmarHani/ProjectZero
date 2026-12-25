// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import { FileOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { RankedBody } from "@/projectzero/dashboards/bodies/breakdown";
import { Swatch } from "@/projectzero/dashboards/bodies/parts";
import { PlotBody } from "@/projectzero/dashboards/bodies/plot";
import { BRAND, OTHER } from "@/projectzero/dashboards/colors";
// oxlint-disable-next-line import/no-unassigned-import -- a stylesheet
import "@/projectzero/styles/charts.css";
import { answerFileUrl } from "../form.service";
import { Shape } from "../shapes";
import type { TQuestionSummary, TSummary } from "../types";
import { seriesOf } from "./series";

/** Texts that are seen before one asks for the rest. */
const FEW = 5;

type Props = {
  formId: string;
  summary: TSummary;
  /** Shows the answers behind a bar. */
  onPick: (question: string, value: string) => void;
};

/** What people said, question by question. */
export function Summary({ formId, summary, onPick }: Props) {
  const { t } = useTranslation();
  const now = summary.questions.filter(({ asked }) => asked);
  const before = summary.questions.filter(({ asked }) => !asked);
  const cards = (questions: TQuestionSummary[]) => (
    <div className="grid gap-4 xl:grid-cols-2">
      {questions.map((question) => (
        <QuestionCard key={question.id} formId={formId} question={question} onPick={onPick} />
      ))}
    </div>
  );
  return (
    <div className="flex flex-col gap-4">
      {summary.score && (
        <Card title={t("pz-questionnaires:sum.score")}>
          <Big
            value={summary.score.average}
            text={t("pz-questionnaires:sum.of_points", { most: summary.score.most })}
          />
          <Columns question={{ bars: summary.score.bars, answers: summary.count }} />
        </Card>
      )}
      {cards(now)}
      {before.length > 0 && (
        <details className="group">
          <summary className="cursor-pointer rounded-md py-2 text-body-sm-medium text-secondary outline-none focus-visible:ring-2 focus-visible:ring-accent-strong">
            {t("pz-questionnaires:sum.before", { count: before.length })}
          </summary>
          <div className="pt-2">{cards(before)}</div>
        </details>
      )}
    </div>
  );
}

function Card({
  title,
  note,
  mark,
  children,
}: {
  title: string;
  note?: string;
  mark?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="flex min-w-0 flex-col gap-4 rounded-lg border border-subtle bg-surface-1 p-4 sm:p-5">
      <header className="flex items-start gap-3">
        {mark}
        <div className="min-w-0 flex-1">
          <h3 className="text-body-md-semibold [overflow-wrap:anywhere] text-primary">{title}</h3>
          {note && <p className="text-body-xs-regular text-tertiary">{note}</p>}
        </div>
      </header>
      {children}
    </section>
  );
}

const Big = ({ value, text }: { value: number | string; text: string }) => (
  <p className="flex items-baseline gap-2">
    <span className="text-h2-semibold text-primary tabular-nums">{value}</span>
    <span className="text-body-sm-regular text-secondary">{text}</span>
  </p>
);

function useWords() {
  const { t } = useTranslation();
  return {
    yes: t("pz-questionnaires:answer.yes"),
    no: t("pz-questionnaires:answer.no"),
    other: t("pz-questionnaires:answer.other"),
    answers: t("pz-questionnaires:sum.answers"),
  };
}

type TPick = { onPick?: (key: string) => void };

function Columns({ question, onPick }: { question: Pick<TQuestionSummary, "bars" | "unit" | "answers"> } & TPick) {
  const { currentLocale } = useTranslation();
  const series = seriesOf(question, useWords(), currentLocale);
  return (
    <div className="h-48">
      <PlotBody series={series} mark="column" onPick={onPick && (({ key }) => onPick(key))} />
    </div>
  );
}

function Ranked({ question, onPick }: { question: TQuestionSummary } & TPick) {
  const { currentLocale } = useTranslation();
  const series = seriesOf(question, useWords(), currentLocale, true);
  return (
    <div className="max-h-96">
      <RankedBody series={series} onPick={onPick && (({ key }) => onPick(key))} />
    </div>
  );
}

type TPart = { key: string; name: string; count: number; color: string };

/** One bar for everybody, cut into its parts. Each part has its name and number below, so no colour has to be known. */
function Split({ parts, onPick }: { parts: TPart[] } & TPick) {
  const { currentLocale } = useTranslation();
  const all = parts.reduce((sum, { count }) => sum + count, 0);
  const share = new Intl.NumberFormat(currentLocale, {
    style: "percent",
    maximumFractionDigits: 0,
    numberingSystem: "latn",
  });
  if (!all) return null;
  return (
    <div className="flex flex-col gap-3">
      <div aria-hidden className="flex h-8 gap-0.5 overflow-hidden rounded-md">
        {parts
          .filter(({ count }) => count)
          .map(({ key, count, color }) => (
            <span key={key} style={{ flexGrow: count, backgroundColor: color }} className="min-w-1 basis-0" />
          ))}
      </div>
      <ul className="flex flex-wrap gap-x-5 gap-y-1">
        {parts.map(({ key, name, count, color }) => (
          <li key={key}>
            <button
              type="button"
              disabled={!onPick || !count}
              className="flex items-center gap-2 rounded-sm text-body-sm-regular text-primary outline-none focus-visible:ring-2 focus-visible:ring-accent-strong enabled:cursor-pointer enabled:hover:underline"
              onClick={() => onPick?.(key)}
            >
              <Swatch color={color} />
              {name}
              <span className="font-medium tabular-nums">{`${count} (${share.format(count / all)})`}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function QuestionCard({
  formId,
  question,
  onPick,
}: {
  formId: string;
  question: TQuestionSummary;
  onPick: Props["onPick"];
}) {
  const { t } = useTranslation();
  const { id, type, title, answers } = question;
  return (
    <Card
      title={title || t(`pz-questionnaires:type.${type}`)}
      note={t("pz-questionnaires:list.answers", { count: answers })}
      mark={<Shape type={type} className="mt-0.5 size-5 text-accent-primary" />}
    >
      {answers ? (
        <Said formId={formId} question={question} onPick={(value) => onPick(id, value)} />
      ) : (
        <p className="text-body-sm-regular text-tertiary">{t("pz-questionnaires:sum.nothing")}</p>
      )}
    </Card>
  );
}

function Said({
  formId,
  question,
  onPick,
}: {
  formId: string;
  question: TQuestionSummary;
  onPick: (value: string) => void;
}) {
  const { t, currentLocale } = useTranslation();
  const words = useWords();
  const { type, bars = [], average, nps } = question;
  switch (type) {
    case "choice":
    case "choices":
    case "dropdown":
      return (
        <>
          <Ranked question={question} onPick={onPick} />
          {!!question.texts?.length && (
            <Texts texts={question.texts} total={question.total} title={t("pz-questionnaires:sum.others")} />
          )}
        </>
      );
    case "person":
      return <Ranked question={question} onPick={onPick} />;
    case "yes_no": {
      const count = (key: boolean) => bars.find((bar) => bar.key === key)?.count ?? 0;
      return (
        <Split
          parts={[
            { key: "true", name: words.yes, count: count(true), color: BRAND },
            { key: "false", name: words.no, count: count(false), color: OTHER },
          ]}
          onPick={onPick}
        />
      );
    }
    case "scale":
    case "stars":
      return (
        <>
          {nps ? (
            <>
              <Big value={nps.score > 0 ? `+${nps.score}` : nps.score} text={t("pz-questionnaires:sum.nps")} />
              <Split
                parts={[
                  {
                    key: "low",
                    name: t("pz-questionnaires:sum.detractors"),
                    count: nps.detractors,
                    color: "var(--chart-2)",
                  },
                  { key: "mid", name: t("pz-questionnaires:sum.passives"), count: nps.passives, color: OTHER },
                  { key: "high", name: t("pz-questionnaires:sum.promoters"), count: nps.promoters, color: BRAND },
                ]}
              />
            </>
          ) : (
            <Big value={average ?? ""} text={t("pz-questionnaires:sum.average_of", { most: question.most ?? 0 })} />
          )}
          <Columns question={question} onPick={onPick} />
        </>
      );
    case "number": {
      const number = new Intl.NumberFormat(currentLocale, { numberingSystem: "latn", maximumFractionDigits: 2 });
      const isExact = bars.every(({ from }) => from === undefined);
      return (
        <>
          <dl className="flex flex-wrap gap-x-8 gap-y-2">
            {(["average", "middle", "least", "most", "sum"] as const).map((key) => (
              <div key={key}>
                <dt className="text-body-xs-regular text-tertiary">{t(`pz-questionnaires:sum.${key}`)}</dt>
                <dd className="text-h6-semibold text-primary tabular-nums">{number.format(question[key] ?? 0)}</dd>
              </div>
            ))}
          </dl>
          <Columns question={question} onPick={isExact ? onPick : undefined} />
        </>
      );
    }
    case "date":
    case "time":
      return <Columns question={question} onPick={question.unit === "day" ? onPick : undefined} />;
    case "ranking":
      return <Ranking ranked={question.ranked ?? []} />;
    case "table":
      return <Grid rows={question.rows ?? []} columns={question.columns ?? []} />;
    case "file":
      return (
        <ul className="flex flex-col gap-1">
          {question.files?.map(({ id, name }) => (
            <li key={id}>
              <a
                href={answerFileUrl(formId, id)}
                className="flex min-h-8 items-center gap-2 rounded-md text-body-sm-regular text-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
              >
                <FileOutline aria-hidden className="size-4 shrink-0 text-tertiary" />
                <bdi className="truncate">{name}</bdi>
              </a>
            </li>
          ))}
        </ul>
      );
    default:
      return <Texts texts={question.texts ?? []} total={question.total} />;
  }
}

function Texts({ texts, total = texts.length, title }: { texts: string[]; total?: number; title?: string }) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const shown = isOpen ? texts : texts.slice(0, FEW);
  return (
    <div className="flex flex-col gap-2">
      {title && <h4 className="text-body-xs-semibold text-secondary">{title}</h4>}
      <ul className={cn("flex flex-col gap-1.5", isOpen && "vertical-scrollbar max-h-96 overflow-y-auto")}>
        {shown.map((text, at) => (
          <li
            // oxlint-disable-next-line react/no-array-index-key -- people write the same words
            key={at}
            dir="auto"
            className="rounded-md bg-layer-1 px-3 py-2 text-body-sm-regular [overflow-wrap:anywhere] whitespace-pre-line text-primary"
          >
            {text}
          </li>
        ))}
      </ul>
      {texts.length > FEW && (
        <button
          type="button"
          aria-expanded={isOpen}
          className="w-fit cursor-pointer rounded-md text-body-sm-medium text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
          onClick={() => setIsOpen((before) => !before)}
        >
          {isOpen ? t("pz-questionnaires:sum.fewer") : t("pz-questionnaires:sum.all", { count: texts.length })}
        </button>
      )}
      {isOpen && total > texts.length && (
        <p className="text-body-xs-regular text-tertiary">{t("pz-questionnaires:sum.in_table", { count: total })}</p>
      )}
    </div>
  );
}

/** The best place first, with a bar that is longer the better the place. */
function Ranking({ ranked }: { ranked: NonNullable<TQuestionSummary["ranked"]> }) {
  const { t } = useTranslation();
  return (
    <ol className="flex flex-col gap-2.5">
      {ranked.map(({ key, label, place, first }, at) => (
        <li
          key={key}
          className="grid grid-cols-[1.5rem_minmax(0,1fr)] items-center gap-x-2 gap-y-1 sm:grid-cols-[1.5rem_minmax(0,1fr)_auto]"
        >
          <span className="text-body-sm-semibold text-tertiary tabular-nums">{at + 1}</span>
          <bdi className="text-body-sm-medium [overflow-wrap:anywhere] text-primary">{label}</bdi>
          <span className="text-body-xs-regular text-secondary tabular-nums max-sm:col-start-2">
            {place === null
              ? t("pz-questionnaires:sum.nothing")
              : t("pz-questionnaires:sum.place", { place, count: first })}
          </span>
          <span aria-hidden className="col-start-2 h-2.5 sm:col-end-4">
            {place !== null && (
              <span
                className="block h-full rounded-e-sm"
                style={{ width: `${((ranked.length - place + 1) / ranked.length) * 100}%`, backgroundColor: BRAND }}
              />
            )}
          </span>
        </li>
      ))}
    </ol>
  );
}

type TGrid = { rows: NonNullable<TQuestionSummary["rows"]>; columns: NonNullable<TQuestionSummary["columns"]> };

/** Every cell with its number. The more people chose it, the darker it is. */
function Grid({ rows, columns }: TGrid) {
  const most = Math.max(1, ...rows.flatMap(({ counts }) => counts));
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-separate border-spacing-0.5 text-body-sm-regular">
        <thead>
          <tr>
            <td />
            {columns.map(({ key, label }) => (
              <th key={key} scope="col" className="min-w-16 px-2 pb-1 align-bottom text-body-xs-medium text-secondary">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ key, label, counts }) => (
            <tr key={key}>
              <th
                scope="row"
                className="font-normal min-w-28 py-1 pe-3 text-start [overflow-wrap:anywhere] text-primary"
              >
                {label}
              </th>
              {columns.map(({ key: column }, at) => (
                <td key={column} className="relative h-9 text-center text-primary tabular-nums">
                  {/* Never darker than this, so that the number stays easy to read. */}
                  <span
                    aria-hidden
                    className="absolute inset-0 rounded-sm"
                    style={{ backgroundColor: BRAND, opacity: counts[at] ? 0.08 + 0.37 * (counts[at] / most) : 0.03 }}
                  />
                  <span className="relative">{counts[at]}</span>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
