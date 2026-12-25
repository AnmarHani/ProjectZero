/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import Link from "next/link";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { ProjectStateLoader } from "@/components/project-states/loader";
import { useProjectState } from "@/hooks/store/use-project-state";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { isolated } from "@/projectzero/i18n/label";
import { useProjectStatusSet } from "@/projectzero/statuses/hooks";
import { SetEditor } from "@/projectzero/statuses/set-editor";
import { UseAnotherSet } from "@/projectzero/statuses/use-another-set";

type TProjectState = { workspaceSlug: string; projectId: string };

// PROJECTZERO-PATCH(WS2): Only a project's own set is editable from its States page.
export function ProjectStateRoot({ workspaceSlug, projectId }: TProjectState) {
  const { t } = useTranslation();
  const { fetchProjectStates, updateState } = useProjectState();
  const { data, error, mutate } = useProjectStatusSet(projectId);
  const ownsSet = data?.set.scope.kind === "project";
  const { data: planeStates, mutate: reloadStates } = useSWR(ownsSet ? ["pz-private-states", projectId] : null, () =>
    fetchProjectStates(workspaceSlug, projectId)
  );
  const [choosing, setChoosing] = useState(false);

  if (error && !data) return <CouldNotLoad title={t("pz-statuses:could_not_load")} retry={mutate} />;
  if (!data) return <ProjectStateLoader />;

  const { set, can } = data;
  const shared = set.scope.kind !== "project";
  const editSet = set.can.includes("change");
  const scopePath = set.scope.kind === "department" ? `departments/${set.scope.id}/statuses` : "statuses";
  const syncProject = () => {
    void (ownsSet ? reloadStates() : fetchProjectStates(workspaceSlug, projectId)).catch(() => undefined);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1 basis-56 text-body-sm-regular text-secondary">
          {shared ? (
            <>
              <p>{t("pz-statuses:shared", { name: isolated(set.label), place: isolated(set.scope.label) })}</p>
              {editSet && (
                <Link
                  href={`/${workspaceSlug}/settings/${scopePath}/?set=${set.id}`}
                  className="inline-block rounded-sm py-2 text-body-xs-medium text-accent-primary hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
                >
                  {t("pz-statuses:open_set")}
                </Link>
              )}
            </>
          ) : (
            <p className="text-body-sm-medium text-primary">
              <bdi>{set.label}</bdi>
            </p>
          )}
        </div>
        {can.includes("use_another") && (
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-statuses:use_another")}
            onClick={() => setChoosing(true)}
          />
        )}
      </div>
      <SetEditor
        key={set.id}
        set={set}
        editable={!shared && editSet}
        projectStates={
          ownsSet && planeStates
            ? {
                states: planeStates,
                update: (id, fields) => updateState(workspaceSlug, projectId, id, fields),
              }
            : undefined
        }
        changed={async (next) => {
          if (next) await mutate({ ...data, set: next }, { revalidate: false });
          else await mutate();
          syncProject();
        }}
      />
      {choosing && (
        <UseAnotherSet
          project={projectId}
          current={set.id}
          close={() => setChoosing(false)}
          changed={async (next) => {
            await mutate(next, { revalidate: false });
            syncProject();
          }}
        />
      )}
    </div>
  );
}
