// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { createContext, useContext, useState } from "react";
import type { ReactNode } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { useUser } from "@/hooks/store/user";
import { useFields } from "@/projectzero/fields/use-fields";
import { taskTypesService } from "@/projectzero/services/task-types.service";

function useDefinitions(initial?: string | null) {
  const { data: user } = useUser();
  const [project, setProject] = useState<string | null>(initial ?? null);
  const list = useFields(project ? { project } : null);
  const types = useSWR(project && user ? ["pz-template-types", user.id, project] : null, ([, , id]) =>
    taskTypesService.forTemplate(id)
  );
  return {
    project,
    setProject,
    fields: list.error ? [] : list.fields,
    types: types.error ? [] : (types.data?.results ?? []),
    loading: list.isLoading || types.isLoading,
    error: list.error || types.error,
    retry: () => {
      list.reload();
      void types.mutate();
    },
  };
}

const Context = createContext<ReturnType<typeof useDefinitions> | null>(null);
export function useCatalog() {
  const context = useContext(Context);
  if (!context) throw new Error("Template catalog is missing");
  return context;
}

/** One project for the whole outline and preview. Switching projects never edits the draft. */
export function TemplateCatalog({ initial, children }: { initial?: string | null; children: ReactNode }) {
  const catalog = useDefinitions(initial);
  return <Context.Provider value={catalog}>{children}</Context.Provider>;
}

export function CatalogProject() {
  const { t } = useTranslation();
  const { project, setProject, error, retry } = useCatalog();
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <span className="text-body-sm-medium text-primary">{t("pz-templates:fields.project")}</span>
      <ProjectSelect
        projectList="all"
        value={project}
        onChange={setProject}
        placeholder={t("pz-templates:fields.choose")}
        variant="select-lg"
      />
      {error && (
        <div className="flex items-center gap-2">
          <p role="alert" className="text-body-xs-regular text-danger-primary">
            {t("pz-templates:fields.load")}
          </p>
          <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={retry} />
        </div>
      )}
    </div>
  );
}
