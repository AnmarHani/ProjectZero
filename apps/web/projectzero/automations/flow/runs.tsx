// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useParams } from "react-router";
import useSWR from "swr";
import useSWRInfinite from "swr/infinite";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { CloseOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { isOpen, type ClassicRun, type Outcome, type Run, type RunRow } from "../model";
import { automation } from "../service";
import { OneOf } from "./fields/pick";
import { stepOf } from "./graph";
import { OutcomeIcon } from "./run-look";
import { useSpeaker } from "./say";
import { titleOf } from "./sentence";
import { useFlowStore } from "./store";

const FILTERS: Outcome[] = ["done", "failed", "stopped", "running", "waiting", "cancelled"];
const LOOK_AGAIN = 4000;
type Page = { results: (RunRow | ClassicRun)[]; next_cursor: string | null };

const failed = (error: unknown, usual: string) =>
  setToast({ type: "error", title: (error as TPzError)?.message || usual });

const UNITS: [number, string][] = [
  [86400, "day"],
  [3600, "hour"],
  [60, "minute"],
];

/** "4 s" or "2 min": how long a run took. */
export function took(
  { started_at: from, finished_at: to }: Pick<RunRow, "started_at" | "finished_at">,
  locale: string
) {
  if (!to) return "";
  const seconds = Math.max(0, (Date.parse(to) - Date.parse(from)) / 1000);
  const [size, unit] = UNITS.find(([least]) => seconds >= least) ?? [1, "second"];
  const amount = seconds / size;
  return new Intl.NumberFormat(locale, {
    style: "unit",
    unit,
    unitDisplay: "short",
    maximumFractionDigits: amount < 10 ? 1 : 0,
    numberingSystem: "latn",
  }).format(amount);
}

/** The runs of this automation. Choosing one paints the canvas with what happened. */
export const RunsDrawer = observer(function RunsDrawer({ isPhone, close }: { isPhone: boolean; close: () => void }) {
  const { t, currentLocale } = useTranslation();
  const store = useFlowStore();
  const { data: user } = useUser();
  const [status, setStatus] = useState("");
  const { id, classic } = store.flow;
  const { data, error, isLoading, size, setSize, mutate } = useSWRInfinite(
    (page: number, before: Page | null) =>
      user && (!before || before.next_cursor)
        ? (["pz-automation-runs", user.id, currentLocale, id, status, before?.next_cursor ?? "", page] as const)
        : null,
    ([, , , , , cursor]): Promise<Page> =>
      classic
        ? automation.classicRuns(id, cursor || undefined)
        : automation.runs(id, status || undefined, cursor || undefined),
    {
      shouldRetryOnError: false,
      revalidateFirstPage: true,
      // What runs right now changes soon. Anything else comes by itself, so a slower look is enough.
      refreshInterval: (pages) => {
        const isBusy = pages?.[0]?.results.some((run) => "status" in run && run.status === "running");
        return isBusy ? LOOK_AGAIN : LOOK_AGAIN * 5;
      },
    }
  );
  // The run on the canvas is looked at more often than this list, which would still say otherwise.
  const { run } = store;
  const shown = run && `${run.id} ${run.status} ${run.steps.length > 0}`;
  useEffect(() => {
    if (shown) void mutate();
  }, [shown, mutate]);
  const rows = data?.flatMap(({ results }) => results) ?? [];
  const hasMore = !!data?.at(-1)?.next_cursor;
  const show = async (row: RunRow) => {
    try {
      store.showRun(await automation.run(row.id));
      // There is no room for the list and the steps.
      if (isPhone) close();
    } catch (problem) {
      failed(problem, t("pz-flow:runs.could_not_open"));
      void mutate();
    }
  };
  return (
    <section aria-label={t("pz-flow:runs.title")} className="flex size-full min-h-0 flex-col bg-surface-1">
      <header className="flex items-center gap-3 border-b border-subtle py-1.5 ps-4 pe-2">
        <h2 className="flex-1 text-body-sm-medium text-primary">{t("pz-flow:runs.title")}</h2>
        {!classic && (
          <div className="w-44">
            <OneOf
              label={t("pz-flow:runs.filter")}
              value={status}
              options={FILTERS.map((each) => ({ id: each, name: t(`pz-flow:outcome.${each}`) }))}
              empty={t("pz-flow:runs.all")}
              onChange={setStatus}
            />
          </div>
        )}
        <IconButton
          variant="ghost"
          size="md"
          aria-label={t("close")}
          icon={<Icon icon={CloseOutline} />}
          onClick={close}
        />
      </header>
      <div className="vertical-scrollbar relative scrollbar-sm min-h-0 flex-1 overflow-y-auto p-2">
        {error && !data ? (
          <div className="flex flex-col items-center gap-2 py-6">
            <p role="alert" className="text-body-xs-regular text-secondary">
              {t("pz-flow:runs.could_not_load")}
            </p>
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void mutate()}
            />
          </div>
        ) : isLoading ? (
          <Loader className="flex flex-col gap-2 p-2">
            <Loader.Item height="28px" />
            <Loader.Item height="28px" />
            <Loader.Item height="28px" />
          </Loader>
        ) : !rows.length ? (
          <p role="status" className="px-2 py-6 text-center text-body-xs-regular text-secondary">
            {t(status ? "pz-flow:runs.none_match" : "pz-flow:runs.none")}
          </p>
        ) : (
          <ul>
            {rows.map((row) => (
              <li key={row.id}>
                <RunLine row={row} isShown={store.run?.id === row.id} show={show} />
              </li>
            ))}
          </ul>
        )}
        {hasMore && (
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("pz-flow:runs.older")}
            loading={isLoading}
            onClick={() => void setSize(size + 1)}
          />
        )}
      </div>
    </section>
  );
});

