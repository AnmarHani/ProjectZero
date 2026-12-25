// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { format } from "date-fns";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { aiSettingsService } from "@/projectzero/services/ai-settings.service";
import type { TAiReport, TAiServer } from "@/projectzero/services/ai-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { whatItMeans } from "./test-meaning";

type TRunning = { seconds: number; position: number; hasAnswered: boolean };

type Props = {
  server: TAiServer & { model: string; first_word_seconds: number };
  lastReport: TAiReport | null;
  onReport: (report: TAiReport) => void;
};

/** Sends the AI server one short question and says in plain words how it went. */
export function ConnectionTest({ server, lastReport, onReport }: Props) {
  const { t } = useTranslation();
  const [running, setRunning] = useState<TRunning | null>(null);
  const [refusal, setRefusal] = useState("");
  const connection = useRef<AbortController>(undefined);

  // Leaving the page stops the AI server.
  useEffect(() => () => connection.current?.abort(), []);

  const isRunning = !!running;
  useEffect(() => {
    if (!isRunning) return;
    const timer = setInterval(() => setRunning((now) => now && { ...now, seconds: now.seconds + 1 }), 1000);
    return () => clearInterval(timer);
  }, [isRunning]);

  const start = async () => {
    const { signal } = (connection.current = new AbortController());
    setRefusal("");
    setRunning({ seconds: 0, position: 0, hasAnswered: false });
    try {
      for await (const { name, data } of aiSettingsService.test(server, signal)) {
        if (name === "waiting") setRunning((now) => now && { ...now, position: data.position });
        else if (name === "first_word") setRunning((now) => now && { ...now, hasAnswered: true });
        else onReport(data);
      }
    } catch (error) {
      if (!signal.aborted) setRefusal((error as Partial<TPzError>).message || t("pz-settings:try_again"));
    }
    setRunning(null);
  };

  const isAboutThis = lastReport?.address === server.address && lastReport.model === server.model;

  const progress = !running
    ? ""
    : running.position > 1
      ? t("pz-ai:ahead", { count: running.position - 1 })
      : t(running.hasAnswered ? "pz-ai-settings:test.writing" : "pz-ai-settings:test.waiting", {
          seconds: running.seconds,
        });

  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t(running ? "pz-ai:stop" : "pz-ai-settings:test.start")}
          onClick={() => (running ? connection.current?.abort() : void start())}
          disabled={!server.address || !server.model}
        />
        <p role="status" className="text-body-xs-regular text-tertiary">
          {progress || t("pz-ai-settings:test.about")}
        </p>
      </div>
      {refusal && <Banner variant="danger" placement="inline" title={refusal} />}
      {!running && !refusal && isAboutThis && <Report report={lastReport} />}
    </section>
  );
}

function Report({ report }: { report: TAiReport }) {
  const { t } = useTranslation();
  const meaning = whatItMeans(report, t);
  const { model, first_word_seconds, words_per_second, explanation, at } = report;
  const speed =
    first_word_seconds !== null &&
    words_per_second !== null &&
    t("pz-ai-settings:test.speed", { first: first_word_seconds, speed: words_per_second });
  // A server that answers is a success, also when the model is too small for everything we ask.
  const variant = !explanation ? "info" : speed ? "warning" : "danger";

  return (
    <Banner
      variant={variant}
      placement="inline"
      title={speed ? t("pz-ai-settings:test.works", { model }) : t("pz-ai-settings:test.failed")}
      description={
        <span className="flex flex-col gap-1">
          {speed && <span>{speed}</span>}
          {meaning.map((sentence) => (
            <span key={sentence}>{sentence}</span>
          ))}
          {explanation && <span>{explanation}</span>}
          <span>{t("pz-ai-settings:test.at", { time: format(new Date(at), "PP p") })}</span>
        </span>
      }
    />
  );
}
