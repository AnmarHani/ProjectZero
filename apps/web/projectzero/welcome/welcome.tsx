// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ComponentType } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { setToast } from "@plane/blocks/toast";
import { useBrand } from "@plane/utils";
import { PageHead } from "@/components/core/page-title";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { ProgressRing } from "@/projectzero/setup/guide/progress-ring";
import type { TStepNav } from "@/projectzero/setup/guide/step-frame";
import { EmailsScreen } from "./emails";
import { LanguageScreen } from "./language";
import { PlacesScreen } from "./places";
import { YouScreen } from "./you";

export type TWelcomeProps = { nav: TStepNav };
const SCREENS: ComponentType<TWelcomeProps>[] = [LanguageScreen, YouScreen, PlacesScreen, EmailsScreen];

/** Four short screens for a new person, and for whoever wants the tour again. */
export const Welcome = observer(function Welcome({ onDone }: { onDone: () => Promise<unknown> | void }) {
  const { t } = useTranslation();
  const { product_name } = useBrand();
  const [at, setAt] = useState(0);
  const [isLeaving, setIsLeaving] = useState(false);
  const Screen = SCREENS[at];

  const next = async () => {
    if (at < SCREENS.length - 1) setAt(at + 1);
    else await onDone();
  };
  const nav: TStepNav = { back: at > 0 ? () => setAt(at - 1) : null, skip: next, next };
  const leave = async () => {
    setIsLeaving(true);
    try {
      await onDone();
    } catch (error) {
      setToast({
        type: "error",
        title: t("pz-welcome:not_saved"),
        message: (error as Partial<TPzError>).message || t("pz-settings:try_again"),
      });
      setIsLeaving(false);
    }
  };

  return (
    <div className="flex h-dvh w-full flex-col overflow-hidden bg-surface-1">
      <PageHead title={t("pz-welcome:title", { product: product_name })} />
      <header className="flex shrink-0 items-center gap-3 border-b border-subtle px-4 py-2.5">
        <ProgressRing done={at + 1} all={SCREENS.length} className="size-8" />
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-body-sm-semibold text-primary">
            {t("pz-welcome:title", { product: product_name })}
          </h1>
          <p className="text-caption-md-regular text-tertiary" role="status">
            {t("pz-setup:step_of", { step: at + 1, all: SCREENS.length })}
          </p>
        </div>
        <Button
          variant="ghost"
          size="lg"
          stretch="auto"
          label={t("pz-welcome:skip_all")}
          loading={isLeaving}
          onClick={() => void leave()}
        />
      </header>
      <Screen key={at} nav={nav} />
    </div>
  );
});
