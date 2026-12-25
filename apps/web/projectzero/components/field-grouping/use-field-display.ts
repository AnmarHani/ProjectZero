/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef } from "react";
import { useParams } from "next/navigation";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { IIssueDisplayFilterOptions } from "@plane/types";
import { useUser } from "@/hooks/store/user";
import type { IssueActions } from "@/hooks/use-issues-actions";
import { getVisibleFieldTypes } from "@/projectzero/filters/visible-fields";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { affectsDisplay, displayFieldKeys, visibleDisplay } from "./options";

export function useFieldDisplay(display: IIssueDisplayFilterOptions | undefined) {
  const { data } = useUser();
  const { projectId } = useParams();
  return visibleDisplay(display, getVisibleFieldTypes(data?.id, projectId?.toString()));
}

/** Hold the first query until the reader's field definitions arrive. Never edit the saved view. */
export function useFieldDisplayReady(display: IIssueDisplayFilterOptions | undefined, ready: boolean, view: string) {
  const { t } = useTranslation();
  const visible = useFieldDisplay(display);
  const notified = useRef<string | undefined>(undefined);
  const usesFields = displayFieldKeys(display).length > 0;
  const missing = usesFields && ready && visible !== display;
  useEffect(() => {
    if (!missing || notified.current === view) return;
    notified.current = view;
    setToast({ type: "warning", title: t("common.warning"), message: t("pz-filters:unavailable_display") });
  }, [missing, view, t]);
  return !usesFields || ready;
}

/** A cell, peek panel or modal can change the active sort or group while the view stays open. */
export function useFieldRefresh(
  display: IIssueDisplayFilterOptions | undefined,
  fetchIssues: IssueActions["fetchIssues"],
  viewId: string | undefined,
  canGroup: boolean,
  perPageCount: number
) {
  const { fieldValues } = useProjectZero();
  const { t } = useTranslation();
  useEffect(() => {
    return fieldValues.onSaved((ids) => {
      if (!affectsDisplay(display, ids)) return;
      void fetchIssues("mutation", { canGroup, perPageCount }, viewId).catch((error: unknown) => {
        console.error("Could not reload work items after saving fields", error);
        setToast({ type: "warning", title: t("pz-filters:refresh_failed") });
      });
    });
  }, [display, fieldValues, fetchIssues, canGroup, perPageCount, viewId, t]);
}
