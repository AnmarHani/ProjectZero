// SPDX-License-Identifier: AGPL-3.0-only

import { useParams } from "next/navigation";
import { useFields } from "@/projectzero/fields/use-fields";

/**
 * The fields that a page of work items can show: those of its project, or those of the organization on a page with the
 * items of many projects. Who may not ask is told "not found", which means that there are none for them.
 */
export const usePageFields = () => {
  const { projectId } = useParams();
  const found = useFields(projectId ? { project: projectId.toString() } : { organization: true });
  return { ...found, error: found.error?.code === "not_found" ? undefined : found.error };
};
