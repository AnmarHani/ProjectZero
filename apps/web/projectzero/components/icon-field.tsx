// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { EmojiPicker, Logo } from "@plane/blocks/emoji-icon-picker";
import type { TLogoProps } from "@plane/types";

type Props = { label: string; value: TLogoProps; onChange: (value: TLogoProps) => void };

/** Plane's picker of icons and emoji, as its project window uses it. */
export function IconField({ label, value, onChange }: Props) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <div className="flex flex-col items-start gap-1.5">
      <span className="text-body-xs-medium text-secondary">{label}</span>
      <EmojiPicker
        iconType="material"
        isOpen={isOpen}
        handleToggle={setIsOpen}
        buttonClassName="flex items-center justify-center"
        label={
          <span className="grid size-(--control-height-lg) place-items-center rounded-md border border-subtle bg-layer-2">
            <Logo logo={value} size={18} />
            <span className="sr-only">{label}</span>
          </span>
        }
        onChange={(picked) =>
          onChange(
            picked.type === "emoji"
              ? { in_use: "emoji", emoji: { value: picked.value } }
              : { in_use: "icon", icon: picked.value }
          )
        }
        defaultIconColor={value.icon?.color}
        defaultOpen={value.in_use}
      />
    </div>
  );
}
