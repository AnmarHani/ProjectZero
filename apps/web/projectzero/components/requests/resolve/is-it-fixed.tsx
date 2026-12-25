// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { resolveService } from "@/projectzero/services/resolve.service";
import { ratingMode } from "./rating";
import { RequestRating } from "./request-rating";
import { RequestBarFrame } from "../detail/bar-frame";
import { useRequestCommand } from "../detail/use-request";
import { useRowCommand } from "../list/use-row-command";
import type { TRequestDetail } from "../types";

type TAnswer = "confirm" | "reopen";

/** Sends the answer, and says what became of the request, because it can leave the list with it. */
function useAnswer(id: string, command: ReturnType<typeof useRequestCommand>) {
  const { t } = useTranslation();
  const [running, setRunning] = useState<TAnswer | null>(null);

  const send = async (answer: TAnswer) => {
    if (running) return;
    setRunning(answer);
    await command(async () => {
      const { pz } = await resolveService[answer](id);
      const [resolver] = pz.waiting_for;
      const whoHasIt = resolver
        ? t("pz-to-resolve:fixed.with", { name: resolver.display_name })
        : t("pz-to-resolve:fixed.with_nobody", { department: pz.department.label });
      setToast({
        type: "success",
        title: t(`pz-to-resolve:fixed.done.${answer}`, { number: pz.number }),
        message: answer === "reopen" ? whoHasIt : undefined,
      });
    });
    setRunning(null);
  };

  return { running, send };
}

/** The two answers in the row of a resolved request. */
export function IsItFixedInRow({ id, number }: { id: string; number: string }) {
  const { t } = useTranslation();
  const { running, send } = useAnswer(id, useRowCommand(number));
  // On a phone there is no room beside the title: they get a line of their own.
  return (
    <div className="flex gap-2 max-md:ps-page-x max-md:pb-2.5">
      {(["confirm", "reopen"] as const).map((answer) => (
        <Button
          key={answer}
          size="sm"
          variant={answer === "confirm" ? "primary" : "secondary"}
          stretch="auto"
          label={t(`pz-to-resolve:fixed.${answer}`)}
          aria-label={t(`pz-to-resolve:fixed.${answer}_one`, { number })}
          loading={running === answer}
          onClick={() => void send(answer)}
        />
      ))}
    </div>
  );
}

/** At the bottom edge of a resolved request, for whoever asked for it. */
export function IsItFixedBar({ request }: { request: TRequestDetail }) {
  const { id, pz } = request;
  const { t } = useTranslation();
  const { running, send } = useAnswer(id, useRequestCommand());
  const answers = (["reopen", "confirm"] as const).filter((answer) => pz.actions.includes(answer));
  const showRating = ratingMode(pz) !== "hidden";
  if (!answers.length && !showRating) return null;
  return (
    <RequestBarFrame label={t(answers.length ? "pz-to-resolve:fixed.title" : "pz-requests:rating.title")}>
      <div className="vertical-scrollbar flex max-h-[50dvh] flex-col gap-3 overflow-y-auto">
        {answers.length > 0 && (
          <div className="flex flex-wrap items-center justify-end gap-x-6 gap-y-3">
            <div className="min-w-0 flex-1 basis-60">
              <p className="text-body-xs-semibold text-primary">{t("pz-to-resolve:fixed.title")}</p>
              <p className="text-caption-md-regular text-tertiary">{t("pz-to-resolve:fixed.by_itself")}</p>
            </div>
            <div className="flex max-w-full flex-wrap justify-end gap-2 *:max-w-full max-md:[--control-height-lg:2.75rem] @max-md:w-full @max-md:*:flex-auto">
              {answers.map((answer) => (
                <Button
                  key={answer}
                  size="lg"
                  variant={answer === "confirm" ? "primary" : "secondary"}
                  stretch="auto"
                  label={t(`pz-to-resolve:fixed.${answer}`)}
                  loading={running === answer}
                  onClick={() => void send(answer)}
                />
              ))}
            </div>
          </div>
        )}
        {showRating && <RequestRating request={request} />}
      </div>
    </RequestBarFrame>
  );
}
