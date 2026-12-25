// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import useSWR from "swr";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { Button } from "@makeplane/propel/components/button";
import { AnalyticsOutline, ProjectsOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useProject } from "@/hooks/store/use-project";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { requestHref } from "@/projectzero/components/requests/detail/which-item";
import { DRAWINGS } from "@/projectzero/pictures/drawings";
import { Picture } from "@/projectzero/pictures/picture";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { setupService } from "@/projectzero/services/setup.service";
import { useReloadAccess } from "@/projectzero/store/use-access";
import { Choice } from "../guide/choice";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";
import { StepLoader } from "../guide/step-loader";

/** Something to try the app with, which goes again as a whole. */
export function ExampleStep({ slug, nav }: TStepProps) {
  const { t } = useTranslation();
  const reloadAccess = useReloadAccess();
  const { fetchProjects } = useProject();
  const { data, error, mutate } = useSWR("pz-setup-example", setupService.example, { revalidateOnFocus: false });
  const [isWanted, setIsWanted] = useState(true);
  const [isRemoving, setIsRemoving] = useState(false);
  const [isBusy, setIsBusy] = useState(false);

  if (error) return <CouldNotLoad title={t("pz-setup:could_not_load")} retry={mutate} />;
  if (data === undefined) return <StepLoader />;

  const reload = () => Promise.all([reloadAccess(), fetchProjects(slug)]);
  const add = async () => {
    if (data || !isWanted) return true;
    await mutate(await setupService.addExample(), { revalidate: false });
    await reload();
    // Stays, so that the links to it can be seen.
    return false;
  };
  const remove = async () => {
    setIsBusy(true);
    try {
      await setupService.removeExample();
      await mutate(null, { revalidate: false });
      await reload();
    } catch (refusal) {
      setToast({
        type: "error",
        title: t("pz-setup:steps.example.not_removed"),
        message: (refusal as TPzError).message || t("pz-settings:try_again"),
      });
    }
    setIsBusy(false);
    setIsRemoving(false);
  };

  return (
    <StepFrame
      nav={nav}
      title={t("pz-setup:steps.example.title")}
      about={t(data ? "pz-setup:steps.example.there" : "pz-setup:steps.example.about")}
      onContinue={add}
      continueLabel={!data && isWanted ? t("pz-setup:steps.example.add") : undefined}
      stage={<Picture label={t("pz-setup:steps.example.picture")}>{DRAWINGS.board()}</Picture>}
    >
      {data ? (
        <div className="flex flex-col items-start gap-4">
          {data.project && (
            <AnchorButton
              variant="primary"
              size="lg"
              label={t("pz-setup:steps.example.project")}
              render={<Link href={`/${slug}/projects/${data.project}/issues/`} />}
            />
          )}
          {data.dashboard && (
            <AnchorButton
              variant="primary"
              size="lg"
              label={t("pz-setup:steps.example.dashboard")}
              render={<Link href={`/${slug}/dashboards/${data.dashboard}/`} />}
            />
          )}
          {data.request && (
            <AnchorButton
              variant="primary"
              size="lg"
              label={t("pz-setup:steps.example.request")}
              render={<Link href={requestHref(slug, data.request)} />}
            />
          )}
          <Button
            variant="secondary"
            size="lg"
            stretch="auto"
            label={t("pz-setup:steps.example.remove")}
            onClick={() => setIsRemoving(true)}
          />
        </div>
      ) : (
        <div role="radiogroup" aria-label={t("pz-setup:steps.example.title")} className="flex flex-col gap-3">
          <Choice
            kind="one"
            icon={<AnalyticsOutline className="size-5 shrink-0 text-secondary" />}
            title={t("pz-setup:steps.example.with")}
            text={t("pz-setup:steps.example.with_about")}
            isChosen={isWanted}
            onChoose={() => setIsWanted(true)}
          />
          <Choice
            kind="one"
            icon={<ProjectsOutline className="size-5 shrink-0 text-secondary" />}
            title={t("pz-setup:steps.example.empty")}
            text={t("pz-setup:steps.example.empty_about")}
            isChosen={!isWanted}
            onChoose={() => setIsWanted(false)}
          />
        </div>
      )}
      <ConfirmDialog
        isOpen={isRemoving}
        variant="danger"
        title={t("pz-setup:steps.example.remove_title")}
        content={t("pz-setup:steps.example.remove_about")}
        primaryButtonText={{
          default: t("pz-setup:steps.example.remove"),
          loading: t("pz-setup:steps.example.remove"),
        }}
        isSubmitting={isBusy}
        handleClose={() => setIsRemoving(false)}
        handleSubmit={() => void remove()}
      />
    </StepFrame>
  );
}
