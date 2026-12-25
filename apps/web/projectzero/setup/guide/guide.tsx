// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo, useState } from "react";
import type { ComponentType } from "react";
import { observer } from "mobx-react";
import { useRouter } from "next/navigation";
import { useSearchParams } from "react-router";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Icon } from "@makeplane/propel/components/icon";
import { CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { LogoSpinner } from "@/components/common/logo-spinner";
import { PageHead } from "@/components/core/page-title";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NotFound } from "@/projectzero/components/not-found";
import { setupService } from "@/projectzero/services/setup.service";
import type { TSetupStep } from "@/projectzero/services/setup.service";
import { AiStep } from "../steps/ai";
import { DepartmentsStep } from "../steps/departments";
import { EmailStep } from "../steps/email";
import { ExampleStep } from "../steps/example";
import { LanguageStep } from "../steps/language";
import { LookStep } from "../steps/look";
import { PeopleStep } from "../steps/people";
import { SignInStep } from "../steps/sign-in";
import { TeamsStep } from "../steps/teams";
import { WayBackStep } from "../steps/way-back";
import { TheEnd } from "./the-end";
import { ProgressRing } from "./progress-ring";
import type { TStepNav, TStepProps } from "./step-frame";
import { useSetupGuide } from "./use-setup-guide";

const SCREENS: Record<TSetupStep, ComponentType<TStepProps>> = {
  look: LookStep,
  language: LanguageStep,
  people: PeopleStep,
  departments: DepartmentsStep,
  teams: TeamsStep,
  sign_in: SignInStep,
  email: EmailStep,
  ai: AiStep,
  example: ExampleStep,
  way_back: WayBackStep,
};
const END = "end";

/** Leads an Owner or admin through a new organization, one question at a time. Every step can wait. */
export const SetupGuide = observer(function SetupGuide({ slug }: { slug: string }) {
  const { t } = useTranslation();
  const router = useRouter();
  const [params, setParams] = useSearchParams();
  const { data: guide, error, mutate, me, isTheirs } = useSetupGuide();
  // Where the guide starts is decided once: the first step nobody has looked at.
  const [first, setFirst] = useState<string | null>(null);
  const steps = useMemo(() => guide?.steps ?? [], [guide]);

  if (me && !isTheirs) return <NotFound />;
  if (error && !guide) return <CouldNotLoad title={t("pz-setup:guide.could_not_load")} retry={mutate} />;
  if (!guide)
    return (
      <div className="grid h-full w-full place-items-center">
        <LogoSpinner />
      </div>
    );

  const asked = params.get("step");
  const start = first ?? steps.find(({ state }) => !state)?.key ?? END;
  if (first === null) setFirst(start);
  const at = steps.findIndex(({ key }) => key === (asked ?? start));
  const current = steps[at]?.key;
  const done = steps.filter(({ state }) => state === "done").length;

  const go = (index: number) => setParams({ step: steps[index]?.key ?? END });
  const mark = async (state: "done" | "skipped") => {
    if (current) await mutate(setupService.mark(current, state), { revalidate: false });
    go(at + 1);
  };
  const nav: TStepNav = {
    back: at > 0 ? () => go(at - 1) : null,
    skip: () => mark("skipped"),
    next: () => mark("done"),
  };
  const Screen = current && SCREENS[current];

  return (
    <div className="flex h-full w-full flex-col overflow-hidden bg-surface-1">
      <PageHead title={t("pz-setup:guide.title")} />
      <header className="flex shrink-0 items-center gap-3 border-b border-subtle px-4 py-2.5 md:gap-5">
        <ProgressRing done={done} all={steps.length} className="size-8" />
        <div className="min-w-0 shrink-0">
          <h1 className="truncate text-body-sm-semibold text-primary">{t("pz-setup:guide.title")}</h1>
          <p className="text-caption-md-regular text-tertiary" role="status">
            {t("pz-setup:guide.done_of", { done, all: steps.length })}
          </p>
        </div>
        <nav aria-label={t("pz-setup:guide.steps")} className="min-w-0 flex-1">
          <ol className="mx-auto flex max-w-5xl gap-1 md:gap-1.5">
            {steps.map(({ key, state }, index) => (
              <li key={key} className="group/step min-w-0 flex-1">
                <button
                  type="button"
                  onClick={() => go(index)}
                  aria-current={index === at ? "step" : undefined}
                  aria-label={t(`pz-setup:guide.state.${state ?? "open"}`, { step: t(`pz-setup:steps.${key}.short`) })}
                  className="flex w-full flex-col gap-1.5 py-1.5 text-center"
                >
                  <span
                    className={cn("h-1.5 w-full rounded-full bg-layer-3 transition-colors", {
                      "bg-accent-primary": state === "done",
                      "bg-[#f0a92e]": index === at,
                    })}
                  />
                  <span
                    className={cn("hidden truncate text-caption-sm-regular text-tertiary lg:block", {
                      "text-caption-sm-medium text-primary": index === at,
                    })}
                  >
                    {t(`pz-setup:steps.${key}.short`)}
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </nav>
        <IconButton
          variant="ghost"
          size="md"
          icon={<Icon icon={CloseOutline} />}
          aria-label={t("pz-setup:guide.close")}
          onClick={() => router.push(`/${slug}/`)}
        />
      </header>
      {Screen ? (
        <Screen key={current} slug={slug} nav={nav} />
      ) : (
        <TheEnd slug={slug} steps={steps} onStep={(key) => setParams({ step: key })} />
      )}
    </div>
  );
});
