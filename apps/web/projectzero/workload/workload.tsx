// SPDX-License-Identifier: AGPL-3.0-only

import { Fragment, useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { ChevronLeftOutline, ChevronRightOutline, EditOutline } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { BRAND, OTHER } from "@/projectzero/dashboards/colors";
import { isolated } from "@/projectzero/i18n/label";
import { CellTasks } from "./cell-tasks";
import { HoursDialog } from "./hours-dialog";
import { LoadCell } from "./load-cell";
import { Missing } from "./missing";
import { MoveDialog } from "./move-dialog";
import { Pages } from "./pages";
import { PlaceFilter } from "./place-filter";
import { COLUMN, dayLabel, dropped, hoursText, periodLabel } from "./plan";
import type { TDragged } from "./task-row";
import { useMove } from "./use-move";
import { workloadService } from "./workload.service";
import type { TBy, TPerson, TTask, TWorkload } from "./workload.service";
// oxlint-disable-next-line import/no-unassigned-import -- a stylesheet
import "@/projectzero/styles/charts.css";

type TChosen = { department?: string; team?: string; project?: string };

/** The people that the reader answers for, or only themselves, and how full each day or week of theirs is. */
export const Workload = observer(function Workload({ projectId }: { projectId?: string }) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const [by, setBy] = useState<TBy>("day");
  // The first period begins today, as planned work does. The server says which day that is: it goes by the time zone of
  // the organization and not of the reader.
  const [period, setPeriod] = useState(0);
  const [page, setPage] = useState(0);
  const [chosen, setChosen] = useState<TChosen>({ project: projectId });
  const [plans, setPlans] = useState<{ task: TTask; person?: string } | null>(null);

  const place = Object.entries(chosen)
    .flatMap(([kind, id]) => (id ? [`${kind}:${id}`] : []))
    .join(",");
  const choices = useSWR(user ? ["pz-workload", user.id, "choices"] : null, workloadService.choices, {
    revalidateOnFocus: false,
  }).data;
  const { data, error, mutate } = useSWR(
    user ? ["pz-workload", user.id, "table", by, period, place, page] : null,
    () => workloadService.read({ by, period, place, page }),
    { keepPreviousData: true }
  );

  const choose = (change: TChosen) => {
    setChosen((now) => ({ ...now, ...change }));
    setPage(0);
  };

  const content = () => {
    if (error) return <CouldNotLoad title={t("pz-workload:not_loaded")} retry={() => mutate()} />;
    if (!data)
      return (
        <Loader className="flex flex-col gap-2">
          {[1, 2, 3, 4].map((row) => (
            <Loader.Item key={row} height="48px" />
          ))}
        </Loader>
      );
    if (!data.people.length)
      return <p className="py-8 text-center text-body-sm-regular text-secondary">{t("pz-workload:nobody")}</p>;
    return (
      <>
        <Table data={data} by={by} onMove={(task, person) => setPlans({ task, person })} />
        <Pages page={page} hasNext={data.next !== null} onChange={setPage} />
        <Legend hasOther={data.people.some(({ cells }) => cells.some(({ other }) => other > 0))} />
        {data.count === 1 && data.people[0].person.id === user?.id && !place.includes(",") && (
          <p className="text-body-xs-regular text-tertiary">{t("pz-workload:only_you")}</p>
        )}
      </>
    );
  };

  return (
    <div className="vertical-scrollbar scrollbar-lg flex size-full flex-col gap-4 overflow-y-auto bg-surface-1 px-page-x py-4">
      <div className="flex flex-wrap items-center gap-2">
        {/* Back and forth follow the reading direction, so the arrows turn in Arabic. */}
        <IconButton
          variant="secondary"
          size="sm"
          icon={<ChevronLeftOutline className="size-4 rtl:-scale-x-100" />}
          aria-label={t("pz-workload:earlier")}
          disabled={!period}
          onClick={() => setPeriod(period - 1)}
        />
        <IconButton
          variant="secondary"
          size="sm"
          icon={<ChevronRightOutline className="size-4 rtl:-scale-x-100" />}
          aria-label={t("pz-workload:later")}
          onClick={() => setPeriod(period + 1)}
        />
        <h1 className="text-body-sm-medium text-primary" aria-live="polite">
          {data && periodLabel(data.from, data.to, currentLocale)}
        </h1>
        {period > 0 && (
          <Button variant="ghost" size="sm" stretch="auto" label={t("common.today")} onClick={() => setPeriod(0)} />
        )}
        <div className="flex flex-wrap items-center gap-2 md:ms-auto">
          <PlaceFilter
            what="department"
            options={choices?.departments ?? []}
            value={chosen.department}
            onChange={(department) => choose({ department })}
          />
          <PlaceFilter
            what="team"
            options={choices?.teams ?? []}
            value={chosen.team}
            onChange={(team) => choose({ team })}
          />
          {!projectId && (
            <PlaceFilter
              what="project"
              options={choices?.projects ?? []}
              value={chosen.project}
              onChange={(project) => choose({ project })}
            />
          )}
          <div>
            <Tabs
              variant="contained"
              value={by}
              onValueChange={(next: TBy | null) => {
                if (!next) return;
                setBy(next);
                setPeriod(0);
              }}
            >
              <TabsList aria-label={t("pz-workload:columns")}>
                <Tab value="day" label={t("pz-workload:days")} />
                <Tab value="week" label={t("pz-workload:weeks")} />
              </TabsList>
            </Tabs>
          </div>
        </div>
      </div>
      {content()}
      {data && !error && (
        <>
          <Missing key={`estimate-${place}`} what="estimate" place={place} onPlan={(task) => setPlans({ task })} />
          <Missing key={`dates-${place}`} what="dates" place={place} onPlan={(task) => setPlans({ task })} />
        </>
      )}
      {plans && (
        <MoveDialog {...plans} people={data?.people.map(({ person }) => person) ?? []} onClose={() => setPlans(null)} />
      )}
    </div>
  );
});

