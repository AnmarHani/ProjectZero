// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useSWRConfig } from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useAppRouter } from "@/hooks/use-app-router";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dashboardService } from "./dashboard.service";
import type { TDashboard, TDashboardRow } from "./types";

type TRow = Pick<TDashboardRow, "id" | "is_pinned" | "name" | "ready_made">;

/** Asks for the lists of dashboards again, wherever one is shown. */
export function useReloadLists() {
  const { mutate } = useSWRConfig();
  return () => void mutate((key) => Array.isArray(key) && key[0] === "pz-dashboards");
}

/** Makes a dashboard that belongs to the reader, and opens it. `busy` names the one that is being made. */
export function useMakeDashboard(workspaceSlug: string) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const reload = useReloadLists();
  const [busy, setBusy] = useState<string | null>(null);
  const make = async (key: string, create: () => Promise<TDashboard>) => {
    if (busy) return;
    setBusy(key);
    try {
      const created = await create();
      reload();
      router.push(`/${workspaceSlug}/dashboards/${created.id}/`);
    } catch (error) {
      setToast({ type: "error", title: (error as TPzError).message || t("pz-common:try_again") });
    }
    setBusy(null);
  };
  return {
    busy,
    /** A copy of a ready-made one keeps its name. The server names any other copy. */
    copy: ({ id, name, ready_made }: TRow) =>
      make(id, () => dashboardService.copy(id, ready_made ? { en: name.en, ar: name.ar } : undefined)),
    startEmpty: (name: { en: string; ar: string }) => make("empty", () => dashboardService.create(name)),
  };
}

/** Keeps a dashboard at the top of the reader's own list, or lets it go again. */
export function usePin() {
  const { t } = useTranslation();
  const { mutate } = useSWRConfig();
  const reload = useReloadLists();
  return async (dashboard: TRow) => {
    try {
      await dashboardService.pin(dashboard.id, !dashboard.is_pinned);
      void mutate<TDashboard>(
        (key) => Array.isArray(key) && key[0] === "pz-dashboard" && key[2] === dashboard.id,
        (before) => before && { ...before, is_pinned: !dashboard.is_pinned },
        { revalidate: false }
      );
      reload();
    } catch (error) {
      setToast({ type: "error", title: (error as TPzError).message || t("pz-common:try_again") });
    }
  };
}
