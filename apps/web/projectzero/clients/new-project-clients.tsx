// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Select } from "@plane/blocks/select";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { clientsService } from "@/projectzero/services/clients.service";
import type { TClientSummary } from "@/projectzero/services/clients.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { ClientLogo } from "./client-logo";
import { refreshClients, useClientChoices } from "./use-clients";

/** The clients of a project that is being made: `chip` to choose them, and `save` once the project is there. */
export function useNewProjectClients(isNeeded: boolean) {
  const { t } = useTranslation();
  const { data: choices } = useClientChoices(isNeeded);
  const [chosen, setChosen] = useState<TClientSummary[]>([]);
  const label = t("pz-clients:project.clients");
  return {
    chip:
      isNeeded && choices?.length ? (
        <Select<TClientSummary>
          multiple
          value={chosen}
          getValues={() => choices}
          getOptionValue={({ id }) => id}
          getOptionLabel={({ name }) => name}
          getOptionIcon={(client) => <ClientLogo client={client} />}
          onChange={(ids: string[]) => setChosen(choices.filter(({ id }) => ids.includes(id)))}
          placeholder={label}
          showSearch={choices.length > 8}
        >
          <Select.Trigger variant="pill-md">
            <Select.Value placeholder={label} />
          </Select.Trigger>
        </Select>
      ) : null,
    save: async (projectId: string) => {
      if (!chosen.length) return;
      try {
        await clientsService.setForProject(
          projectId,
          chosen.map(({ id }) => id)
        );
        void refreshClients();
      } catch (refusal) {
        setToast({
          type: "error",
          title: t("pz-clients:project.set_failed"),
          message: (refusal as TPzError).message,
        });
      }
    },
  };
}
