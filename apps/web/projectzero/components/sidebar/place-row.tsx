// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { draggable } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { pointerOutsideOfPreview } from "@atlaskit/pragmatic-drag-and-drop/element/pointer-outside-of-preview";
import { setCustomNativeDragPreview } from "@atlaskit/pragmatic-drag-and-drop/element/set-custom-native-drag-preview";
import Link from "next/link";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ListItem, ListItemLabel } from "@makeplane/propel/components/list";
import { ListItemButton, ListItemDisclosureTrigger, ListItemLink } from "@makeplane/propel/elements/list";
import { ChevronRightOutline, DragDropOutline } from "@makeplane/propel/icons";
import { DropIndicator } from "@plane/blocks/common";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TSide } from "@/projectzero/places/tree";
import { PLACES, useDrop } from "@/projectzero/places/use-drop";
import { useCloseOnPhone } from "./use-close-on-phone";

/** Keep the actions discoverable on touch screens. Desktop rows reveal them on hover or keyboard focus. */
export const ON_ROW =
  "hidden max-md:flex pointer-coarse:flex group-focus-within/place:flex group-hover/place:flex has-[[data-popup-open]]:flex";

type Props = {
  id: string;
  icon: ReactNode;
  label: string;
  /** The page of the row. A row without one opens to what is in it; with one, only its arrow does. */
  href?: string;
  isHere?: boolean;
  isOpen?: boolean;
  onToggle?: () => void;
  isDraggable?: boolean;
  sideAt: (height: number) => TSide;
  /** The "+" and the three dots. */
  children?: ReactNode;
};

/** A department, a folder or a request type in the sidebar, with the look of Plane's project rows. */
export function PlaceRow({ id, icon, label, href, isHere, isOpen, onToggle, isDraggable, sideAt, children }: Props) {
  const { t } = useTranslation();
  const closeOnPhone = useCloseOnPhone();
  const { ref, side } = useDrop(id, sideAt);
  const handle = useRef<HTMLButtonElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  useEffect(() => {
    const element = ref.current;
    if (!element || !handle.current || !isDraggable) return;
    return draggable({
      element,
      dragHandle: handle.current,
      getInitialData: () => ({ id, dragInstanceId: PLACES }),
      onDragStart: () => setIsDragging(true),
      onDrop: () => setIsDragging(false),
      onGenerateDragPreview: ({ nativeSetDragImage }) =>
        setCustomNativeDragPreview({
          nativeSetDragImage,
          getOffset: pointerOutsideOfPreview({ x: "0px", y: "0px" }),
          render: ({ container }) => {
            const preview = document.createElement("div");
            preview.className = "rounded-sm bg-surface-1 px-2 py-1 text-body-xs-regular text-secondary";
            preview.textContent = label;
            container.append(preview);
          },
        }),
    });
  }, [ref, id, label, isDraggable]);

  const content = (
    <>
      {icon}
      <ListItemLabel>
        <bdi>{label}</bdi>
      </ListItemLabel>
    </>
  );

  return (
    <div
      ref={ref}
      className={cn("relative rounded-lg", {
        "bg-layer-1 opacity-60": isDragging,
        "ring-2 ring-accent-strong ring-inset": side === "inside",
      })}
    >
      <DropIndicator classNames="absolute top-0" isVisible={side === "before"} />
      <ListItem density="comfortable" render={<div className="group/place" />}>
        {isDraggable && (
          <IconButton
            ref={handle}
            variant="ghost"
            size="xs"
            // The keyboard moves it with the entries of the menu.
            tabIndex={-1}
            aria-label={t("drag_to_rearrange")}
            render={(props) => (
              <button
                {...props}
                className={cn(
                  props.className,
                  "absolute -start-3 top-1/2 hidden -translate-y-1/2 cursor-grab group-focus-within/place:flex group-hover/place:flex",
                  isDragging && "cursor-grabbing"
                )}
              />
            )}
            icon={<Icon icon={DragDropOutline} tint="placeholder" />}
          />
        )}
        {href ? (
          <ListItemLink
            href={href}
            render={<Link href={href} draggable={false} />}
            aria-current={isHere ? "page" : undefined}
            onClick={closeOnPhone}
          >
            {content}
          </ListItemLink>
        ) : (
          <ListItemButton aria-expanded={isOpen} onClick={onToggle}>
            {content}
          </ListItemButton>
        )}
        <div className={cn("shrink-0 items-center gap-1 text-placeholder", ON_ROW)}>{children}</div>
        {onToggle && (
          <ListItemDisclosureTrigger
            // A row without a page of its own does the same for the keyboard and for screen readers.
            {...(href
              ? { "aria-expanded": isOpen, "aria-label": t("pz-shell:navigation.contents_of", { name: label }) }
              : { tabIndex: -1, "aria-hidden": true })}
            onClick={onToggle}
          >
            <ChevronRightOutline
              className={cn(
                "size-3.5 text-placeholder transition-transform rtl:-scale-x-100",
                isOpen && "rotate-90 rtl:scale-x-100"
              )}
            />
          </ListItemDisclosureTrigger>
        )}
      </ListItem>
      <DropIndicator classNames="absolute bottom-0" isVisible={side === "after"} />
    </div>
  );
}

/** What is in an open department or folder, with Plane's line beside it. */
export function PlaceContents({ children }: { children: ReactNode }) {
  return (
    <div className="relative mt-1 mb-1.5 flex flex-col gap-px ps-6">
      <div className="absolute start-[15px] top-0 bottom-1 w-px bg-layer-3" />
      {children}
    </div>
  );
}