function RunLine({ row, isShown, show }: { row: RunRow | ClassicRun; isShown: boolean; show: (row: RunRow) => void }) {
  const { t, currentLocale } = useTranslation();
  const isFlow = "status" in row;
  const outcome = isFlow ? row.status : row.outcome;
  const cells = (
    <>
      <OutcomeIcon outcome={outcome} />
      <span className="w-24 shrink-0 text-body-xs-medium text-primary max-md:w-18">
        {t(`pz-flow:outcome.${outcome}`)}
      </span>
      <span className="w-44 shrink-0 text-body-xs-regular text-secondary max-md:w-auto max-md:flex-1 max-md:text-caption-md-regular max-md:whitespace-nowrap">
        {dateAndTime(row.started_at)}
      </span>
      <span className="min-w-0 flex-1 truncate text-body-xs-regular text-secondary [unicode-bidi:isolate] max-md:hidden">
        {row.item && <bdi dir="ltr">{row.item.ref} </bdi>}
        {row.error && <bdi className="text-tertiary">{row.error.message}</bdi>}
      </span>
      {isFlow && (
        <span className="truncate text-caption-md-regular text-tertiary">
          {[t(`pz-flow:source.${row.source}`), took(row, currentLocale)]
            .filter(Boolean)
            .join(currentLocale === "ar" ? "، " : ", ")}
        </span>
      )}
    </>
  );
  const look = "flex min-h-8 w-full items-center gap-2 rounded-md px-2 py-1 text-start max-md:min-h-11";
  if (!isFlow) return <div className={look}>{cells}</div>;
  return (
    <button
      type="button"
      data-run={row.id}
      aria-pressed={isShown}
      className={cn(
        look,
        "focus-visible:outline-2 focus-visible:outline-accent-strong",
        isShown ? "bg-accent-subtle" : "hover:bg-layer-transparent-hover"
      )}
      onClick={() => show(row)}
    >
      {cells}
    </button>
  );
}

