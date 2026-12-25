// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { useSWRConfig } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { MenuItem } from "@makeplane/propel/components/menu";
import { AddOutline, CopyOutline, DeleteOutline, EditOutline, TextOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { dashboardService } from "../dashboard.service";
import type { TCardMenuProps, TToolbarProps } from "../extensions";
import { place } from "../grid/layout";
import type { TDashboard } from "../types";
import { useDashboardEditor } from "./context";

/** "Add widget" opens the editor, which starts with what the person wants to see. */
export function AddWidgetToolbar({ dashboard }: TToolbarProps) {
  const { t } = useTranslation();
  const editor = useDashboardEditor();
  if (!dashboard.can_edit || !editor) return null;

  return (
    <>
      <div className="hidden sm:flex">
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          icon={<Icon icon={AddOutline} />}
          label={t("pz-dashboards:editor.add_widget")}
          disabled={editor.isEditorOpen}
          onClick={() => editor.openAdd()}
        />
      </div>
      <div className="flex sm:hidden">
        <IconButton
          variant="primary"
          size="md"
          aria-label={t("pz-dashboards:editor.add_widget")}
          icon={<Icon icon={AddOutline} />}
          disabled={editor.isEditorOpen}
          onClick={() => editor.openAdd()}
        />
      </div>
    </>
  );
}

/** "Edit widget" menu item inside a widget's menu, shown only to editors. */
export function EditWidgetMenuItem({ dashboard, card }: TCardMenuProps) {
  const { t } = useTranslation();
  const editor = useDashboardEditor();
  if (!dashboard.can_edit || !editor) return null;

  return (
    <MenuItem
      icon={<Icon icon={EditOutline} />}
      label={t("pz-dashboards:editor.edit_widget")}
      onClick={() => editor.openEdit(card)}
    />
  );
}

/** "Duplicate" menu item inside a widget's menu, placing a copy in the next open grid slot. */
export function DuplicateWidgetMenuItem({ dashboard, card }: TCardMenuProps) {
  const { t } = useTranslation();
  const { mutate } = useSWRConfig();
  const editor = useDashboardEditor();
  const [isCopying, setIsCopying] = useState(false);
  if (!dashboard.can_edit || !editor) return null;

  const duplicate = async () => {
    setIsCopying(true);
    try {
      const layout = place(
        dashboard.cards.map(({ id, layout: cells }) => ({ id, ...cells })),
        card.layout.w,
        card.layout.h
      );
      const copy = await dashboardService.addCard(dashboard.id, {
        kind: card.kind,
        title: card.title,
        spec: card.spec,
        layout,
      });
      const next: TDashboard = { ...dashboard, version: dashboard.version + 1, cards: [...dashboard.cards, copy] };
      void editor.mutateDashboard(next, { revalidate: false });
      editor.rememberUndo(() => dashboardService.deleteCard(dashboard.id, copy.id));
      void mutate((key) => Array.isArray(key) && key[0] === "pz-dashboards");
    } catch (refusal) {
      setToast({
        type: "error",
        title: (refusal as TPzError).message || t("pz-dashboards:editor.duplicate_failed"),
      });
    } finally {
      setIsCopying(false);
    }
  };

  return (
    <MenuItem
      icon={<Icon icon={CopyOutline} />}
      label={t("pz-dashboards:editor.duplicate_widget")}
      disabled={isCopying}
      onClick={() => void duplicate()}
    />
  );
}

/** "Delete widget" menu item inside a widget's menu; the page renders the confirmation dialog. */
export function DeleteWidgetMenuItem({ dashboard, card }: TCardMenuProps) {
  const { t } = useTranslation();
  const editor = useDashboardEditor();
  if (!dashboard.can_edit || !editor) return null;

  return (
    <MenuItem
      variant="danger"
      icon={<Icon icon={DeleteOutline} />}
      label={t("pz-dashboards:editor.delete_widget")}
      onClick={() => editor.requestDelete(card)}
    />
  );
}

export function CaptionWidgetMenuItem({ dashboard, card }: TCardMenuProps) {
  const { t } = useTranslation();
  const editor = useDashboardEditor();
  if (!dashboard.can_edit || !editor) return null;
  return (
    <MenuItem
      icon={<Icon icon={TextOutline} />}
      disabled={editor.isEditorOpen}
      label={t("pz-dashboards:presets.caption")}
      onClick={() =>
        editor.openAdd("text", {
          title: "",
          spec: { text: `{{dashboard}} · {{today}}\n${t("pz-dashboards:presets.value")} {{widget:${card.id}}}` },
        })
      }
    />
  );
}
