// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import { keyBy } from "lodash-es";
import useSWR, { useSWRConfig } from "swr";
import { useUser } from "@/hooks/store/user";
import type { TPlace } from "@/projectzero/services/access.service";
import { fieldService } from "@/projectzero/services/field.service";
import type { TFieldList } from "@/projectzero/services/field.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TField } from "./types";

const NONE: TField[] = [];

/** The definitions at a place, as the server gives them. Nothing is loaded while the place is not known. */
export const useFieldList = (place: TPlace | null, manage = false) => {
  const { data: currentUser } = useUser();
  return useSWR<TFieldList, TPzError>(
    currentUser && place ? ["pz-fields", currentUser.id, JSON.stringify(place), manage] : null,
    () => fieldService.list(place as TPlace, manage)
  );
};

/** The fields that the signed-in person sees at a place. A value of any other field is never drawn. */
export const useFields = (place: TPlace | null) => {
  const { data, error, isLoading, mutate } = useFieldList(place);
  const fields = data?.results ?? NONE;
  const byId: Record<string, TField> = useMemo(() => keyBy(fields, "id"), [fields]);
  const byKey: Record<string, TField> = useMemo(() => keyBy(fields, "key"), [fields]);
  const formulaIds = useMemo(
    () => fields.filter((field) => field.type === "formula").map((field) => field.id),
    [fields]
  );
  return { fields, formulaIds, byId, byKey, isLoading, error, reload: () => void mutate() };
};

/** After a definition changed: every list of fields is read again. */
export const useReloadFields = () => {
  const { mutate } = useSWRConfig();
  return () => mutate((key) => Array.isArray(key) && key[0] === "pz-fields");
};