/** Above the canvas while a run is shown: how it ended, its turns, and the way back. */
export const RunBanner = observer(function RunBanner({ again }: { again: (run: RunRow) => void }) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug } = useParams();
  const store = useFlowStore();
  const { data: user } = useUser();
  const [busy, setBusy] = useState(false);
  const { run } = store;
  // What still runs is looked at again until it ends.
  useSWR(
    run && isOpen(run) && user ? ["pz-automation-run", user.id, currentLocale, run.id] : null,
    async () => {
      const now = await automation.run(run!.id);
      if (store.run?.id === now.id) store.showRun(now);
      return now;
    },
    {
      refreshInterval: run?.status === "running" || !run?.steps.length ? 1000 : LOOK_AGAIN * 2,
      shouldRetryOnError: false,
    }
  );
  if (!run) return null;
  const act = async (action: () => Promise<Run | RunRow>, done: (answer: never) => void) => {
    setBusy(true);
    try {
      done((await action()) as never);
    } catch (problem) {
      failed(problem, t("pz-common:try_again"));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-subtle bg-layer-1 px-4 py-2 text-body-xs-regular text-secondary">
      <span role="status" className="flex items-center gap-2 text-body-xs-medium text-primary">
        <OutcomeIcon outcome={run.status} />
        {t(run.source === "test" ? "pz-flow:run.of_test" : "pz-flow:run.of", {
          outcome: t(`pz-flow:outcome.${run.status}`),
          time: dateAndTime(run.started_at),
        })}
      </span>
      {run.item &&
        (run.item.ref ? (
          <Link
            href={`/${workspaceSlug}/browse/${run.item.ref}/`}
            className="rounded-sm text-accent-primary hover:underline focus-visible:outline-2 focus-visible:outline-accent-strong"
          >
            <bdi dir="ltr">{run.item.ref}</bdi>
          </Link>
        ) : null)}
      {run.error && <bdi className="wrap-anywhere text-danger-primary">{run.error.message}</bdi>}
      {run.status === "waiting" && run.due_at && (
        <span>{t("pz-flow:run.goes_on", { time: dateAndTime(run.due_at) })}</span>
      )}
      {run.preview && <span>{t("pz-flow:run.preview")}</span>}
      {run.private && <span>{t("pz-flow:data.private")}</span>}
      {!run.graph && <span>{t("pz-flow:run.no_graph")}</span>}
      <Turns />
      <span className="ms-auto flex items-center gap-1">
        {isOpen(run) && (
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("pz-flow:run.cancel")}
            disabled={busy}
            onClick={() =>
              void act(
                () => automation.cancel(run.id),
                (now: Run) => store.showRun(now)
              )
            }
          />
        )}
        {!isOpen(run) && run.author.id === user?.id && (
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("pz-flow:run.again")}
            disabled={busy}
            onClick={() => void act(() => automation.again(run.id), again)}
          />
        )}
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t(store.flow.can_edit ? "pz-flow:run.back" : "pz-flow:run.close")}
          onClick={() => store.showRun(null)}
        />
      </span>
    </div>
  );
});

/** Which turn of each "For each" the cards show. */
const Turns = observer(function Turns() {
  const { t } = useTranslation();
  const store = useFlowStore();
  const speaker = useSpeaker();
  const { run, turns, shown: graph } = store;
  const counts = new Map<string, number>();
  for (const { path } of run?.steps ?? []) {
    for (const part of path.split("/").filter(Boolean)) {
      const [loop, turn] = part.split(":");
      counts.set(loop, Math.max(counts.get(loop) ?? 0, Number(turn) + 1));
    }
  }
  return [...counts].map(([loop, count]) => {
    const step = stepOf(graph, loop);
    if (!step || count < 2) return null;
    const label = t("pz-flow:run.turn_of", { step: titleOf(step, speaker) });
    return (
      <span key={loop} className="flex items-center gap-2">
        <span>{label}</span>
        <span className="w-32">
          <OneOf
            label={label}
            value={String(turns[loop] ?? 0)}
            options={Array.from({ length: count }, (_, i) => ({
              id: String(i),
              name: t("pz-flow:run.turn", { n: i + 1, all: count }),
            }))}
            onChange={(turn) => store.set({ turns: { ...turns, [loop]: Number(turn) } })}
          />
        </span>
      </span>
    );
  });
});
