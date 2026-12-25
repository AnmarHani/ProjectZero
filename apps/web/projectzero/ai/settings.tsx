// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useSearchParams } from "react-router";
import useSWR from "swr";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { useTranslation } from "@plane/i18n";
import { useInstance } from "@/hooks/store/use-instance";
import { aiSettingsService } from "@/projectzero/services/ai-settings.service";
import { ConnectionsView } from "./connections-view";
import { LimitsView } from "./limits-view";
import { TypesView } from "./types-view";
import { VoiceView } from "./voice-view";

const VIEWS = ["connections", "types", "limits", "voice"] as const;
type TView = (typeof VIEWS)[number];

/** The AI settings: saved connections, which of them each use gets, how often they may be used, and who turns speech into text. */
export const AiSettings = observer(function AiSettings() {
  const { t } = useTranslation();
  const { fetchInstanceInfo } = useInstance();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab: TView = VIEWS.find((view) => view === searchParams.get("tab")) ?? "connections";

  const {
    data: connectionsData,
    error: connectionsError,
    mutate: mutateConnections,
  } = useSWR("pz-ai-connections", aiSettingsService.listConnections, {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
  });

  const {
    data: typesData,
    error: typesError,
    mutate: mutateTypes,
  } = useSWR("pz-ai-types", aiSettingsService.listTypes, {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
  });

  const setTab = (next: TView) => {
    const params = new URLSearchParams(searchParams);
    params.set("tab", next);
    setSearchParams(params, { replace: true });
  };

  const refreshAll = async () => {
    await Promise.all([mutateConnections(), mutateTypes()]);
    // Keep Plane's AI buttons in descriptions and docs in sync immediately.
    await fetchInstanceInfo();
  };

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="max-w-full overflow-x-auto">
        <Tabs variant="underline" value={activeTab} onValueChange={(value) => setTab(value as TView)}>
          <TabsList aria-label={t("pz-ai-settings:tabs.label")}>
            <Tab value="connections" label={t("pz-ai-settings:tabs.connections")} />
            <Tab value="types" label={t("pz-ai-settings:tabs.types")} />
            <Tab value="limits" label={t("pz-ai-settings:tabs.limits")} />
            <Tab value="voice" label={t("pz-ai-settings:tabs.voice")} />
          </TabsList>
        </Tabs>
      </div>

      {activeTab === "limits" && <LimitsView />}
      {activeTab === "voice" && <VoiceView />}
      {activeTab === "connections" && (
        <ConnectionsView
          connections={connectionsData?.connections}
          error={connectionsError}
          onRetry={() => void mutateConnections()}
          onChanged={refreshAll}
        />
      )}
      {activeTab === "types" && (
        <TypesView
          types={typesData?.types}
          connections={connectionsData?.connections}
          error={typesError || connectionsError}
          onRetry={() => {
            void mutateTypes();
            void mutateConnections();
          }}
          onChanged={refreshAll}
          onOpenConnections={() => setTab("connections")}
        />
      )}

      <p className="text-caption-md-regular text-tertiary">{t("pz-ai-settings:foot")}</p>
    </div>
  );
});
