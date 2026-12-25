/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import { Dialog, DialogContent } from "@makeplane/propel/components/dialog"; // PROJECTZERO-PATCH(WT4): the content is ours
import { getAssetIdFromUrl, checkURLValidity } from "@plane/utils";
// plane ui
// helpers
// plane web components
import { CreateProjectForm } from "@/components/projects/create/root";
// plane web types
import type { TProject } from "@plane/types";
// services
import { FileService } from "@/services/file.service";
// PROJECTZERO-PATCH(W5) begin
import { useAppRouter } from "@/hooks/use-app-router";
import { startOf, useProjectWords } from "@/projectzero/places/new-project";
import type { TNewPlace } from "@/projectzero/services/place.service";
// PROJECTZERO-PATCH(W5) end
import type { TRun } from "@/projectzero/services/template.service"; // PROJECTZERO-PATCH(WT4)
const fileService = new FileService();
import { ProjectFeatureUpdate } from "./project-feature-update";

type Props = {
  isOpen: boolean;
  onClose: () => void;
  setToFavorite?: boolean;
  workspaceSlug: string;
  data?: Partial<TProject>;
  templateId?: string;
  onUsed?: (run: TRun) => void; // PROJECTZERO-PATCH(WT4)
  place?: TNewPlace; // PROJECTZERO-PATCH(W5): where it is made, and whether it is a list
};

enum EProjectCreationSteps {
  CREATE_PROJECT = "CREATE_PROJECT",
  FEATURE_SELECTION = "FEATURE_SELECTION",
}

export function CreateProjectModal(props: Props) {
  const { isOpen, onClose, setToFavorite = false, workspaceSlug, data, templateId, place } = props;
  // PROJECTZERO-PATCH(W5) begin
  const router = useAppRouter();
  const words = useProjectWords(place);
  // PROJECTZERO-PATCH(W5) end
  // states
  const [submitting, setSubmitting] = useState(false); // PROJECTZERO-PATCH(WT4)
  const [currentStep, setCurrentStep] = useState<EProjectCreationSteps>(EProjectCreationSteps.CREATE_PROJECT);
  const [createdProjectId, setCreatedProjectId] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      setCurrentStep(EProjectCreationSteps.CREATE_PROJECT);
      setCreatedProjectId(null);
    }
  }, [isOpen]);

  const handleNextStep = (projectId: string) => {
    if (!projectId) return;
    // PROJECTZERO-PATCH(W5) begin: a list has no cycles and modules to switch on
    if (place?.kind === "list") {
      onClose();
      router.push(`/${workspaceSlug}/projects/${projectId}/issues`);
      return;
    }
    // PROJECTZERO-PATCH(W5) end
    setCreatedProjectId(projectId);
    setCurrentStep(EProjectCreationSteps.FEATURE_SELECTION);
  };

  const handleCoverImageStatusUpdate = async (projectId: string, coverImage: string) => {
    if (!checkURLValidity(coverImage)) {
      await fileService.updateBulkProjectAssetsUploadStatus(workspaceSlug, projectId, projectId, {
        asset_ids: [getAssetIdFromUrl(coverImage)],
      });
    }
  };

  return (
    <Dialog
      open={isOpen}
      disablePointerDismissal
      onOpenChange={(open) => {
        if (!open && !submitting) onClose(); // PROJECTZERO-PATCH(WT4)
      }}
    >
      {/* PROJECTZERO-PATCH(WT4): "From template" */}
      <DialogContent size="lg" aria-label={words.create /* PROJECTZERO-PATCH(W5) */}>
        {isOpen && currentStep === EProjectCreationSteps.CREATE_PROJECT && (
          <div className="flex min-h-0 flex-1 flex-col overflow-y-auto">
            <CreateProjectForm
              setToFavorite={setToFavorite}
              workspaceSlug={workspaceSlug}
              onClose={onClose}
              updateCoverImageStatus={handleCoverImageStatusUpdate}
              handleNextStep={handleNextStep}
              data={{ ...data, ...(place && startOf(place)) }} // PROJECTZERO-PATCH(W5)
              // PROJECTZERO-PATCH(WT4) begin
              templateId={templateId}
              place={place}
              onUsed={props.onUsed}
              onSubmitting={setSubmitting}
              // PROJECTZERO-PATCH(WT4) end
            />
          </div>
        )}
        {currentStep === EProjectCreationSteps.FEATURE_SELECTION && (
          <ProjectFeatureUpdate projectId={createdProjectId} workspaceSlug={workspaceSlug} onClose={onClose} />
        )}
      </DialogContent>
    </Dialog>
  );
}
