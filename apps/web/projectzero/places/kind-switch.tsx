// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";
import { useProject } from "@/hooks/store/use-project";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { placeService } from "@/projectzero/services/place.service";
import { useAccess } from "@/projectzero/store/use-access";
import { nodeOf } from "./tree";
import { useTree } from "./use-tree";

export function usePlaceKind(projectId: string) {
  const { tree } = useTree();
  const kind = tree && nodeOf(tree, projectId)?.kind;
  return kind === "project" || kind === "list" ? kind : undefined;
}

type Props = { workspaceSlug: string; projectId: string };

export const ProjectZeroKindSwitch = observer(function ProjectZeroKindSwitch({ workspaceSlug, projectId }: Props) {
  const { t } = useTranslation();
  const { can } = useAccess();
  const { tree, reload } = useTree();
  const { fetchProjectDetails } = useProject();
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const kind = tree && nodeOf(tree, projectId)?.kind;
  if ((kind !== "list" && kind !== "project") || !can("project.manage", { project: projectId })) return null;
  const target = kind === "list" ? "project" : "list";

  const convert = async () => {
    if (pending) return;
    setPending(true);
    setMessage("");
    try {
      await placeService.changeKind(projectId, target);
    } catch (error) {
      setMessage((error as TPzError).message || t("pz-common:try_again"));
      setPending(false);
      return;
    }
    try {
      await Promise.all([reload(), fetchProjectDetails(workspaceSlug, projectId)]);
      setToast({ type: "success", title: t(`pz-places:kindChange.now_${target}`) });
    } catch {
      setMessage(t("pz-places:kindChange.refresh"));
    } finally {
      setPending(false);
    }
  };

  return (
    <SettingsBoxedControlItem
      className="mb-4"
      title={t(`pz-places:kindChange.${kind}`)}
      description={t(`pz-places:kindChange.about_${kind}`)}
      control={
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          disabled={pending}
          label={t(`pz-places:kindChange.to_${target}`)}
          onClick={() => void convert()}
        />
      }
      footer={
        message ? (
          <p role="alert" className="text-danger text-body-xs-regular">
            {message}
          </p>
        ) : undefined
      }
    />
  );
});
