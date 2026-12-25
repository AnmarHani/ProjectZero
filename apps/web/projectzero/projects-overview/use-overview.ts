// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { projectsOverviewService } from "@/projectzero/services/projects-overview.service";
import type { TProjectsOverview } from "@/projectzero/services/projects-overview.service";

export function useProjectsOverview() {
  const { data: user } = useUser();
  return useSWR<TProjectsOverview, TPzError>(
    user ? ["pz-projects-overview", user.id] : null,
    projectsOverviewService.load,
    { shouldRetryOnError: false }
  );
}
