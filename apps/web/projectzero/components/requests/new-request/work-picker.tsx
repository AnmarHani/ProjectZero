// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import { usePathname } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { ChevronDownOutline, HierarchyOutline, LockOutline, ProjectsOutline } from "@makeplane/propel/icons";
import { Logo } from "@plane/blocks/emoji-icon-picker";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import type { TLogoProps } from "@plane/types";
import { useProject } from "@/hooks/store/use-project";
import { label } from "@/projectzero/i18n/label";
import { ProjectZeroFromTemplate } from "@/projectzero/templates/from-template";
import { useRequestForm } from "./use-new-request";
import type { TWanted } from "./use-new-request";
import type { TNewWork } from "./use-new-work";
import { useRequestTypes } from "./use-request-types";

type TGroupKey = "projects" | "requests" | "personal";

type TOption = {
  id: string;
  group: TGroupKey;
  name: string;
  /** The second line. */
  about?: string;
  icon: ReactNode;
  /** What the search looks at, if it is more than the name. */
  words?: string;
};

const PERSONAL = "personal";

const TypeIcon = ({ logo, size }: { logo: TLogoProps; size: number }) => (
  <span className="grid size-4 shrink-0 place-items-center" aria-hidden="true">
    <Logo logo={logo} size={size} />
  </span>
);

const ProjectIcon = ({ logo, size }: { logo: TLogoProps | undefined; size: number }) =>
  logo?.in_use ? (
    <TypeIcon logo={logo} size={size} />
  ) : (
    <ProjectsOutline className="size-4 shrink-0" aria-hidden="true" />
  );

/** What a chip of Plane's window shows: an icon, a name and the sign that it opens. */
const Chip = ({ icon, name }: { icon?: ReactNode; name: string }) => (
  <>
    {icon}
    <span className="min-w-0 grow truncate text-start">{name}</span>
    <ChevronDownOutline className="size-2.5 shrink-0 text-placeholder" aria-hidden="true" />
  </>
);

type Props = {
  work: TNewWork;
  projectId: string | null;
  onProject: (projectId: string) => void;
  allowedProjectIds: string[];
  tabIndex?: number;
};

/**
 * Plane's project chip, which also lists the request types and the personal task. A request has a second chip, and a
 * project the chip "From template".
 */
