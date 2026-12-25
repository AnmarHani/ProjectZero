// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { KeyOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import GoogleLogo from "@/app/assets/logos/google-logo.svg?url";
import { DRAWINGS } from "@/projectzero/pictures/drawings";
import { Picture } from "@/projectzero/pictures/picture";
import { signInSettingsService } from "@/projectzero/services/signin-settings.service";
import { SignInSettings } from "@/projectzero/signin/settings";
import { Choice } from "../guide/choice";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";

/** A password works from the start. Google needs a few values, which the settings form asks for and tests. */
export function SignInStep({ nav }: TStepProps) {
  const { t } = useTranslation();
  const { data } = useSWR("pz-sign-in-settings", signInSettingsService.load, { revalidateOnFocus: false });
  const [wantsGoogle, setWantsGoogle] = useState<boolean>();
  const isOpen = wantsGoogle ?? !!data?.google.client_id;

  return (
    <StepFrame
      nav={nav}
      hasForms
      title={t("pz-setup:steps.sign_in.title")}
      about={t("pz-setup:steps.sign_in.about")}
      stage={<Picture label={t("pz-setup:steps.sign_in.picture")}>{DRAWINGS.key()}</Picture>}
    >
      <div role="radiogroup" aria-label={t("pz-setup:steps.sign_in.title")} className="flex flex-col gap-3">
        <Choice
          kind="one"
          icon={<KeyOutline className="size-5 shrink-0 text-secondary" />}
          title={t("pz-setup:steps.sign_in.password")}
          text={t("pz-setup:steps.sign_in.password_about")}
          isChosen={!isOpen}
          onChoose={() => setWantsGoogle(false)}
        />
        <Choice
          kind="one"
          icon={<img src={GoogleLogo} alt="" className="size-5 shrink-0" />}
          title={t("pz-setup:steps.sign_in.google")}
          text={t("pz-setup:steps.sign_in.google_about")}
          isChosen={isOpen}
          onChoose={() => setWantsGoogle(true)}
        />
      </div>
      {isOpen && (
        <div className="@container">
          <SignInSettings />
        </div>
      )}
    </StepFrame>
  );
}
