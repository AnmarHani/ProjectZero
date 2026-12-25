/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { autoUpdate, computePosition, flip, shift } from "@floating-ui/dom";
import { useCallback, useEffect, useRef, useState } from "react";
// plane utils
import { cn } from "@plane/utils";
// types
import type { TAIHandler } from "@/types";

type Props = {
  menu: TAIHandler["menu"];
};

export function AIFeaturesMenu(props: Props) {
  const { menu } = props;
  // states
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  // refs
  const menuRef = useRef<HTMLDivElement>(null);
  const isPopupVisible = !!anchor;

  const hidePopup = useCallback(() => setAnchor(null), []);

  // keep the menu below the AI handle while it is open
  useEffect(() => {
    const menuElement = menuRef.current;
    if (!anchor || !menuElement) return;

    const cleanup = autoUpdate(anchor, menuElement, () => {
      computePosition(anchor, menuElement, {
        placement: "bottom-start",
        strategy: "fixed",
        middleware: [flip(), shift()],
      })
        .then(({ x, y }) => Object.assign(menuElement.style, { left: `${x}px`, top: `${y}px` }))
        .catch((error) => console.error("An error occurred while positioning the AI menu:", error));
    });
    menuElement.focus();

    return cleanup;
  }, [anchor]);

  useEffect(() => {
    // PROJECTZERO-PATCH(W21): the menu has fields and buttons of its own. One that was used may be gone by now, so this
    // asks where the event began.
    const isInMenu = (e: Event) => menuRef.current !== null && e.composedPath().includes(menuRef.current);

    const handleClickAIHandle = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (isInMenu(e)) return; // PROJECTZERO-PATCH(W21)
      if (target.matches("#ai-handle") || menuRef.current?.contains(e.target as Node)) {
        e.preventDefault();

        if (!isPopupVisible) setAnchor(target);
        return;
      }

      hidePopup();
      return;
    };

    // PROJECTZERO-PATCH(W21): typing in the menu does not close it
    const hideOnKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" || !isInMenu(e)) hidePopup();
    };

    document.addEventListener("click", handleClickAIHandle);
    document.addEventListener("contextmenu", handleClickAIHandle);
    document.addEventListener("keydown", hideOnKey); // PROJECTZERO-PATCH(W21)

    return () => {
      document.removeEventListener("click", handleClickAIHandle);
      document.removeEventListener("contextmenu", handleClickAIHandle);
      document.removeEventListener("keydown", hideOnKey); // PROJECTZERO-PATCH(W21)
    };
  }, [hidePopup, isPopupVisible]);

  return (
    <div
      className={cn("pointer-events-none fixed inset-0 z-10 size-full opacity-0 transition-opacity", {
        "pointer-events-auto opacity-100": isPopupVisible,
      })}
    >
      <div ref={menuRef} tabIndex={-1} className="fixed z-10 w-max outline-none">
        {menu?.({
          isOpen: isPopupVisible,
          onClose: hidePopup,
        })}
      </div>
    </div>
  );
}
