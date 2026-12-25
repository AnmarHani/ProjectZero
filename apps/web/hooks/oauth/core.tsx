/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { useSearchParams } from "next/navigation";
import { useTheme } from "next-themes";
import { API_BASE_URL } from "@plane/constants";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
import type { TOAuthConfigs, TOAuthOption } from "@plane/types";
// assets
import giteaLogo from "@/app/assets/logos/gitea-logo.svg?url";
import GithubLightLogo from "@/app/assets/logos/github-black.png?url";
import GithubDarkLogo from "@/app/assets/logos/github-dark.svg?url";
import gitlabLogo from "@/app/assets/logos/gitlab-logo.svg?url";
import googleLogo from "@/app/assets/logos/google-logo.svg?url";
// hooks
import { useInstance } from "@/hooks/store/use-instance";

export const useCoreOAuthConfig = (oauthActionText: string): TOAuthConfigs => {
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)
  //router
  const searchParams = useSearchParams();
  // query params
  const next_path = searchParams.get("next_path");
  // encoded, so a next_path carrying its own query string reaches the API whole
  const nextPathQuery = next_path ? `?next_path=${encodeURIComponent(next_path)}` : ``;
  // theme
  const { resolvedTheme } = useTheme();
  // store hooks
  const { config } = useInstance();
  // derived values
  const isOAuthEnabled =
    (config &&
      (config?.is_google_enabled ||
        config?.is_github_enabled ||
        config?.is_gitlab_enabled ||
        config?.is_gitea_enabled)) ||
    false;
  const oAuthOptions: TOAuthOption[] = [
    {
      id: "google",
      text: t("pz-shell:auth.with", { action: oauthActionText, provider: "Google" }), // PROJECTZERO-PATCH(W20)
      icon: <img src={googleLogo} height={18} width={18} alt={t("pz-shell:auth.logo", { name: "Google" })} />, // PROJECTZERO-PATCH(W20)
      onClick: () => {
        window.location.assign(`${API_BASE_URL}/auth/google/${nextPathQuery}`);
      },
      enabled: config?.is_google_enabled,
    },
    {
      id: "github",
      text: t("pz-shell:auth.with", { action: oauthActionText, provider: "GitHub" }), // PROJECTZERO-PATCH(W20)
      icon: (
        <img
          src={resolvedTheme === "dark" ? GithubDarkLogo : GithubLightLogo}
          height={18}
          width={18}
          alt={t("pz-shell:auth.logo", { name: "GitHub" })} // PROJECTZERO-PATCH(W20)
        />
      ),
      onClick: () => {
        window.location.assign(`${API_BASE_URL}/auth/github/${nextPathQuery}`);
      },
      enabled: config?.is_github_enabled,
    },
    {
      id: "gitlab",
      text: t("pz-shell:auth.with", { action: oauthActionText, provider: "GitLab" }), // PROJECTZERO-PATCH(W20)
      icon: <img src={gitlabLogo} height={18} width={18} alt={t("pz-shell:auth.logo", { name: "GitLab" })} />, // PROJECTZERO-PATCH(W20)
      onClick: () => {
        window.location.assign(`${API_BASE_URL}/auth/gitlab/${nextPathQuery}`);
      },
      enabled: config?.is_gitlab_enabled,
    },
    {
      id: "gitea",
      text: t("pz-shell:auth.with", { action: oauthActionText, provider: "Gitea" }), // PROJECTZERO-PATCH(W20)
      icon: <img src={giteaLogo} height={18} width={18} alt={t("pz-shell:auth.logo", { name: "Gitea" })} />, // PROJECTZERO-PATCH(W20)
      onClick: () => {
        window.location.assign(`${API_BASE_URL}/auth/gitea/${nextPathQuery}`);
      },
      enabled: config?.is_gitea_enabled,
    },
  ];

  return {
    isOAuthEnabled,
    oAuthOptions,
  };
};
