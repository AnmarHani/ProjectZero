// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Fragment, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useReactFlow } from "@xyflow/react";
import { observer } from "mobx-react";
import {
  ContextMenu,
  ContextMenuContent,
  ContextMenuItem,
  ContextMenuSeparator,
  ContextMenuTrigger,
} from "@makeplane/propel/components/context-menu";
import {
  AddOutline,
  ClipboardOutline,
  DeleteOutline,
  FullScreenOutline,
  HierarchyOutline,
  MarkAllReadOutline,
  RedoOutline,
  UndoOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { ActionRow, useStepActions, type Action } from "./actions";
import { cardOf } from "./card";
import { disconnect, lineKey } from "./graph";
import { useFlowStore } from "./store";
import { lineAt, useView } from "./view";

/** What the pointer was on when the menu was asked for: a step, a line, or nothing of both. */
type Spot = { step?: string; line?: string | null; x: number; y: number };

/** The area of the steps. A right click, a long press or the menu key brings the menu for what is there. */
export const EditorMenu = observer(function EditorMenu(props: { test?: (id: string) => void; children: ReactNode }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const flow = useReactFlow();
  const { fit, tidyUp } = useView();
  const actionsOf = useStepActions();
  const box = useRef<HTMLDivElement>(null);
  const spot = useRef<Spot>({ x: 0, y: 0 });
  const [groups, setGroups] = useState<Action[][]>([]);
  /** Whether the action opened something that has the focus now. */
  const isAway = useRef(false);

  const onLine = (key: string | null | undefined, at: { x: number; y: number }): Action[][] | null => {
    const line = store.graph.edges.find((each) => lineKey(each) === key);
    if (!line || store.isLocked) return null;
    store.select([], line);
    return [
      [
        {
          key: "add",
          label: t("pz-flow:add.between"),
          icon: AddOutline,
          act: () => store.set({ adding: { spot: { line }, ...at } }),
          isOpening: true,
        },
      ],
      [
        {
          key: "delete",
          label: t("pz-flow:line.remove"),
          icon: DeleteOutline,
          keys: "delete",
          act: () => store.change(disconnect(store.graph, line)),
          isDanger: true,
        },
      ],
    ];
  };

  const onNothing = (at: { x: number; y: number }): Action[][] => {
    const { asList, isLocked } = store;
    const isDrawn = !asList && store.shown.nodes.length > 0;
    const place = () => (asList ? undefined : flow.screenToFlowPosition(at, { snapToGrid: true }));
    const look: Action = { key: "fit", label: t("pz-flow:canvas.fit"), icon: FullScreenOutline, act: fit };
    if (isLocked) return isDrawn ? [[look]] : [];
    const add: Action = {
      key: "add",
      label: t("pz-flow:add.between"),
      icon: AddOutline,
      act: () => store.set({ adding: { spot: { at: place() }, ...at } }),
      isOpening: true,
    };
    const paste: Action = {
      key: "paste",
      label: t(asList ? "pz-flow:menu.paste" : "pz-flow:menu.paste_here"),
      icon: ClipboardOutline,
      keys: "cmd+v",
      act: () => store.paste(place()),
      isOff: !store.hasCopied,
    };
    const all: Action = {
      key: "all",
      label: t("pz-flow:menu.select_all"),
      icon: MarkAllReadOutline,
      keys: "cmd+a",
      act: () => store.select(store.graph.nodes.map(({ id }) => id)),
    };
    const order: Action = { key: "tidy", label: t("pz-flow:canvas.tidy"), icon: HierarchyOutline, act: tidyUp };
    return [
      isDrawn ? [add, paste, all] : [paste],
      isDrawn ? [order, look] : [],
      [
        {
          key: "undo",
          label: t("pz-flow:undo"),
          icon: UndoOutline,
          keys: "cmd+z",
          act: () => store.undo(),
          isOff: !store.canUndo,
        },
        {
          key: "redo",
          label: t("pz-flow:redo"),
          icon: RedoOutline,
          keys: "cmd+shift+z",
          act: () => store.redo(),
          isOff: !store.canRedo,
        },
      ],
    ];
  };

  const find = (): Action[][] => {
    const { step, line, x, y } = spot.current;
    const at = { x, y };
    if (!step) return onLine(line, at) ?? onNothing(at);
    // A step that is chosen together with others stands for all of them.
    if (!store.selected.includes(step)) store.select([step]);
    return actionsOf(store.selected, { at, test: props.test });
  };

  const aim = (place: EventTarget, { clientX: x, clientY: y }: { clientX: number; clientY: number }) => {
    const card = (place as Element).closest<HTMLElement>(".react-flow__node, [data-row]");
    spot.current = { step: card?.dataset.id ?? card?.dataset.row, line: lineAt(place), x, y };
  };

  return (
    <ContextMenu
      onOpenChange={(isOpen, { cancel }) => {
        if (!isOpen) return;
        isAway.current = false;
        const found = find().filter((group) => group.length);
        if (found.length) setGroups(found);
        else cancel();
      }}
    >
      <ContextMenuTrigger
        render={
          <div
            ref={box}
            className="relative min-h-0 flex-1"
            onContextMenuCapture={(event) => aim(event.target, event)}
            onTouchStartCapture={(event) => aim(event.target, event.touches[0])}
          />
        }
      >
        {props.children}
      </ContextMenuTrigger>
      <ContextMenuContent
        aria-label={t("pz-flow:menu.label")}
        // The keys go on working where the menu was asked for.
        finalFocus={() =>
          !isAway.current && (cardOf(store.selected[0]) ?? box.current?.querySelector<HTMLElement>(".pz-flow") ?? true)
        }
      >
        {groups.map((group, i) => (
          <Fragment key={group[0].key}>
            {i > 0 && <ContextMenuSeparator />}
            {group.map((action) => (
              <ActionRow
                key={action.key}
                as={ContextMenuItem}
                action={{
                  ...action,
                  act: () => {
                    isAway.current = !!action.isOpening;
                    action.act();
                  },
                }}
              />
            ))}
          </Fragment>
        ))}
      </ContextMenuContent>
    </ContextMenu>
  );
});