type TTableProps = { data: TWorkload; by: TBy; onMove: (task: TTask, person: string) => void };

function Table({ data, by, onMove }: TTableProps) {
  const { t, currentLocale } = useTranslation();
  const { busy, move } = useMove();
  const [open, setOpen] = useState<{ person: string; date: string } | null>(null);
  const [setsHours, setSetsHours] = useState<TPerson["person"] | null>(null);
  const cells = data.people[0].cells;
  // The week that holds today is the first one.
  const isNow = (date: string) => (by === "day" ? date === data.today : date <= data.today);

  const drop = (person: string, date: string) => (dragged: TDragged) => {
    if (busy) return;
    void move(dragged.task, dropped(dragged.task, dragged, { person, date }, data.today));
  };

  return (
    <div className="horizontal-scrollbar scrollbar-sm shrink-0 overflow-x-auto rounded-md border border-subtle">
      <table className="w-full border-separate border-spacing-0">
        <caption className="sr-only">
          {t("pz-workload:caption", { period: periodLabel(data.from, data.to, currentLocale) })}
        </caption>
        <thead>
          <tr className="bg-layer-1 text-body-xs-medium text-secondary">
            <th scope="col" className="sticky start-0 z-[1] min-w-32 bg-layer-1 px-3 py-2 text-start md:min-w-52">
              {t("pz-workload:person")}
            </th>
            {cells.map(({ date }) => (
              <th
                key={date}
                scope="col"
                aria-current={isNow(date) ? "date" : undefined}
                className={cn(
                  "px-2 py-2 text-start font-medium whitespace-nowrap",
                  isNow(date) && "text-accent-primary"
                )}
              >
                {by === "day"
                  ? dayLabel(date, currentLocale, "short")
                  : t("pz-workload:week_of", { day: dayLabel(date, currentLocale) })}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.people.map((row) => {
            const { id, display_name } = row.person;
            return (
              <Fragment key={id}>
                <tr>
                  <th
                    scope="row"
                    className="font-normal sticky start-0 z-[1] max-w-32 border-t border-subtle bg-surface-1 px-3 py-1.5 text-start md:max-w-64"
                  >
                    <Who row={row} onSetHours={() => setSetsHours(row.person)} />
                  </th>
                  {row.cells.map((cell) => (
                    <LoadCell
                      key={cell.date}
                      cell={cell}
                      name={`${isolated(display_name)}, ${dayLabel(cell.date, currentLocale, "long")}`}
                      isToday={isNow(cell.date)}
                      isOpen={open?.person === id && open.date === cell.date}
                      onToggle={() =>
                        setOpen((now) =>
                          now?.person === id && now.date === cell.date ? null : { person: id, date: cell.date }
                        )
                      }
                      onDrop={drop(id, cell.date)}
                    />
                  ))}
                </tr>
                {open?.person === id && row.cells.some(({ date }) => date === open.date) && (
                  <tr>
                    <td colSpan={cells.length + 1} className="bg-layer-1 p-2">
                      <div className="sticky start-2 w-[min(48rem,calc(100vw-4rem))]">
                        <CellTasks {...open} days={COLUMN[by]} onMove={(task) => onMove(task, id)} />
                      </div>
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
      {setsHours && (
        <HoursDialog
          person={setsHours}
          today={data.today}
          minutesAWeek={data.minutes_a_week}
          onClose={() => setSetsHours(null)}
        />
      )}
    </div>
  );
}

function Who({ row, onSetHours }: { row: TPerson; onSetHours: () => void }) {
  const { t, currentLocale } = useTranslation();
  const { person, hours_per_week: hours, unestimated, undated } = row;
  return (
    <div className="flex items-start gap-1">
      <span className="flex min-w-0 flex-1 flex-col">
        <bdi className="truncate text-body-xs-medium text-primary">{person.display_name}</bdi>
        <span className="flex flex-wrap gap-x-2 text-caption-sm-regular text-tertiary">
          {hours !== null && <span>{t("pz-workload:a_week", { hours: hoursText(hours * 60, currentLocale) })}</span>}
          {unestimated > 0 && <span>{t("pz-workload:unestimated", { count: unestimated })}</span>}
          {undated > 0 && <span>{t("pz-workload:undated", { count: undated })}</span>}
        </span>
      </span>
      {row.can_set_hours && (
        <IconButton
          variant="ghost"
          size="sm"
          icon={<EditOutline className="size-3.5" />}
          aria-label={t("pz-workload:own_hours.title", { name: isolated(person.display_name) })}
          onClick={onSetHours}
        />
      )}
    </div>
  );
}

const Mark = ({ color }: { color: string }) => (
  <span aria-hidden className="size-2.5 rounded-xs" style={{ backgroundColor: color }} />
);

function Legend({ hasOther }: { hasOther: boolean }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-caption-md-regular text-tertiary">
      <span className="flex items-center gap-1.5">
        <Mark color={BRAND} />
        {t("pz-workload:legend.planned")}
      </span>
      {hasOther && (
        <span className="flex items-center gap-1.5">
          <Mark color={OTHER} />
          {t("pz-workload:legend.other")}
        </span>
      )}
      <span>{t("pz-workload:legend.how")}</span>
    </div>
  );
}
