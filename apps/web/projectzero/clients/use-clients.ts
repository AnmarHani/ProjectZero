// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import useSWR, { mutate } from "swr";
import { useUser } from "@/hooks/store/user";
import { clientsService } from "@/projectzero/services/clients.service";
import type { TClient, TClientRow, TClientSummary, TProjectClients } from "@/projectzero/services/clients.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useAccess } from "@/projectzero/store/use-access";
import { maySeeClients } from "./sidebar-entry";

function useClients<T>(about: readonly string[] | null, load: () => Promise<T>) {
  const { data: user } = useUser();
  return useSWR<T, TPzError>(user && about ? ["pz-clients", user.id, ...about] : null, load, {
    shouldRetryOnError: false,
  });
}

/** Everything that shows clients loads again: the list, the pages and what a project shows. */
export const refreshClients = () => mutate((key) => Array.isArray(key) && key[0] === "pz-clients");

export const useClientList = (archived: boolean, isNeeded = true) =>
  useClients(isNeeded ? ["list", archived ? "all" : "current"] : null, () => clientsService.list(archived));

export const useClient = (id: string) => useClients<TClient>(["one", id], () => clientsService.load(id));

export const useProjectClients = (projectId: string) =>
  useClients<TProjectClients>(["project", projectId], () => clientsService.ofProject(projectId));

/** Those that a project can be given. */
export const useClientChoices = (isNeeded: boolean) =>
  useClients<TClientSummary[]>(isNeeded ? ["choices"] : null, clientsService.choices);

const NONE: TClientRow[] = [];
/** What a filter offers: every client the reader may see, archived ones too, because their work stays. */
export function useReadableClients(isNeeded = true) {
  const { me } = useAccess();
  const { data } = useClientList(true, isNeeded && maySeeClients(me));
  return data?.results ?? NONE;
}