export const ProjectZeroWorkPicker = observer(function ProjectZeroWorkPicker(props: Props) {
  const { work, projectId, onProject, allowedProjectIds } = props;
  const { t, currentLocale } = useTranslation();
  const pathname = usePathname();
  const { joinedProjectIds, getProjectById } = useProject();
  const { data: departments, error, mutate } = useRequestTypes();

  const { choice, choose } = work;
  // Plane numbers the fields of its form. Ours follow one another as they stand.
  const tabIndex = choice.kind === "project" ? props.tabIndex : undefined;
  const wanted: TWanted = choice.kind === "request" ? choice : {};
  const { data: request, error: lost } = useRequestForm(wanted, work.windowId);
  const typeId = wanted.typeId ?? request?.id;
  const here = departments?.find(({ types }) => types.some(({ id }) => id === typeId));
  const type = here?.types.find(({ id }) => id === typeId) ?? request;
  const department = here?.department ?? request?.department;
  const project = projectId ? getProjectById(projectId) : undefined;
  const nameOf = (named: Parameters<typeof label>[0]) => label(named, currentLocale);

  const projects = joinedProjectIds
    .map((id) => getProjectById(id))
    .filter((each) => !!each && !each.archived_at && allowedProjectIds.includes(each.id));
  const options: Record<TGroupKey, TOption[]> = {
    // The chosen one first, as Plane does it.
    projects: sortBy(projects, [(each) => each?.id !== projectId, "sort_order"]).flatMap((each) =>
      each
        ? {
            id: each.id,
            group: "projects",
            name: each.name,
            words: `${each.name} ${each.identifier}`,
            icon: <ProjectIcon logo={each.logo_props} size={16} />,
          }
        : []
    ),
    requests: (departments ?? []).flatMap((group) =>
      group.types.map((each) => ({
        id: each.id,
        group: "requests",
        name: nameOf(each.name),
        about: t(`pz-new-request:${each.for_you ? "approvals" : "approvals_for_others"}`, {
          department: nameOf(group.department.name),
          n: each.steps,
        }),
        words: [each.name, group.department.name].flatMap(({ en, ar }) => [en, ar]).join(" "),
        icon: <TypeIcon logo={each.icon} size={16} />,
      }))
    ),
    personal: [
      {
        id: PERSONAL,
        group: "personal",
        name: t("pz-new-request:personal.name"),
        about: t("pz-new-request:personal.about"),
        icon: <LockOutline className="size-4 shrink-0" aria-hidden="true" />,
      },
    ],
  };
  // The list starts with what belongs to the page the person is on.
  const isRequestsFirst =
    choice.kind === "none" || /\/(departments|requests|to-resolve|approvals)(\/|$)/.test(pathname);
  const first: TGroupKey = pathname.includes("/personal-tasks")
    ? "personal"
    : isRequestsFirst
      ? "requests"
      : "projects";
  const groups = sortBy(["projects", "requests", "personal"] as const, (group) => group !== first);
  const all = groups.flatMap((group) => options[group]);

  const pick = (id: string) => {
    if (!id) return;
    if (id === PERSONAL) choose({ kind: "personal" });
    else if (options.projects.some((option) => option.id === id)) {
      choose({ kind: "project" });
      onProject(id);
    } else choose({ kind: "request", typeId: id });
  };

  const [opensItself] = useState(choice.kind === "none");
  const [isOpen, setIsOpen] = useState(false);
  useEffect(() => {
    if (!opensItself) return;
    // After the window has taken the focus, so that the list gives it back to the window.
    const timer = setTimeout(() => setIsOpen(true), 50);
    return () => clearTimeout(timer);
  }, [opensItself]);

  const chip = () => {
    switch (choice.kind) {
      case "project":
        return <Chip icon={<ProjectIcon logo={project?.logo_props} size={14} />} name={project?.name ?? ""} />;
      case "personal":
        return (
          <Chip
            icon={<LockOutline className="size-3.5 shrink-0" aria-hidden="true" />}
            name={t("pz-new-request:personal.name")}
          />
        );
      case "request":
        if (lost && !department) return <Chip name={t("pz-new-request:choose")} />;
        return (
          <Chip
            icon={<HierarchyOutline className="size-3.5 shrink-0" aria-hidden="true" />}
            name={department ? nameOf(department.name) : "…"}
          />
        );
      default:
        return <Chip name={t("pz-new-request:choose")} />;
    }
  };

  const chosen = { project: projectId, personal: PERSONAL, request: typeId, none: null }[choice.kind];
  // A request stays what it was begun as.
  const isFixed = !!work.busy || (!!wanted.requestId && !lost);

  return (
    <>
      <Select<TOption>
        getValues={() => all}
        value={all.find(({ id }) => id === chosen) ?? null}
        onChange={pick}
        getOptionValue={(option) => option.id}
        getOptionLabel={(option) => option.name}
        getOptionSearchText={(option) => option.words ?? option.name}
        getOptionDescription={(option) => option.about}
        getOptionIcon={(option) => option.icon}
        getOptionGroup={(option) => t(`pz-new-request:groups.${option.group}`)}
        // Read out before the choice.
        placeholder={
          choice.kind === "none"
            ? t("pz-new-request:choose")
            : choice.kind === "request" && department
              ? nameOf(department.name)
              : ""
        }
        searchPlaceholder={t(work.hasProjects ? "pz-new-request:search" : "pz-new-request:search_types")}
        emptyMessage={(query) => t("pz-new-request:nothing_found", { query })}
        footer={
          error && !departments ? (
            <div role="alert" className="flex items-center justify-between gap-2 px-3 py-2">
              <span className="text-caption-md-regular text-tertiary">{t("pz-new-request:types_failed")}</span>
              <Button
                variant="secondary"
                size="xs"
                stretch="auto"
                label={t("common.retry")}
                onClick={() => void mutate()}
              />
            </div>
          ) : undefined
        }
        pinSelected={false}
        // Otherwise left to itself, because a list that is told when to open loses its place in Plane's order of Tab.
        open={opensItself ? isOpen : undefined}
        onOpenChange={setIsOpen}
        disabled={isFixed}
      >
        <Select.Trigger variant="pill-md" tabIndex={tabIndex} disabled={isFixed}>
          {chip()}
        </Select.Trigger>
      </Select>
      {choice.kind === "project" && <ProjectZeroFromTemplate work={work} projectId={projectId} />}
      {choice.kind === "request" && type && (
        <Select<TOption>
          getValues={() => options.requests.filter(({ id }) => here?.types.some((each) => each.id === id))}
          value={options.requests.find(({ id }) => id === typeId) ?? null}
          onChange={pick}
          getOptionValue={(option) => option.id}
          getOptionLabel={(option) => option.name}
          getOptionSearchText={(option) => option.words ?? option.name}
          getOptionIcon={(option) => option.icon}
          placeholder={t("pz-new-request:type")}
          showSearch={(here?.types.length ?? 0) > 7}
          pinSelected={false}
          disabled={isFixed}
        >
          <Select.Trigger variant="pill-md" tabIndex={tabIndex} disabled={isFixed}>
            <Chip icon={<TypeIcon logo={type.icon} size={14} />} name={nameOf(type.name)} />
          </Select.Trigger>
        </Select>
      )}
    </>
  );
});
