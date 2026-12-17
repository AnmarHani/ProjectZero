/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useTranslation } from "@plane/i18n";
import { PlaneLockup } from "@plane/blocks/icons";
import { PageHead } from "@/components/core/page-title";
import { EAuthModes, withNextPath } from "@/helpers/authentication.helper";
import { useInstance } from "@/hooks/store/use-instance";

const authContentMap = {
  [EAuthModes.SIGN_IN]: {
    pageTitle: "od-shell:auth.sign_in", // ORGDESK-PATCH(W20) ORGDESK-PATCH(W10): Plane has the two titles the wrong way round
    text: "auth.common.new_to_plane",
    linkText: "od-shell:auth.sign_up", // ORGDESK-PATCH(W20)
    linkHref: "/sign-up",
  },
  [EAuthModes.SIGN_UP]: {
    pageTitle: "od-shell:auth.sign_up", // ORGDESK-PATCH(W20)
    text: "auth.common.already_have_an_account",
    linkText: "od-shell:auth.sign_in", // ORGDESK-PATCH(W20)
    linkHref: "/sign-in",
  },
};

type AuthHeaderProps = {
  type: EAuthModes;
  hasLogo?: boolean; // ORGDESK-PATCH(W10)
};

export const AuthHeader = observer(function AuthHeader({ type, hasLogo }: AuthHeaderProps) {
  const { t } = useTranslation();
  // store
  const { config } = useInstance();
  // derived values
  const enableSignUpConfig = config?.enable_signup ?? false;

  return (
    <AuthHeaderBase
      pageTitle={t(authContentMap[type].pageTitle)}
      hasLogo={hasLogo}
      additionalAction={
        enableSignUpConfig && (
          <div className="flex flex-col items-end text-center text-body-xs-medium text-tertiary sm:flex-row sm:items-center sm:gap-2">
            <span className="text-body-sm-regular text-tertiary">{t(authContentMap[type].text)}</span>
            <Link
              href={withNextPath(authContentMap[type].linkHref)}
              className="text-body-sm-semibold text-accent-primary hover:underline"
            >
              {t(authContentMap[type].linkText)}
            </Link>
          </div>
        )
      }
    />
  );
});

type TAuthHeaderBase = {
  pageTitle: string;
  additionalAction?: React.ReactNode;
  hasLogo?: boolean; // ORGDESK-PATCH(W10)
};

export function AuthHeaderBase(props: TAuthHeaderBase) {
  const { pageTitle, additionalAction, hasLogo = true } = props;
  return (
    <>
      <PageHead title={pageTitle + " - Plane"} />
      <div className="sticky top-0 flex w-full flex-shrink-0 items-center justify-between gap-6">
        {/* ORGDESK-PATCH(W10): the band of the sign-in page has it already */}
        {hasLogo && (
          <Link href="/">
            <PlaneLockup height={20} width={95} className="text-primary" />
          </Link>
        )}
        {additionalAction}
      </div>
    </>
  );
}
