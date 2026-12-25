// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { useBottomEdge } from "@/projectzero/assistant/use-bottom-edge";
import type { TPzError } from "@/projectzero/services/pz-api.service";

export type TStepNav = {
  back: (() => void) | null;
  skip: () => Promise<void>;
  /** The step is done: remember that and go on. */
  next: () => Promise<void>;
};
/** What every step gets. */
export type TStepProps = { slug: string; nav: TStepNav };

type Props = {
  nav: TStepNav;
  title: string;
  about: string;
  /** The picture beside the question. It shows what the answers lead to. */
  stage: ReactNode;
  children?: ReactNode;
  /** Saves what was entered. False stays on the screen, for a problem that the fields themselves show. */
  onContinue?: () => Promise<boolean | void> | boolean | void;
  continueLabel?: string;
  isReady?: boolean;
  /** The step brings forms with buttons of their own. One form cannot stand in another. */
  hasForms?: boolean;
};

/** One screen of the guide: one question, its fields, and the same three ways on. */
export function StepFrame({
  nav,
  title,
  about,
  stage,
  children,
  onContinue,
  continueLabel,
  isReady = true,
  hasForms,
}: Props) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState<"next" | "skip" | null>(null);
  const [problem, setProblem] = useState("");
  const bar = useRef<HTMLDivElement>(null);
  useBottomEdge(bar);

  const run = async (which: "next" | "skip", work: () => Promise<void>) => {
    setBusy(which);
    setProblem("");
    try {
      await work();
    } catch (error) {
      setProblem((error as TPzError).message || t("pz-settings:try_again"));
    }
    setBusy(null);
  };
  const goOn = () => {
    if (!isReady || busy) return;
    void run("next", async () => {
      if ((await onContinue?.()) !== false) await nav.next();
    });
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    goOn();
  };

  const ways = (
    <div className="flex items-center gap-2">
      {nav.back && <Button variant="ghost" size="lg" stretch="auto" label={t("pz-setup:back")} onClick={nav.back} />}
      <div className="flex-1" />
      <Button
        variant="ghost"
        size="lg"
        stretch="auto"
        label={t("pz-setup:skip")}
        loading={busy === "skip"}
        onClick={() => void run("skip", nav.skip)}
      />
      <Button
        {...(hasForms ? { onClick: goOn } : { type: "submit" })}
        variant="primary"
        size="lg"
        stretch="auto"
        label={continueLabel ?? t("common.continue")}
        loading={busy === "next"}
        disabled={!isReady}
      />
    </div>
  );
  const Outer = hasForms ? "div" : "form";

  return (
    <Outer
      {...(!hasForms && { onSubmit: submit, noValidate: true })}
      className="pz-next flex min-h-0 flex-1 flex-col overflow-y-auto md:flex-row md:overflow-hidden"
    >
      <div className="flex min-w-0 flex-col md:w-[46%] md:overflow-y-auto">
        <div className="mx-auto flex w-full max-w-xl flex-col gap-7 px-5 pt-8 pb-6 md:my-auto md:px-10 md:py-10">
          <div className="flex flex-col gap-2">
            <h2 className="text-h2-semibold text-primary">{title}</h2>
            <p className="text-body-md-regular text-secondary">{about}</p>
          </div>
          {children}
          {problem && <Banner role="alert" variant="danger" placement="inline" title={problem} />}
          {/* In sight also when the step is longer than the screen. */}
          <div className="sticky bottom-0 -my-4 hidden bg-surface-1 py-4 md:block">{ways}</div>
        </div>
      </div>
      <div className="flex flex-1 items-center justify-center bg-accent-subtle p-5 md:min-w-0 md:overflow-y-auto md:p-10">
        <div className="w-full max-w-xl">{stage}</div>
      </div>
      <div ref={bar} className="sticky bottom-0 border-t border-subtle bg-surface-1 px-5 py-3 md:hidden">
        {ways}
      </div>
    </Outer>
  );
}
