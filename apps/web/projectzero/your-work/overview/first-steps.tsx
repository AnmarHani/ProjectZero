// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import Link from "next/link";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { TextButton } from "@makeplane/propel/components/text-button";
import {
  MembersOutline,
  ProjectsOutline,
  SettingsOutline,
  TickCircleFilled,
  UserOutline,
} from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { useLocalStorage } from "@plane/hooks";
import { useTranslation } from "@plane/i18n";
import { useCommandPalette } from "@/hooks/store/use-command-palette";
import { useProject } from "@/hooks/store/use-project";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUser } from "@/hooks/store/user";
import { SetupReminder } from "@/projectzero/setup/guide/reminder";
import { useSetupGuide } from "@/projectzero/setup/guide/use-setup-guide";
import { Panel } from "../panel";
import type { TOverviewProps } from "./overview";

/** The steps Plane's Home offers a beginner, as far as the person may take them, until all are done or put away. */
export const FirstSteps = observer(function FirstSteps({ workspaceSlug }: TOverviewProps) {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { joinedProjectIds, loader } = useProject();
  const { currentWorkspace } = useWorkspace();
  const { toggleCreateProjectModal } = useCommandPalette();
  const { data: guide, error, isTheirs, me, can, mutate } = useSetupGuide();
  const { storedValue, setValue } = useLocalStorage(`pz-first-steps-${currentUser?.id}`, {
    isHidden: false,
    hasSeenSettings: false,
  });

  // Who runs the organization sets that up first, and the same things are asked there.
  if (isTheirs && !guide && !error) return null;
  if (guide && !guide.hidden && guide.steps.some(({ state }) => state !== "done"))
    return (
      <SetupReminder slug={workspaceSlug} guide={guide} onChange={(next) => mutate(next, { revalidate: false })} />
    );

  const hasProjects = joinedProjectIds.length > 0;
  const hasColleagues = (currentWorkspace?.total_members ?? 0) > 1;
  if (!me || loader !== "loaded" || !storedValue || storedValue.isHidden || (hasProjects && hasColleagues)) return null;

  const steps = [
    {
      key: "profile",
      icon: UserOutline,
      isDone: !!currentUser?.avatar_url,
      href: "/settings/profile/general/",
    },
    can("org.settings.manage") && {
      key: "organization",
      icon: SettingsOutline,
      isDone: storedValue.hasSeenSettings,
      href: `/${workspaceSlug}/settings/`,
      onClick: () => setValue({ ...storedValue, hasSeenSettings: true }),
    },
    can("org.people.manage") && {
      key: "people",
      icon: MembersOutline,
      isDone: hasColleagues,
      href: `/${workspaceSlug}/settings/members/`,
    },
    can("org.project.create") && {
      key: "project",
      icon: ProjectsOutline,
      isDone: hasProjects,
      onClick: () => toggleCreateProjectModal(true),
    },
  ].filter((step) => !!step);
  if (steps.every(({ isDone }) => isDone)) return null;

  return (
    <Panel
      title={t("pz-your-work:first_steps.title")}
      action={
        <TextButton
          variant="secondary"
          size="md"
          label={t("pz-your-work:first_steps.hide")}
          onClick={() => setValue({ ...storedValue, isHidden: true })}
        />
      }
    >
      <ul>
        {steps.map(({ key, icon: StepIcon, isDone, href, onClick }) => {
          const action = t(`pz-your-work:first_steps.${key}.action`);
          return (
            <li key={key} className="border-b border-subtle last:border-b-0">
              <Row className="flex items-center gap-3 py-3">
                <StepIcon className="size-4 shrink-0 text-tertiary" aria-hidden="true" />
                <div className="min-w-0 flex-1">
                  <p className="text-body-xs-medium text-primary">{t(`pz-your-work:first_steps.${key}.title`)}</p>
                  <p className="text-caption-md-regular text-tertiary">{t(`pz-your-work:first_steps.${key}.text`)}</p>
                </div>
                {isDone ? (
                  <TickCircleFilled
                    role="img"
                    aria-label={t("pz-your-work:first_steps.done")}
                    className="size-4 shrink-0 text-success-primary"
                  />
                ) : href ? (
                  <AnchorButton
                    variant="primary"
                    size="md"
                    label={action}
                    onClick={onClick}
                    render={<Link href={href} />}
                  />
                ) : (
                  <TextButton variant="primary" size="md" label={action} onClick={onClick} />
                )}
              </Row>
            </li>
          );
        })}
      </ul>
    </Panel>
  );
});
