// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { ConnectionDialog } from "@/projectzero/ai/connection-dialog";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { DRAWINGS } from "@/projectzero/pictures/drawings";
import { Picture } from "@/projectzero/pictures/picture";
import { aiSettingsService } from "@/projectzero/services/ai-settings.service";
import type { TAiConnection, TAiReport } from "@/projectzero/services/ai-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";
import { StepLoader } from "../guide/step-loader";

/** The server that helps with texts and questions. Everything else works without one. */
export function AiStep({ nav }: TStepProps) {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("pz-ai-connections", () => aiSettingsService.listConnections(), {
    revalidateOnFocus: false,
  });
  const [isAdding, setIsAdding] = useState(false);

  if (error && !data) return <CouldNotLoad title={t("pz-setup:could_not_load")} retry={mutate} />;
  if (!data) return <StepLoader />;
  const [connection] = data.connections;

  const saved = async (made: TAiConnection) => {
    // The first server does everything. The settings can give each use its own.
    if (!connection) await aiSettingsService.assignAllTypes(made.id);
    setIsAdding(false);
    await mutate();
  };

  return (
    <StepFrame
      nav={nav}
      hasForms
      title={t("pz-setup:steps.ai.title")}
      about={t("pz-setup:steps.ai.about")}
      stage={<Picture label={t("pz-setup:steps.ai.picture")}>{DRAWINGS.answer()}</Picture>}
    >
      {connection ? (
        <Connected key={connection.id} connection={connection} />
      ) : (
        <div>
          <Button
            variant="secondary"
            size="lg"
            stretch="auto"
            label={t("pz-setup:steps.ai.connect")}
            onClick={() => setIsAdding(true)}
          />
        </div>
      )}
      <section className="flex flex-col gap-2 rounded-lg bg-layer-1 p-4">
        <h3 className="text-body-sm-semibold text-primary">{t("pz-setup:steps.ai.sent")}</h3>
        <ul className="flex list-disc flex-col gap-1.5 ps-5 text-body-xs-regular text-secondary">
          {["asked", "only", "own"].map((key) => (
            <li key={key}>{t(`pz-setup:steps.ai.sent_${key}`)}</li>
          ))}
        </ul>
      </section>
      {isAdding && (
        <ConnectionDialog connection={null} onSaved={(made) => void saved(made)} onClose={() => setIsAdding(false)} />
      )}
    </StepFrame>
  );
}

/** The server that was connected, with one short question to it. */
function Connected({ connection }: { connection: TAiConnection }) {
  const { t } = useTranslation();
  const [report, setReport] = useState<TAiReport | null>(connection.last_test_report);
  const [isTesting, setIsTesting] = useState(false);
  const [problem, setProblem] = useState("");
  const running = useRef<AbortController>(undefined);
  // Leaving the screen stops the AI server.
  useEffect(() => () => running.current?.abort(), []);

  const test = async () => {
    const { signal } = (running.current = new AbortController());
    setIsTesting(true);
    setProblem("");
    try {
      for await (const { name, data } of aiSettingsService.testConnection(connection.id, signal))
        if (name === "done") setReport(data);
    } catch (error) {
      if (!signal.aborted) setProblem((error as Partial<TPzError>).message || t("pz-settings:try_again"));
    }
    setIsTesting(false);
  };

  const isWorking = !!report && !report.explanation;
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-subtle p-4">
      <div className="flex items-center gap-3">
        <div className="min-w-0 flex-1">
          <p className="truncate text-body-sm-medium text-primary">{connection.name}</p>
          <p className="truncate text-caption-md-regular text-tertiary" dir="ltr">
            {connection.model}
          </p>
        </div>
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("pz-setup:steps.ai.test")}
          loading={isTesting}
          onClick={() => void test()}
        />
      </div>
      {!isTesting && (problem || report) && (
        <Banner
          role="status"
          variant={isWorking && !problem ? "info" : "danger"}
          placement="inline"
          title={problem || report?.explanation || t("pz-setup:steps.ai.works")}
        />
      )}
    </div>
  );
}
