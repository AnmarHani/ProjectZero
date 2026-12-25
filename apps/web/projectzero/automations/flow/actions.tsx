// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

// What can be done with steps, for the keys, the menu of a step and the one of the right mouse button.

import type { ComponentType, ReactNode, SVGProps } from "react";
import { Icon, type IconGlyph } from "@makeplane/propel/components/icon";
import { Shortcut } from "@makeplane/propel/components/shortcut";
import {
  AddOutline,
  BoxesOutline,
  CopyOutline,
  DeleteOutline,
  EditOutline,
  PlayOutline,
  SettingsOutline,
  ToggleOffOutline,
  ToggleOnOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { formatShortcutForDisplay } from "@/components/power-k/ui/modal/command-item-shortcut-badge";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { spotAfter, stepOf } from "./graph";
import { useFlowStore } from "./store";

export type Action = {
  key: string;
  label: string;
  icon: IconGlyph;
  /** As "cmd+c". */
  keys?: string;
  act: () => void;
  isDanger?: boolean;
  isOff?: boolean;
  /** It opens something that takes the focus. */
  isOpening?: boolean;
};

/** What gets the focus when a step is opened to give it a name. */
export const NAME = "@name";

const CutGlyph = (props: SVGProps<SVGSVGElement>) => (
  <svg viewBox="0 0 16 16" width="1em" height="1em" fill="none" stroke="currentColor" aria-hidden="true" {...props}>
    <circle cx="4" cy="4.25" r="1.9" strokeWidth="1.25" />
    <circle cx="4" cy="11.75" r="1.9" strokeWidth="1.25" />
    <path d="M5.6 5.3 13.5 11.6M5.6 10.7 13.5 4.4" strokeWidth="1.25" strokeLinecap="round" />
  </svg>
);

/** The changes that are also said aloud. */
export function useEditing() {
  const { t } = useTranslation();
  const store = useFlowStore();
  const copy = (ids: string[]) => {
    if (!store.copy(ids)) return false;
    store.set({ said: t("pz-flow:said.copied", { n: ids.length }) });
    return true;
  };
  const remove = (ids: string[]) => {
    store.remove(ids);
    store.set({ said: t("pz-flow:said.removed", { n: ids.length }) });
  };
  const cut = (ids: string[]) => {
    if (copy(ids)) remove(ids);
  };
  return { copy, cut, remove };
}

/** In groups, for one step or for several. `at` is where a window with the steps opens, if there is room for one. */
export function useStepActions() {
  const { t } = useTranslation();
  const store = useFlowStore();
  const { copy, cut, remove } = useEditing();
  return (ids: string[], more: { at?: { x: number; y: number }; test?: (id: string) => void } = {}): Action[][] => {
    const { graph, kinds, isLocked } = store;
    const step = ids.length === 1 ? stepOf(store.shown, ids[0]) : undefined;
    const kind = step && kinds.get(step.kind);
    const copying: Action = {
      key: "copy",
      label: t("pz-flow:menu.copy"),
      icon: CopyOutline,
      keys: "cmd+c",
      act: () => void copy(ids),
    };
    const open: Action[] = step
      ? [
          {
            key: "open",
            label: t(store.run ? "pz-flow:menu.result" : "pz-flow:menu.open"),
            icon: SettingsOutline,
            keys: "enter",
            act: () => store.openStep(step.id),
          },
        ]
      : [];
    if (isLocked) return [open, store.run ? [] : [copying]];
    const isOff = ids.every((id) => stepOf(graph, id)?.off);
    const { at, test } = more;
    const spot = step && at && spotAfter(graph, kinds, step);
    if (step && kind?.available && test)
      open.push({
        key: "test",
        label: t(kind.trigger ? "pz-flow:test.trigger" : "pz-flow:test.step"),
        icon: PlayOutline,
        act: () => {
          store.openStep(step.id);
          test(step.id);
        },
        isOpening: true,
      });
    if (step)
      open.push({
        key: "rename",
        label: t("pz-flow:menu.rename"),
        icon: EditOutline,
        keys: "F2",
        act: () => store.openStep(step.id, "settings", NAME),
        isOpening: true,
      });
    if (spot)
      open.push({
        key: "add",
        label: t("pz-flow:menu.add_after"),
        icon: AddOutline,
        act: () => store.set({ adding: { spot, ...at } }),
        isOpening: true,
      });
    return [
      open,
      [
        { ...copying, key: "cut", label: t("pz-flow:menu.cut"), icon: CutGlyph, keys: "cmd+x", act: () => cut(ids) },
        copying,
        {
          key: "duplicate",
          label: t("pz-flow:menu.duplicate"),
          icon: BoxesOutline,
          keys: "cmd+d",
          act: () => store.duplicate(ids),
        },
        {
          key: "off",
          label: t(isOff ? "pz-flow:menu.on" : "pz-flow:menu.off"),
          icon: isOff ? ToggleOnOutline : ToggleOffOutline,
          act: () => store.switchOff(ids, !isOff),
        },
      ],
      [
        {
          key: "delete",
          label: t("pz-flow:menu.delete", { n: ids.length }),
          icon: DeleteOutline,
          keys: "delete",
          act: () => remove(ids),
          isDanger: true,
        },
      ],
    ];
  };
}

type Row = {
  label: string;
  icon?: ReactNode;
  trailing?: ReactNode;
  variant?: "neutral" | "danger";
  disabled?: boolean;
  onClick?: () => void;
};

/** One action as a row of a menu, whichever menu it is. */
export function ActionRow({ action, as: As }: { action: Action; as: ComponentType<Row> }) {
  const { platform, isMobile } = usePlatformOS();
  const { label, icon, keys, act, isDanger, isOff } = action;
  const isMac = platform === "MacOS";
  const shown = keys === "delete" && !isMac ? ["Del"] : formatShortcutForDisplay(keys, isMac);
  return (
    <As
      label={label}
      icon={<Icon icon={icon} />}
      trailing={shown.length && !isMobile ? <Shortcut keys={shown.join(isMac ? "" : "+")} /> : undefined}
      variant={isDanger ? "danger" : "neutral"}
      disabled={isOff}
      onClick={act}
    />
  );
}
