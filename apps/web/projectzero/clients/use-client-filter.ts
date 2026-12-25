// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo } from "react";
import { CustomersOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TSupportedOperators, TWorkItemFilterProperty } from "@plane/types";
import { COLLECTION_OPERATOR, EQUALITY_OPERATOR } from "@plane/types";
import { createFilterConfig, createOperatorConfigEntry, getMultiSelectConfig } from "@plane/utils";
import type { TClientRow } from "@/projectzero/services/clients.service";
import { useReadableClients } from "./use-clients";

/** "Client" among the filters of a list with several projects. In one project every task has the same clients. */
export function useClientFilter(isAcrossProjects: boolean, allowedOperators: Set<TSupportedOperators>) {
  const clients = useReadableClients(isAcrossProjects);
  const { t } = useTranslation();
  const label = t("pz-dashboards:editor.keys.client");
  return useMemo(() => {
    const isEnabled = isAcrossProjects && clients.length > 0;
    return createFilterConfig<TWorkItemFilterProperty>({
      id: "client" as TWorkItemFilterProperty,
      label,
      icon: CustomersOutline,
      isEnabled,
      supportedOperatorConfigsMap: new Map([
        createOperatorConfigEntry(COLLECTION_OPERATOR.IN, { label, allowedOperators, isEnabled }, (updatedParams) =>
          getMultiSelectConfig<TClientRow, string, string>(
            {
              items: clients,
              getId: ({ id }) => id,
              getValue: ({ id }) => id,
              getLabel: ({ name }) => name,
              getIconData: () => "",
            },
            { singleValueOperator: EQUALITY_OPERATOR.EXACT, ...updatedParams },
            {}
          )
        ),
      ]),
    });
  }, [label, clients, isAcrossProjects, allowedOperators]);
}
