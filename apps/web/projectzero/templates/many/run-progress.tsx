// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useRef, useState } from "react";
import { useTranslation } from "@plane/i18n";
import type { TRun } from "../../services/template.service";

/** Keep the screen current and leave at least five seconds between spoken progress reports. */
export function RunProgress({ run }: { run: TRun }) {
  const { t } = useTranslation();
  const text = t("pz-templates:run.progress", { done: run.done, total: run.total });
  const [announcement, setAnnouncement] = useState(text);
  const last = useRef(Date.now());
  useEffect(() => {
    if (text === announcement) return;
    const timer = setTimeout(
      () => {
        setAnnouncement(text);
        last.current = Date.now();
      },
      Math.max(0, 5000 - (Date.now() - last.current))
    );
    return () => clearTimeout(timer);
  }, [text, announcement]);
  return (
    <>
      <span aria-hidden="true">{text}</span>
      <span className="sr-only" role="status" aria-live="polite">
        {announcement}
      </span>
    </>
  );
}
