// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { CopyButton } from "@/projectzero/api-reference/copy-button";

/** A command to run in the folder of the app on the server, with a button that copies it. */
export function Command({ text }: { text: string }) {
  const { t } = useTranslation();
  return (
    <div className="flex max-w-full min-w-0 items-center gap-2">
      <code
        dir="ltr"
        className="min-w-0 rounded-md border border-subtle bg-layer-1 px-2.5 py-1.5 text-start font-code text-caption-md-regular break-all text-primary select-all"
      >
        {text}
      </code>
      <CopyButton text={text} about={t("pz-server:copy", { command: text })} />
    </div>
  );
}
