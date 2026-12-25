// SPDX-License-Identifier: AGPL-3.0-only

import { useContext } from "react";
import type { ReactNode } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { DragDropOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { ArrangeContext } from "./context";

type Props = {
  title: ReactNode;
  /** Buttons at the end, such as the widget's menu. */
  children?: ReactNode;
};

/** The header of a widget. In a grid that can be arranged it is the handle, for the pointer and the keyboard. */
export function ProjectZeroWidgetHeader({ title, children }: Props) {
  const { t } = useTranslation();
  const arrange = useContext(ArrangeContext);
  const name =
    typeof title === "string" ? (
      <h3 className="min-w-0 flex-1 truncate text-body-xs-medium text-secondary">{title}</h3>
    ) : (
      title
    );

  if (!arrange || typeof title !== "string")
    return (
      <header className="flex min-h-9 shrink-0 items-center gap-1 ps-3 pe-1.5">
        {name}
        {children}
      </header>
    );
  return (
    <header
      className="flex h-9 shrink-0 cursor-grab touch-none items-center gap-1 ps-1.5 pe-1.5 select-none"
      onPointerDown={arrange.onPointerDown}
    >
      {/* Screen readers pass the arrow keys on only to an application. */}
      <div
        role="application"
        // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- the keys below work here
        tabIndex={0}
        aria-label={title}
        aria-roledescription={t("pz-dashboard-grid:widget")}
        aria-describedby={arrange.hintId}
        data-widget-handle
        className="flex min-w-0 flex-1 items-center gap-1 outline-none"
        onKeyDown={arrange.onKeyDown}
        onBlur={arrange.onBlur}
      >
        <Icon icon={DragDropOutline} tint="placeholder" />
        {name}
      </div>
      {children}
    </header>
  );
}
