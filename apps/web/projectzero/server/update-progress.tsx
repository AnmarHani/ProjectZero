// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CircleOutline, TickCircleOutline } from "@makeplane/propel/icons";
import { Spinner } from "@plane/blocks/spinner";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { serverService } from "@/projectzero/services/server.service";
import type { TUpdate } from "@/projectzero/services/server.service";
import { Command } from "./command";
import { followed, isOver, stepLines } from "./progress";

const EVERY = 3000;
/** The app is away while the server starts. After this long, somebody should look. */
const TOO_LONG = 15 * 60 * 1000;

type Props = { started: TUpdate; onEnd: (update: TUpdate) => unknown };

/** How an update goes, step by step, also while the server that is asked is away. */
export function UpdateProgress({ started, onEnd }: Props) {
  const { t } = useTranslation();
  const [update, setUpdate] = useState(started);
  const [silent, setSilent] = useState<{ since: number; now: number } | null>(null);
  const over = isOver(update);

  useSWR(over ? null : ["pz-server-update", started.id], serverService.update, {
    refreshInterval: EVERY,
    dedupingInterval: 0,
    onSuccess: (answer) => {
      const next = followed(update, answer);
      setSilent(null);
      setUpdate(next);
      if (isOver(next)) void onEnd(next);
    },
    onError: () => setSilent((before) => ({ since: before?.since ?? Date.now(), now: Date.now() })),
    onErrorRetry: (_error, _key, _config, revalidate, options) => {
      setTimeout(() => void revalidate(options), EVERY);
    },
  });

  if (over) return <UpdateEnd update={update} isNew />;

  const goesBack = update.step === "rollback";
  return (
    <section className="flex flex-col gap-4 rounded-lg border border-subtle bg-layer-2 p-5">
      <div role="status" className="flex flex-col gap-1">
        <h3 className="text-h6-medium text-primary">
          {t(goesBack ? "pz-server:progress.goes_back" : "pz-server:progress.title", { version: update.version })}
        </h3>
        <p className="text-body-xs-regular text-secondary">
          {silent
            ? t("pz-server:progress.away")
            : t(update.state === "waiting" ? "pz-server:progress.waiting" : "pz-server:progress.about")}
        </p>
      </div>
      {!goesBack && (
        <ol className="flex flex-col gap-2.5">
          {stepLines(update).map(({ step, state }) => (
            <li
              key={step}
              aria-current={state === "now" ? "step" : undefined}
              className={cn("flex items-center gap-2.5 text-body-xs-regular", {
                "text-tertiary": state === "later",
                "text-secondary": state === "done",
                "text-body-xs-medium text-primary": state === "now",
              })}
            >
              <span aria-hidden="true" className="grid size-4 shrink-0 place-items-center">
                {state === "now" ? (
                  <Spinner className="size-4" />
                ) : state === "done" ? (
                  <TickCircleOutline className="size-4 text-success-primary" />
                ) : (
                  <CircleOutline className="size-4" />
                )}
              </span>
              {t(`pz-server:steps.${step}`)}
              {state === "done" && <span className="sr-only">{t("pz-server:progress.step_done")}</span>}
            </li>
          ))}
        </ol>
      )}
      {silent && silent.now - silent.since > TOO_LONG && (
        <Banner
          variant="warning"
          placement="inline"
          title={t("pz-server:progress.too_long")}
          description={<Command text="./projectzero status" />}
        />
      )}
    </section>
  );
}

/** How the last update ended. A page that was open during it still runs the earlier version. */
export function UpdateEnd({ update, isNew }: { update: TUpdate; isNew: boolean }) {
  const { t } = useTranslation();
  const { state, step, version, from, message } = update;
  const says = message && t("pz-server:end.says", { message });
  if (state === "done")
    return (
      <div role="status">
        <Banner
          variant="info"
          placement="inline"
          title={t("pz-server:end.done", { version })}
          description={isNew ? t("pz-server:end.done_about") : undefined}
          actions={
            isNew && (
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                label={t("pz-server:end.reload")}
                onClick={() => window.location.reload()}
              />
            )
          }
        />
      </div>
    );
  const title =
    state === "rolled_back"
      ? t(from ? "pz-server:end.rolled_back" : "pz-server:end.rolled_back_earlier", { version, from })
      : t(step ? "pz-server:end.failed" : "pz-server:end.not_begun", { version });
  const about = state === "rolled_back" ? "rolled_back_about" : step ? "failed_about" : ("not_begun_about" as const);
  return (
    <div role="status">
      <Banner
        variant={state === "rolled_back" ? "warning" : "danger"}
        placement="inline"
        title={title}
        description={
          <span className="flex flex-col gap-1">
            <span>{t(`pz-server:end.${about}`)}</span>
            {says && <bdi>{says}</bdi>}
          </span>
        }
      />
    </div>
  );
}
