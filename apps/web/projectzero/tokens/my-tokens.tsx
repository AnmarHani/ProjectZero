// SPDX-License-Identifier: AGPL-3.0-only

import { Banner } from "@makeplane/propel/components/banner";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { ProfileSettingsHeading } from "@/components/settings/profile/heading";
import { ReferenceLink } from "@/projectzero/api-reference/reference-link";
import { AccountTokens } from "./account-tokens";
import { useTokenRules } from "./use-tokens";

/** The reader's own access tokens, in the preferences. */
export function MyTokens() {
  const { t } = useTranslation();
  const { data: rules } = useTokenRules();
  const isOff = rules?.personal_tokens === false;
  return (
    <div className="w-full">
      <PageHead title={t("pz-tokens:title")} />
      <AccountTokens
        about={t("pz-tokens:empty_about")}
        closed={
          isOff && (
            <Banner
              variant="info"
              placement="inline"
              title={t("pz-tokens:off.title")}
              description={t("pz-tokens:off.about")}
            />
          )
        }
        heading={(control) => (
          <ProfileSettingsHeading
            title={t("pz-tokens:title")}
            description={
              <>
                {t("pz-tokens:about")} {!isOff && <ReferenceLink />}
              </>
            }
            control={control}
          />
        )}
      />
    </div>
  );
}
