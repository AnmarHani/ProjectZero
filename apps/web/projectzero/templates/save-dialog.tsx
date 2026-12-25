// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { SaveAsDialog } from "./save-as/save-as-dialog";

/** The dialog "Save as template", once for every page behind sign-in. */
export const ProjectZeroSaveAsTemplateRoot = observer(function ProjectZeroSaveAsTemplateRoot() {
  const { saveAsTemplate } = useProjectZero();
  const { source } = saveAsTemplate;
  if (!source) return null;
  return <SaveAsDialog key={`${source.kind}:${source.id}`} source={source} onClose={saveAsTemplate.close} />;
});
