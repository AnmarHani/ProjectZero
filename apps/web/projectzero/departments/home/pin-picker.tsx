// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import {
  Autocomplete,
  AutocompleteContent,
  AutocompleteEmpty,
  AutocompleteInputGroup,
  AutocompleteItem,
  AutocompleteList,
  useFilter,
} from "@makeplane/propel/components/autocomplete";
import { Icon } from "@makeplane/propel/components/icon";
import { PagesOutline, SearchOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { EPageAccess } from "@plane/types";
import type { TPage } from "@plane/types";
import { useUser } from "@/hooks/store/user";
import type { TNode } from "@/projectzero/services/place.service";
import { ProjectPageService } from "@/services/page/project-page.service";
import type { TPin } from "./service";

const pageService = new ProjectPageService();

/** The projects and lists among the places, also inside folders. */
export const projectsIn = (nodes: TNode[]): TNode[] =>
  nodes.flatMap((node) =>
    node.kind === "folder" ? projectsIn(node.children ?? []) : node.kind === "type" ? [] : [node]
  );

/** Every page of these projects that the person may open, whoever made it. A project they cannot read is left out. */
async function pagesOf(workspaceSlug: string, projects: TNode[]): Promise<TPin[]> {
  const found = await Promise.all(
    projects.map((project) =>
      pageService
        .fetchAll(workspaceSlug, project.id)
        .then((pages: TPage[]) => pages.map((page) => toPin(page, project)))
        .catch(() => [])
    )
  );
  return found.flat().filter((pin): pin is TPin => pin !== null);
}

function toPin(page: TPage, project: TNode): TPin | null {
  if (!page.id || page.archived_at) return null;
  return {
    id: page.id,
    page: {
      id: page.id,
      name: page.name ?? "",
      is_private: page.access === EPageAccess.PRIVATE,
      updated_at: page.updated_at ? String(page.updated_at) : "",
      project: { id: project.id, identifier: "", label: project.label },
    },
  };
}

type Props = {
  departmentId: string;
  places: TNode[];
  pinned: TPin[];
  onPick: (pin: TPin) => void;
};

/** Finds a page of the department's projects and lists by its name or its project's, and pins it. */
export function PinPicker({ departmentId, places, pinned, onPick }: Props) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug } = useParams<{ workspaceSlug: string }>();
  const { data: currentUser } = useUser();
  const [query, setQuery] = useState("");
  const { contains } = useFilter({ locale: currentLocale, sensitivity: "base" });
  const projects = projectsIn(places);
  const { data: pages } = useSWR(
    currentUser ? ["pz-department-pages", currentUser.id, departmentId, ...projects.map(({ id }) => id)] : null,
    () => pagesOf(workspaceSlug, projects),
    { revalidateOnFocus: false }
  );
  const taken = new Set(pinned.map(({ page }) => page.id));
  const items = (pages ?? []).filter(({ page }) => !taken.has(page.id));
  const untitled = t("pz-department-home:pins.untitled");

  return (
    <Autocomplete
      items={items}
      value={query}
      onValueChange={(value, { reason }) => setQuery(reason === "item-press" ? "" : value)}
      itemToStringValue={({ page }) => page.name || untitled}
      filter={({ page }, typed) => contains(`${page.name} ${page.project.label}`, typed)}
      autoHighlight
      openOnInputClick
    >
      <AutocompleteInputGroup
        size="md"
        icon={<Icon icon={SearchOutline} />}
        aria-label={t("pz-department-home:pins.search")}
        placeholder={t("pz-department-home:pins.search")}
        // It opens when "Pin a doc" is pressed, to be typed in.
        // oxlint-disable-next-line jsx-a11y/no-autofocus
        autoFocus
      />
      <AutocompleteContent>
        <AutocompleteEmpty>
          {pages && items.length === 0
            ? t("pz-department-home:pins.no_pages")
            : t("pz-department-home:pins.nothing_found", { query })}
        </AutocompleteEmpty>
        <AutocompleteList>
          {(pin: TPin) => (
            <AutocompleteItem key={pin.page.id} size="md" value={pin} onClick={() => onPick(pin)}>
              <Icon icon={PagesOutline} tint="tertiary" />
              <bdi className="min-w-0 flex-1 truncate">{pin.page.name || untitled}</bdi>
              <bdi className="shrink-0 text-caption-md-regular text-tertiary">{pin.page.project.label}</bdi>
            </AutocompleteItem>
          )}
        </AutocompleteList>
      </AutocompleteContent>
    </Autocomplete>
  );
}
