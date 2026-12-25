// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useTheme } from "next-themes";
import { THEME_OPTIONS } from "@plane/constants";
import { SUPPORTED_LANGUAGES, useTranslation } from "@plane/i18n";
import { setToast } from "@plane/blocks/toast";
import { getFileURL } from "@plane/utils";
import { useUser, useUserProfile } from "@/hooks/store/user";
import { Choice } from "@/projectzero/setup/guide/choice";
import { StepFrame } from "@/projectzero/setup/guide/step-frame";
import { AppMap } from "./app-map";
import type { TWelcomeProps } from "./welcome";

const THEMES = THEME_OPTIONS.filter(({ value }) => ["light", "dark", "system"].includes(value));

/** Both apply while one looks, and stay. */
export const LanguageScreen = observer(function LanguageScreen({ nav }: TWelcomeProps) {
  const { t, currentLocale } = useTranslation();
  const { theme, setTheme } = useTheme();
  const { data: user } = useUser();
  const { updateUserProfile, updateUserTheme } = useUserProfile();

  const keep = async (save: Promise<unknown>) => {
    // The store swallows a refusal of the server and answers with nothing.
    if (!(await save.catch(() => null)))
      setToast({ type: "error", title: t("pz-welcome:not_saved"), message: t("pz-settings:try_again") });
  };

  return (
    <StepFrame
      nav={nav}
      title={t("pz-welcome:language.title", { name: user?.first_name || user?.display_name || "" })}
      about={t("pz-welcome:language.about")}
      stage={<AppMap name={user?.first_name || user?.display_name || ""} photo={getFileURL(user?.avatar_url ?? "")} />}
    >
      <div className="flex flex-col gap-2">
        <span id="welcome-language" className="text-body-xs-medium text-secondary">
          {t("language")}
        </span>
        <div role="radiogroup" aria-labelledby="welcome-language" className="grid grid-cols-2 gap-3">
          {SUPPORTED_LANGUAGES.map(({ value, label }) => (
            <Choice
              key={value}
              kind="one"
              title={label}
              isChosen={currentLocale === value}
              onChoose={() => void keep(updateUserProfile({ language: value }))}
            />
          ))}
        </div>
      </div>
      <div className="flex flex-col gap-2">
        <span id="welcome-theme" className="text-body-xs-medium text-secondary">
          {t("theme")}
        </span>
        <div role="radiogroup" aria-labelledby="welcome-theme" className="grid gap-3 sm:grid-cols-3">
          {THEMES.map(({ value, icon }) => (
            <Choice
              key={value}
              kind="one"
              icon={
                <span
                  aria-hidden="true"
                  className="size-5 shrink-0 rounded-full border border-strong"
                  style={{
                    background: value === "system" ? "linear-gradient(90deg, #fafafa 50%, #191b1b 50%)" : icon.color1,
                  }}
                />
              }
              title={t(`pz-welcome:language.${value}`)}
              isChosen={(theme ?? "system") === value}
              onChoose={() => {
                setTheme(value);
                void keep(updateUserTheme({ theme: value }));
              }}
            />
          ))}
        </div>
      </div>
    </StepFrame>
  );
});
