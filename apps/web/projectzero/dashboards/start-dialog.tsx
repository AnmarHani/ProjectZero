// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { Icon } from "@makeplane/propel/components/icon";
import { AddOutline, AiStar1Outline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { label } from "@/projectzero/i18n/label";
import { useAiDraft } from "./ai-draft-button";
import { Drawing } from "./library-card";
import type { TDashboardRow, TQuestionGroup } from "./types";
import { useMakeDashboard } from "./use-dashboard-actions";
import { useDashboards } from "./use-dashboards";

const GROUPS: TQuestionGroup[] = ["my_work", "projects", "team", "requests", "time_and_money"];

/** A group is as wide as it has questions, so that small ones stand beside each other. */
const WIDE: Record<number, string> = { 1: "md:col-span-1", 2: "md:col-span-2", 3: "md:col-span-3" };

type Props = { workspaceSlug: string; onDescribe: () => void; onClose: () => void };

/** A new dashboard starts from a question. Its answer is a ready-made board, which then belongs to the person. */
export function StartDialog({ workspaceSlug, onDescribe, onClose }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data, error, mutate } = useDashboards("ready-made");
  const { isOn: canDescribe } = useAiDraft();
  const { copy, startEmpty, busy } = useMakeDashboard(workspaceSlug);
  const rows = data?.results ?? [];
  const groups = [
    ...GROUPS.map((id) => ({ id, rows: rows.filter(({ group }) => group === id) })),
    { id: null, rows: rows.filter(({ group }) => !group) },
  ].filter((group) => group.rows.length);
  const untitled = t("pz-dashboards:start.untitled");

  const tile = (row: TDashboardRow) => {
    const name = label(row.name, currentLocale);
    return (
      <button
        key={row.id}
        type="button"
        disabled={!!busy}
        aria-busy={busy === row.id}
        onClick={() => void copy(row)}
        className={cn(
          "flex min-w-0 cursor-pointer flex-col overflow-hidden rounded-lg border border-subtle bg-surface-1 text-start transition-colors outline-none",
          "hover:border-accent-strong focus-visible:ring-2 focus-visible:ring-accent-strong disabled:cursor-default",
          busy && busy !== row.id && "opacity-50"
        )}
      >
        <Drawing cards={row.drawing} className="border-b border-subtle p-2" />
        <span className="flex flex-col gap-0.5 p-3">
          <span className="text-body-sm-medium text-primary">{row.question || name}</span>
          {row.question && (
            <span className="text-body-xs-regular text-tertiary">
              {busy === row.id ? t("pz-dashboards:start.making") : name}
            </span>
          )}
        </span>
      </button>
    );
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="xl">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-dashboards:start.title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="grid grid-cols-2 gap-x-3 gap-y-5 md:grid-cols-4">
              {error && !data && (
                <div className="col-span-full">
                  <CouldNotLoad title={t("pz-dashboards:start.could_not_load")} retry={() => mutate()} />
                </div>
              )}
              {!data &&
                !error &&
                Array.from({ length: 8 }, (_, index) => (
                  <div
                    // oxlint-disable-next-line react/no-array-index-key -- frames without data
                    key={index}
                    className="aspect-square animate-pulse rounded-lg bg-layer-3 motion-reduce:animate-none"
                  />
                ))}
              {groups.map((group) => (
                <section
                  key={group.id ?? "other"}
                  className={cn(
                    "col-span-2 grid grid-cols-subgrid grid-rows-[auto_1fr] gap-y-2",
                    WIDE[group.rows.length] ?? "md:col-span-4"
                  )}
                >
                  {group.id && (
                    <h3 className="col-span-full text-body-xs-semibold text-secondary">
                      {t(`pz-dashboards:start.groups.${group.id}`)}
                    </h3>
                  )}
                  {group.rows.map(tile)}
                </section>
              ))}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          {canDescribe && (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              icon={<Icon icon={AiStar1Outline} />}
              label={t("pz-dashboards:ai.describe")}
              disabled={!!busy}
              onClick={onDescribe}
            />
          )}
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            icon={<Icon icon={AddOutline} />}
            label={t("pz-dashboards:start.empty")}
            loading={busy === "empty"}
            disabled={!!busy && busy !== "empty"}
            onClick={() =>
              void startEmpty(currentLocale === "ar" ? { en: "", ar: untitled } : { en: untitled, ar: "" })
            }
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
