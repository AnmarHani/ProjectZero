// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { AttachOutline, CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TFileValue } from "./types";
import { sizeText } from "./uploads";

type Props = {
  file: Pick<TFileValue, "name" | "size">;
  /** Where it is downloaded. */
  href?: string;
  onRemove?: () => void;
  disabled?: boolean;
  /** What else is known of it, such as who added it. */
  children?: ReactNode;
};

/** One file by its name and size. Rows belong in a `<ul>`. */
export function FileRow({ file: { name, size }, href, onRemove, disabled, children }: Props) {
  const { t, currentLocale } = useTranslation();
  const text = (
    <>
      <Icon icon={AttachOutline} size="sm" tint="tertiary" />
      <bdi className="min-w-0 truncate">{name}</bdi>
    </>
  );
  return (
    <li className="flex min-h-8 min-w-0 items-center gap-2 rounded-md border border-subtle bg-surface-1 px-2 py-1 text-body-xs-regular text-primary">
      {href ? (
        <a
          href={href}
          download={name}
          title={name}
          className="flex min-w-0 items-center gap-1.5 rounded-xs outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
        >
          {text}
        </a>
      ) : (
        <span title={name} className="flex min-w-0 items-center gap-1.5">
          {text}
        </span>
      )}
      <span className="shrink-0 text-caption-md-regular text-tertiary">{sizeText(size, currentLocale)}</span>
      {children}
      {onRemove && (
        <span className="ms-auto flex shrink-0">
          <IconButton
            variant="ghost"
            size="sm"
            aria-label={t("pz-fields:remove_file", { name })}
            icon={<Icon icon={CloseOutline} />}
            disabled={disabled}
            onClick={onRemove}
          />
        </span>
      )}
    </li>
  );
}
