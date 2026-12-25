// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { useEffect } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { AuthRoot } from "@/components/account/auth-forms/auth-root";
import { PageHead } from "@/components/core/page-title";
import { useSearchParams } from "next/navigation";
import { EAuthModes } from "@/helpers/authentication.helper";
import { useUser } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import { BrandBand } from "@/projectzero/brand/brand-band";
import { BrandFrame } from "@/projectzero/brand/brand-frame";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { teamService } from "@/projectzero/services/team.service";

function Said({ text, children }: { text: string; children?: ReactNode }) {
  return (
    <BrandFrame>
      <p className="text-h5-medium text-primary" role="status">
        {text}
      </p>
      {children}
    </BrandFrame>
  );
}

function Waiting() {
  return (
    <BrandFrame>
      <Loader className="flex flex-col gap-3">
        <Loader.Item height="24px" width="70%" />
        <Loader.Item height="40px" width="100%" />
      </Loader>
    </BrandFrame>
  );
}

const SWR_ONCE = { revalidateOnFocus: false, revalidateOnReconnect: false, shouldRetryOnError: false };

/** Before sign-in the page names only the organization, never the team. */
function SignInToJoin({ token }: { token: string }) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const welcome = useSWR("pz-join-welcome", () => teamService.welcome(), SWR_ONCE);
  const here = `/join/${token}`;
  // Every way to sign in comes back here, and a provider's also finds the link in the session.
  const comesBack = useSearchParams().get("next_path") === here;
  const { data, error } = useSWR(
    ["pz-join-start", token],
    () => teamService.startByLink(token).then(() => true),
    SWR_ONCE
  );

  useEffect(() => {
    if (!comesBack) router.replace(`${here}?next_path=${encodeURIComponent(here)}`);
  }, [comesBack, here, router]);

  if (error || welcome.error) return <Said text={t("pz-teams:join.failed")} />;
  if (!data || !welcome.data || !comesBack) return <Waiting />;
  return (
    <div className="flex h-screen w-screen flex-col md:flex-row">
      <BrandBand />
      <div className="relative z-10 flex min-h-0 w-full flex-1 flex-col items-center overflow-hidden overflow-y-auto px-8 pt-6 pb-10">
        <p className="text-h5-medium text-primary">
          <bdi>{welcome.data.organization.name}</bdi>
        </p>
        <h1 className="mt-2 text-center text-h4-medium text-primary">{t("pz-teams:join.sign_in")}</h1>
        <AuthRoot authMode={EAuthModes.SIGN_IN} />
      </div>
    </div>
  );
}

/** After sign-in the request is made, and only now is the team named. */
function Join({ token, userId }: { token: string; userId: string }) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { data, error } = useSWR<Awaited<ReturnType<typeof teamService.joinByLink>>, TPzError>(
    ["pz-join", token, userId],
    () => teamService.joinByLink(token),
    SWR_ONCE
  );
  const home = (
    <Button
      variant="primary"
      size="md"
      stretch="auto"
      label={t("pz-teams:join.home")}
      onClick={() => router.push("/")}
    />
  );

  if (error?.code === "not_our_address") {
    const organization = typeof error.details.organization === "string" ? error.details.organization : "";
    return <Said text={t("pz-teams:join.other_address", { organization })}>{home}</Said>;
  }
  if (error?.code === "not_found") return <Said text={t("pz-teams:join.gone")}>{home}</Said>;
  if (error) return <Said text={error.message || t("pz-teams:join.failed")}>{home}</Said>;
  if (!data) return <Waiting />;
  return <Said text={t("pz-teams:join.waits", { team: data.team?.name.label ?? "" })}>{home}</Said>;
}

/** The page behind a team's invite link. */
export const JoinByLink = observer(function JoinByLink({ token }: { token: string }) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  return (
    <>
      <PageHead title={t(user?.id ? "pz-teams:title" : "pz-teams:join.sign_in")} />
      {user?.id ? <Join token={token} userId={user.id} /> : <SignInToJoin token={token} />}
    </>
  );
});
