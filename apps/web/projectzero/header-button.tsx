// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentProps } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { Button, ButtonLabel } from "@makeplane/propel/elements/button";

type TProps = Omit<ComponentProps<typeof Button>, "children" | "variant" | "size" | "stretch"> & {
  icon: ComponentProps<typeof Icon>["icon"];
  label: string;
  /** What it started is not ready yet. */
  isBusy?: boolean;
};

/** A button in the header of a list. Where the header is narrow only its picture stands there. */
export function HeaderButton({ icon, label, isBusy = false, ...rest }: TProps) {
  return (
    <Button
      {...rest}
      type="button"
      variant="secondary"
      size="sm"
      stretch="auto"
      disabled={isBusy}
      aria-busy={isBusy || undefined}
      aria-label={label}
      title={label}
    >
      <Icon icon={icon} />
      <span className="hidden @6xl:contents">
        <ButtonLabel>{label}</ButtonLabel>
      </span>
    </Button>
  );
}
