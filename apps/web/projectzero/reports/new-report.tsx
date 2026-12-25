// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import type { ReactNode } from "react";
import { useSearchParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import useSize from "@/hooks/use-window-size";
import { DayField } from "@/projectzero/components/day-field";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { reportsService } from "@/projectzero/services/reports.service";
import type {
  TProjectReports,
  TReportKind,
  TReportSection,
  TReportStart,
} from "@/projectzero/services/reports.service";
import { ColumnPicker } from "./column-picker";
import { KindDrawing } from "./kind-drawing";
import { GROUPS, KINDS, PERIODS, periodOf, problemOf } from "./options";
import { PreviewLink, PreviewPane } from "./preview-pane";
import { SectionList } from "./section-list";
import { useDraft } from "./use-draft";
import { usePreview } from "./use-preview";
import { refreshReports } from "./use-reports";
import { WidgetPicker } from "./widget-picker";

const TITLE_LENGTH = 160;
const WORDS_LENGTH = 4000;
/** From here on, the report is drawn beside its settings. */
const WIDE = 1024;
const NO_CLIENT = "none";

type Props = { projectId: string; workspaceSlug: string; start: TReportStart; can: TProjectReports["can"] };

/** Everything a report is made with on one side, and the report as it would be on the other. */
export function NewReport({ projectId, workspaceSlug, start, can }: Props) {
  const { t, currentLocale } = useTranslation();
  const router = useAppRouter();
  const [params] = useSearchParams();
  const { data: user } = useUser();
  const [width] = useSize();
  const isWide = width >= WIDE;
  const [asked, setAsked] = useState("");
  const [isMaking, setIsMaking] = useState(false);
  const [wasTried, setWasTried] = useState(false);
  const titles = Object.fromEntries(
    KINDS.map((kind) => [kind, t(`pz-reports:kind.${kind}.title`, { project: start.project.name })])
  ) as Record<TReportKind, string>;
  const { options, change, setKind, forget } = useDraft(
    `${user?.id}:${projectId}`,
    start,
    params.get("kind") === "progress" ? "progress" : "plan",
    titles,
    currentLocale
  );
  const seesMoney = can.includes("see_money");
  const without: TReportSection[] = seesMoney ? [] : ["budget"];
  const problem = problemOf(options);
  const drawing = JSON.stringify(options);
  const preview = usePreview(projectId, options, isWide || asked === drawing);
  const words = problem && t(`pz-reports:problem.${problem}`);

  const make = async () => {
    setWasTried(true);
    if (problem) return;
    setIsMaking(true);
    try {
      await reportsService.make(projectId, options);
      forget();
      void refreshReports();
      setToast({ type: "success", title: t("pz-reports:being_made"), message: t("pz-reports:being_made_about") });
      router.push(`/${workspaceSlug}/projects/${projectId}/reports`);
    } catch (refusal) {
      setToast({
        type: "error",
        title: t("pz-reports:not_made"),
        message: (refusal as TPzError).message || t("pz-common:try_again"),
      });
      setIsMaking(false);
    }
  };

  const phases = GROUPS.filter((group) => (group === "module" || group === "cycle" ? start.phases[group] : true));
  const details: Partial<Record<TReportSection, ReactNode>> = {
    status: (
      <TextAreaField
        size="lg"
        rows={3}
        dir="auto"
        maxLength={WORDS_LENGTH}
        label={t("pz-reports:words.status")}
        placeholder={start.project.health.chosen?.reason}
        value={options.status_text}
        onChange={(event) => change({ status_text: event.target.value })}
      />
    ),
    risks: (
      <TextAreaField
        size="lg"
        rows={3}
        dir="auto"
        maxLength={WORDS_LENGTH}
        label={t("pz-reports:words.risks")}
        value={options.risks_text}
        onChange={(event) => change({ risks_text: event.target.value })}
      />
    ),
    tasks: (
      <>
        <SelectField
          size="md"
          label={t("pz-reports:group.label")}
          value={options.group}
          onValueChange={(group) => group && change({ group: group as (typeof GROUPS)[number] })}
          options={phases.map((group) => ({ value: group, label: t(`pz-reports:group.${group}`) }))}
        />
        <ColumnPicker projectId={projectId} chosen={options.columns} onChange={(columns) => change({ columns })} />
      </>
    ),
    cards: <WidgetPicker projectId={projectId} chosen={options.cards} onChange={(cards) => change({ cards })} />,
  };

  return (
    <div className="flex size-full min-h-0">
      <form
        className="flex w-full min-w-0 flex-col lg:w-108 lg:shrink-0 lg:border-e lg:border-subtle"
        onSubmit={(event) => {
          event.preventDefault();
          if (!isMaking) void make();
        }}
      >
        <div className="flex min-h-0 flex-1 flex-col gap-8 overflow-y-auto p-5">
          <KindChoice value={options.kind} onChange={setKind} />
          <Part title={t("pz-reports:part.about")}>
            <InputField
              size="lg"
              orientation="vertical"
              dir="auto"
              maxLength={TITLE_LENGTH}
              label={t("pz-reports:title_field")}
              value={options.title}
              onChange={(event) => change({ title: event.target.value })}
              error={!options.title.trim() ? t("pz-reports:problem.title") : undefined}
            />
            {start.clients.length > 0 && (
              <SelectField
                size="lg"
                label={t("pz-reports:client.label")}
                hint={t("pz-reports:client.about")}
                value={options.client ?? NO_CLIENT}
                onValueChange={(client) => change({ client: !client || client === NO_CLIENT ? null : client })}
                options={[
                  { value: NO_CLIENT, label: t("pz-reports:client.none") },
                  ...start.clients.map(({ id, name }) => ({ value: id, label: name })),
                ]}
              />
            )}
            <SelectField
              size="lg"
              label={t("pz-reports:language.label")}
              value={options.locale}
              onValueChange={(locale) => locale && change({ locale: locale as "en" | "ar" })}
              options={(["en", "ar"] as const).map((each) => ({
                value: each,
                label: t(`pz-reports:language.${each}`),
              }))}
            />
          </Part>

          <Part title={t("pz-reports:part.period")} about={t(`pz-reports:period.${options.kind}`)}>
            {options.kind === "progress" && (
              <div className="flex flex-wrap gap-2">
                {PERIODS.map((period) => {
                  const days = periodOf(period, start.today);
                  const isChosen = days.from === options.from && days.to === options.to;
                  return (
                    <Button
                      key={period}
                      variant={isChosen ? "primary" : "secondary"}
                      size="sm"
                      stretch="auto"
                      aria-pressed={isChosen}
                      label={t(`pz-reports:period.${period}`)}
                      onClick={() => change(days)}
                    />
                  );
                })}
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <DayField
                label={t("pz-reports:period.from")}
                value={options.from ?? ""}
                max={options.to ?? undefined}
                onChange={(day) => change({ from: day || null })}
              />
              <DayField
                label={t("pz-reports:period.to")}
                value={options.to ?? ""}
                min={options.from ?? undefined}
                onChange={(day) => change({ to: day || null })}
              />
            </div>
          </Part>

          <Part title={t("pz-reports:part.contents")} about={t("pz-reports:part.contents_about")}>
            <SectionList
              options={options}
              without={without}
              onChange={(sections) => change({ sections, ...(sections.includes("budget") && { money: true }) })}
              details={details}
            />
            {wasTried && problem === "sections" && (
              <p role="alert" className="text-body-xs-regular text-danger-primary">
                {t("pz-reports:problem.sections")}
              </p>
            )}
          </Part>

          <Part title={t("pz-reports:part.private")} about={t("pz-reports:part.private_about")}>
            <SwitchField
              size="md"
              switchSize="sm"
              label={t("pz-reports:private.people")}
              description={t("pz-reports:private.people_about")}
              checked={options.people}
              onCheckedChange={(people) => change({ people })}
            />
            {seesMoney && (
              <SwitchField
                size="md"
                switchSize="sm"
                label={t("pz-reports:private.money")}
                description={t("pz-reports:private.money_about")}
                checked={options.money}
                onCheckedChange={(money) =>
                  change({
                    money,
                    sections: money ? options.sections : options.sections.filter((each) => each !== "budget"),
                  })
                }
              />
            )}
            {(start.phases.estimates || options.kind === "progress") && (
              <SwitchField
                size="md"
                switchSize="sm"
                label={t("pz-reports:private.estimates")}
                description={t("pz-reports:private.estimates_about")}
                checked={options.estimates}
                onCheckedChange={(estimates) => change({ estimates })}
              />
            )}
            <p className="text-body-xs-regular text-tertiary">{t("pz-reports:private.never")}</p>
          </Part>

          <Part title={t("pz-reports:part.paper")}>
            <div className="grid grid-cols-2 gap-3">
              <SelectField
                size="lg"
                label={t("pz-dashboard-pdf:size.label")}
                value={options.size}
                onValueChange={(size) => size && change({ size: size as "A4" | "LETTER" })}
                options={["A4", "LETTER"].map((size) => ({ value: size, label: t(`pz-dashboard-pdf:size.${size}`) }))}
              />
              <SelectField
                size="lg"
                label={t("pz-dashboard-pdf:orientation.label")}
                value={options.orientation}
                onValueChange={(orientation) =>
                  orientation && change({ orientation: orientation as "portrait" | "landscape" })
                }
                options={["portrait", "landscape"].map((each) => ({
                  value: each,
                  label: t(`pz-dashboard-pdf:orientation.${each}`),
                }))}
              />
            </div>
          </Part>
        </div>
        <div className="flex shrink-0 flex-wrap items-center justify-end gap-2 border-t border-subtle bg-surface-1 px-5 py-3">
          {!isWide && (
            <PreviewLink
              url={asked === drawing ? preview.url : undefined}
              isBusy={preview.isBusy}
              onAsk={() => setAsked(drawing)}
            />
          )}
          <Button
            type="submit"
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-reports:make")}
            loading={isMaking}
          />
        </div>
      </form>
      {isWide && (
        <section aria-label={t("pz-reports:preview.title")} className="flex min-w-0 flex-1 flex-col bg-layer-1">
          <PreviewPane {...preview} problem={words} />
        </section>
      )}
    </div>
  );
}

function Part({ title, about, children }: { title: string; about?: string; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id={id} className="text-h6-medium text-primary">
          {title}
        </h2>
        {about && <p className="text-body-xs-regular text-tertiary">{about}</p>}
      </div>
      {children}
    </section>
  );
}

function KindChoice({ value, onChange }: { value: TReportKind; onChange: (kind: TReportKind) => void }) {
  const { t } = useTranslation();
  const name = useId();
  return (
    <fieldset className="grid grid-cols-2 gap-3">
      <legend className="sr-only">{t("pz-reports:kind.label")}</legend>
      {KINDS.map((kind) => (
        <label
          key={kind}
          className={cn(
            "flex cursor-pointer flex-col gap-3 rounded-lg border p-3 transition-colors has-focus-visible:ring-2 has-focus-visible:ring-accent-strong",
            value === kind ? "border-accent-strong bg-accent-subtle" : "border-subtle hover:border-strong"
          )}
        >
          <input
            type="radio"
            name={name}
            value={kind}
            checked={value === kind}
            onChange={() => onChange(kind)}
            className="sr-only"
          />
          <KindDrawing kind={kind} />
          <span className="flex flex-col gap-0.5">
            <span className="text-body-sm-semibold text-primary">{t(`pz-reports:kind.${kind}.name`)}</span>
            <span className="text-body-xs-regular text-secondary">{t(`pz-reports:kind.${kind}.about`)}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
}
