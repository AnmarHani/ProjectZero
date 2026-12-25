// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams } from "next/navigation";
import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { FolderOutline, ProjectsOutline } from "@makeplane/propel/icons";
import { Logo } from "@plane/blocks/emoji-icon-picker";
import { useProject } from "@/hooks/store/use-project";
import type { TNode } from "@/projectzero/services/place.service";

/** Request types have a list of their own above. A folder that holds nothing else is left out with them. */
export const withoutTypes = (nodes: TNode[]): TNode[] =>
  nodes.flatMap((node) => {
    if (node.kind === "type") return [];
    if (!node.children?.length) return [node];
    const children = withoutTypes(node.children);
    return children.length ? [{ ...node, children }] : [];
  });

/** The department's folders, projects and lists that the reader may open, in the sidebar's order. */
export function PlaceList({ nodes }: { nodes: TNode[] }) {
  return (
    <ul className="flex flex-col">
      {nodes.map((node) => (
        <li key={node.id}>
          {node.kind === "folder" ? (
            <>
              <div className="flex min-h-9 items-center gap-2 px-page-x text-body-xs-medium text-secondary">
                <Icon icon={FolderOutline} tint="tertiary" />
                <bdi className="min-w-0 truncate">{node.label}</bdi>
              </div>
              {!!node.children?.length && (
                <div className="ms-5 border-s border-subtle">
                  <PlaceList nodes={node.children} />
                </div>
              )}
            </>
          ) : (
            <PlaceLink node={node} />
          )}
        </li>
      ))}
    </ul>
  );
}

const PlaceLink = observer(function PlaceLink({ node }: { node: TNode }) {
  const { workspaceSlug } = useParams();
  const { getProjectById } = useProject();
  const logo = getProjectById(node.id)?.logo_props;
  return (
    <Link
      href={`/${workspaceSlug}/projects/${node.id}/issues`}
      className="flex min-h-9 items-center gap-2 px-page-x text-body-xs-medium text-primary outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset"
    >
      {logo ? (
        // Some icons are drawn by a word, which nobody should hear.
        <span aria-hidden="true" className="inline-flex shrink-0">
          <Logo logo={logo} size={16} />
        </span>
      ) : (
        <Icon icon={ProjectsOutline} tint="tertiary" />
      )}
      <bdi className="min-w-0 truncate">{node.label}</bdi>
    </Link>
  );
});
