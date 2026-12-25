// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import { useTheme } from "next-themes";
import { useTranslation } from "@plane/i18n";

type Props = { name: string; label: string; whenMissing: ReactNode };

/** The screen that an article explains, in the language and theme of the person, taken in the app with sample data. */
export function HelpStill({ name, label, whenMissing }: Props) {
  const { currentLocale } = useTranslation();
  const { resolvedTheme } = useTheme();
  const language = currentLocale === "ar" ? "ar" : "en";
  const file = `/help/${name}-${language}-${resolvedTheme?.startsWith("dark") ? "dark" : "light"}.webp`;
  const [missing, setMissing] = useState<string>();

  if (missing === file) return whenMissing;
  return (
    <div className="aspect-video overflow-hidden rounded-lg border border-subtle bg-layer-2">
      <img
        src={file}
        alt={label}
        loading="lazy"
        decoding="async"
        onError={() => setMissing(file)}
        className="size-full object-cover object-top"
      />
    </div>
  );
}
