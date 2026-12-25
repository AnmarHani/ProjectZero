// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo } from "react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { useMember } from "@/hooks/store/use-member";
import { useLabel } from "@/hooks/store/use-label";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUser } from "@/hooks/store/user";
import { useFields } from "@/projectzero/fields/use-fields";
import { isFileType } from "@/projectzero/fields/types";
import type { TFieldType } from "@/projectzero/fields/types";
import { label as inLanguage } from "@/projectzero/i18n/label";
import type { TNode } from "@/projectzero/services/place.service";
import { useTree } from "@/projectzero/places/use-tree";
import { useConnections } from "../connections/use-connections";
import { scopeKey, type Choice, type Place } from "../model";
import { automation } from "../service";
import { useWords } from "../use-words";
import type { Names } from "./sentence";

export const GROUP = "group:";
const GROUPS = ["backlog", "unstarted", "started", "completed", "cancelled"];

export type Status = Choice & { group: string };
export type CustomField = { key: string; name: string; type: TFieldType; editable: boolean; options: Choice[] };
/** Everything that a setting can point at, as far as the reader may see it. */
export type Choices = {
  projects: Choice[];
  people: (Choice & { assignable: boolean })[];
  fields: CustomField[];
  types: Choice[];
  folders: Choice[];
  departments: Choice[];
  groups: Status[];
  statuses: (project: string | undefined) => Status[];
  labels: (project: string | undefined) => string[];
};

const useKey = () => {
  const { data: user } = useUser();
  const { currentLocale } = useTranslation();
  return (name: string, ...rest: string[]) => (user ? [name, user.id, currentLocale, ...rest] : null);
};
const once = { shouldRetryOnError: false, revalidateOnFocus: false };

/** The places whose automations the reader manages, or null while they load. */
export function usePlaces() {
  const key = useKey();
  return useSWR(key("pz-automation-places"), automation.places, { shouldRetryOnError: false });
}
export function useCatalogue(place: Place | null) {
  const key = useKey();
  const { data, error, mutate } = useSWR(
    place && key("pz-automation-steps", scopeKey(place)),
    () => automation.catalogue(place!),
    once
  );
  return { catalogue: data, error, reload: () => void mutate() };
}

/** The choices at a place, and the names of what was chosen. */
export function useChoices(place: Place) {
  const { t, currentLocale } = useWords();
  const key = useKey();
  const isOrganization = "organization" in place;
  const project = "project" in place ? place.project : undefined;
  const options = useSWR(
    isOrganization ? null : key("pz-automation-options", scopeKey(place)),
    () => automation.options(place),
    once
  );
  const { catalogue } = useCatalogue(place);
  const hasAccounts = !!catalogue?.steps.some(({ fields }) => fields.some(({ type }) => type === "connection"));
  const { data: accounts } = useConnections(hasAccounts);
  const { tree } = useTree();
  const { fields: definitions } = useFields(place);
  const {
    getUserDetails,
    workspace: { workspaceMemberIds },
  } = useMember();
  const { joinedProjectIds, getProjectById } = useProject();
  const { getProjectStates, getStateById } = useProjectState();
  const { getProjectLabels } = useLabel();
  const { data } = options;

  return useMemo(() => {
    const groups = GROUPS.map((group) => ({ id: GROUP + group, name: t(`pz-filters:state_group.${group}`), group }));
    const places = { projects: [], folders: [], types: [] } as Record<string, Choice[]>;
    const collect = (nodes: TNode[]) => {
      for (const { kind, id, label, children } of nodes) {
        places[{ folder: "folders", project: "projects", list: "projects", type: "types" }[kind]].push({
          id,
          name: label,
        });
        if (children) collect(children);
      }
    };
    if (tree) {
      collect(tree.projects);
      for (const { children } of tree.departments) collect(children);
    }
    const members = (workspaceMemberIds ?? []).flatMap((id) => {
      const person = getUserDetails(id);
      return person ? [{ id, name: person.display_name || person.email || id, assignable: true }] : [];
    });
    const people = data?.people.map((one) => ({ id: one.id, name: one.display_name, assignable: one.assignable }));
    const editable = new Map(data?.fields.map((field) => [field.key, field.editable]));
    const fields = definitions
      .filter(({ hidden_at: hidden }) => !hidden)
      .map((field) => ({
        key: field.key,
        name: inLanguage(field.name, currentLocale),
        type: field.type,
        editable: (editable.get(field.key) ?? true) && field.type !== "formula" && !isFileType(field.type),
        options: field.options
          .filter(({ archived }) => !archived)
          .map(({ id, label }) => ({ id, name: inLanguage(label, currentLocale) })),
      }));
    const projects =
      data?.projects ??
      joinedProjectIds.map((id) => ({ id, name: getProjectById(id)?.name ?? "" })).filter((p) => p.name);
    const choices: Choices = {
      projects,
      // Somebody of another project can be told, but only people of this one can be given work.
      people: people ?? members,
      fields,
      types: data?.types ?? places.types,
      folders: places.folders,
      departments: tree?.departments.map(({ id, label }) => ({ id, name: label })) ?? [],
      groups,
      statuses: (id) =>
        project && (!id || id === project) && data
          ? data.states
          : ((id ? getProjectStates(id) : undefined) ?? []).map(({ id: state, name, group }) => ({
              id: state,
              name,
              group,
            })),
      labels: (id) => ((id ?? project) ? (getProjectLabels(id ?? project) ?? []).map(({ name }) => name) : []),
    };
    const named = (list: Choice[]) => new Map(list.map((each) => [each.id, each.name]));
    const [projectNames, personNames, typeNames, statusNames] = [
      named([...places.projects, ...projects]),
      named([...members, ...(people ?? [])]),
      named([...places.types, ...(data?.types ?? [])]),
      named([...groups, ...(data?.states ?? [])]),
    ];
    const placeNames = named([...choices.folders, ...choices.departments]);
    const byKey = new Map(fields.map((field) => [field.key, field]));
    const names: Names = {
      person: (id) => personNames.get(id) ?? getUserDetails(id)?.display_name,
      project: (id) => projectNames.get(id) ?? getProjectById(id)?.name,
      place: (id) => placeNames.get(id) ?? projectNames.get(id),
      status: (id) => statusNames.get(id) ?? getStateById(id)?.name,
      field: (field) => byKey.get(field)?.name,
      type: (id) => typeNames.get(id),
      option: (field, id) => byKey.get(field)?.options.find((option) => option.id === id)?.name,
      connection: (id) => accounts?.results.find((each) => each.id === id)?.name,
    };
    return { choices, names, error: options.error as unknown, isLoading: options.isLoading };
  }, [
    t,
    currentLocale,
    data,
    options.error,
    options.isLoading,
    accounts,
    tree,
    definitions,
    project,
    workspaceMemberIds,
    joinedProjectIds,
    getUserDetails,
    getProjectById,
    getProjectStates,
    getStateById,
    getProjectLabels,
  ]);
}
/** What a drawing without a place can name: nothing that belongs to one. */
export const NO_NAMES: Names = {
  person: () => undefined,
  project: () => undefined,
  place: () => undefined,
  status: () => undefined,
  field: () => undefined,
  type: () => undefined,
  option: () => undefined,
  connection: () => undefined,
};
