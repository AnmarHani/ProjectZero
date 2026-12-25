/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import useSWR from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { taskTypesService } from "@/projectzero/services/task-types.service";
import { TaskTypePicker, TaskTypeRetry } from "./picker";

type Props = { projectId: string; issueId: string; disabled: boolean };

export function ProjectZeroTaskTypeRow({ projectId, issueId, disabled }: Props) {
  const { t } = useTranslation();
  const [saving, setSaving] = useState(false);
  const { data, error, mutate } = useSWR(`pz-task-type:${projectId}:${issueId}`, () =>
    taskTypesService.read(projectId, issueId)
  );
  if (error) return <TaskTypeRetry retry={() => void mutate()} />;
  if (!data?.applicable) return null;

  const assign = async (id: string | null) => {
    setSaving(true);
    try {
      await mutate(taskTypesService.assign(projectId, issueId, id), { revalidate: false });
    } catch (refusal) {
      setToast({ type: "error", title: (refusal as TPzError).message || t("pz-task-types:not_saved") });
      void mutate();
    } finally {
      setSaving(false);
    }
  };

  return (
    <TaskTypePicker
      panel
      projectId={projectId}
      value={data.type_id}
      disabled={disabled || !data.can_edit || saving}
      onChange={(id) => void assign(id)}
    />
  );
}
