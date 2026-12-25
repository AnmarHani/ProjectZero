// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useParams } from "react-router";
import { CreateProjectModal } from "@/components/project/create-project-modal";
import type { TRun, TTemplate } from "@/projectzero/services/template.service";

/** Starting in the library and picking a template from the New project window open the same editable form. */
export function ProjectTemplateWindow({
  template,
  onClose,
  onUsed,
}: {
  template: TTemplate;
  onClose: () => void;
  onUsed?: (run: TRun) => void;
}) {
  const { workspaceSlug = "" } = useParams();
  return (
    <CreateProjectModal
      isOpen
      workspaceSlug={workspaceSlug}
      templateId={template.id}
      onClose={onClose}
      onUsed={onUsed}
    />
  );
}
