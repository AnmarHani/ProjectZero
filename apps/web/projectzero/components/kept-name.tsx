// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { WORKSPACE_LABELS } from "@plane/constants";
import { useLabel } from "@/hooks/store/use-label";
import { useProjectState } from "@/hooks/store/use-project-state";
import { isArabic } from "@/projectzero/i18n/literal";
import { labelName, stateName } from "@/projectzero/i18n/state-name";

type TKept = { kind: "state" | "label"; id: string | null | undefined; name: string };

/** For the history, the inbox and the charts, where Plane's server sends the name of a state or a label and its ID. An
 *  Arabic reader sees the Arabic name that it has now, as long as it exists. */
export function useKeptNames(hasLabels: boolean) {
  const { workspaceSlug } = useParams();
  const { getStateById } = useProjectState();
  const { getLabelById, fetchWorkspaceLabels, workspaceLabels } = useLabel();
  // The states of all projects are always there, the labels only on some pages.
  const slug = hasLabels && isArabic() && !workspaceLabels && workspaceSlug?.toString();
  useSWR(slug ? WORKSPACE_LABELS(slug) : null, slug ? () => fetchWorkspaceLabels(slug) : null, {
    revalidateIfStale: false,
    revalidateOnFocus: false,
  });
  return useCallback(
    ({ kind, id, name }: TKept) =>
      kind === "state"
        ? stateName({ name, name_ar: getStateById(id)?.name_ar })
        : labelName({ name, name_ar: getLabelById(id ?? "")?.name_ar }),
    // The last one, because the chart asks again when the labels are there.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
    [getStateById, getLabelById, workspaceLabels]
  );
}

export const KeptName = observer(function KeptName(props: TKept) {
  return <>{useKeptNames(props.kind === "label")(props)}</>;
});
