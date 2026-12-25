// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import { useAccess } from "@/projectzero/store/use-access";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { labelService, type TSharedLabel } from "./label.service";

export function useLabels(departmentId?: string) {
  const { data: user } = useUser();
  const { can } = useAccess();
  const { data, error, mutate } = useSWR<TSharedLabel[], TPzError>(
    user ? ["pz-labels", user.id, departmentId] : null,
    () => labelService.list(departmentId)
  );
  const canAdd = departmentId ? can("dept.structure.manage", { department: departmentId }) : can("org.settings.manage");
  return { data, error, canAdd, reload: () => void mutate() };
}
