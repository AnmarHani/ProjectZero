// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo, useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useParams } from "react-router";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { AutomationsOutline } from "@makeplane/propel/icons";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { useCatalogue } from "./flow/choices";
import { NewWindow } from "./list/new-window";
import { Rows } from "./list/rows";
import { visibleRows } from "./model";
import { useManagesRules } from "./navigation";
import { automation } from "./service";

/** A project's own automations, in its settings. The library has them too, with those of every other place. */
export const ProjectRules = observer(function ProjectRules({ projectId }: { projectId: string }) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { data: user } = useUser();
  const { getProjectById } = useProject();
  const manages = useManagesRules(projectId);
  const [isMaking, setIsMaking] = useState(false);
  const { data, error, mutate } = useSWR(
    user && manages ? ["pz-automations", user.id, workspaceSlug, currentLocale] : null,
    automation.list,
    { shouldRetryOnError: false }
  );
  const { catalogue } = useCatalogue(manages ? { project: projectId } : null);
  const kinds = useMemo(() => new Map(catalogue?.steps.map((kind) => [kind.kind, kind])), [catalogue]);
  if (!user || !manages) return null;

  const places = [{ id: projectId, name: getProjectById(projectId)?.name ?? "" }];
  const rows = visibleRows(data ?? [], places, { search: "", place: projectId, state: "", result: "" });
  const body = () => {
    if (error) return <CouldNotLoad title={t("pz-automation:load_failed")} retry={mutate} />;
    if (!data)
      return (
        <Loader className="flex flex-col gap-3">
          <Loader.Item height="64px" />
          <Loader.Item height="64px" />
        </Loader>
      );
    if (!rows.length)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-automation:project.empty")}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    return (
      <Rows workspaceSlug={workspaceSlug} rows={rows} places={places} kinds={kinds} changed={() => void mutate()} />
    );
  };
  return (
    <section className="flex w-full flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("pz-automation:project.title")}
        description={t("pz-automation:project.about")}
        control={
          data && (
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-automation:new")}
              onClick={() => setIsMaking(true)}
            />
          )
        }
      />
      {body()}
      <Link
        className="flex w-fit items-center gap-1.5 rounded-sm text-body-xs-medium text-accent-primary hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
        href={`/${workspaceSlug}/automations/`}
      >
        <AutomationsOutline className="size-4 shrink-0" aria-hidden="true" />
        {t("pz-automation:project.all")}
      </Link>
      {isMaking && (
        <NewWindow
          workspaceSlug={workspaceSlug}
          places={places}
          initial={projectId}
          kinds={kinds}
          close={() => setIsMaking(false)}
        />
      )}
    </section>
  );
});
