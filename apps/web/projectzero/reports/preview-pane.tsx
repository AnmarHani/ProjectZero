// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { Button } from "@makeplane/propel/components/button";
import { CircularProgress } from "@makeplane/propel/components/circular-progress";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TPzError } from "@/projectzero/services/pz-api.service";

type Props = {
  url: string | undefined;
  isBusy: boolean;
  failure: TPzError | undefined;
  /** Why there is nothing to draw yet. */
  problem: string | null;
  retry: () => void;
};

/** Without the browser's own bars, as wide as the pane. */
const VIEW = "#toolbar=0&navpanes=0&view=FitH";

/** The report as it would be. The last drawing stays until the next one stands there, so nothing flashes. */
export function PreviewPane({ url, isBusy, failure, problem, retry }: Props) {
  const { t } = useTranslation();
  const [shown, setShown] = useState<string>();
  const drawings = [...new Set([shown, url])].filter((each) => each !== undefined);
  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      <div className="relative min-h-0 flex-1">
        {drawings.map((each) => (
          // The browser shows no PDF in a frame with a sandbox. This one is our server's own file.
          // oxlint-disable-next-line react/iframe-missing-sandbox
          <iframe
            key={each}
            src={each + VIEW}
            title={t("pz-reports:preview.title")}
            onLoad={() => setShown(each)}
            className={cn("absolute inset-0 size-full border-0", { "opacity-0": each !== (shown ?? url) })}
          />
        ))}
        {!url && !failure && !problem && (
          <p role="status" className="absolute inset-0 grid place-items-center text-body-sm-regular text-tertiary">
            {t("pz-reports:preview.first")}
          </p>
        )}
        {(problem || failure) && (
          <div className="absolute inset-0 grid place-items-center bg-layer-1/90 p-6">
            <div className="flex max-w-sm flex-col items-center gap-3 text-center">
              <p role="alert" className="text-body-sm-regular text-secondary">
                {problem || failure?.message || t("pz-reports:preview.failed")}
              </p>
              {!problem && (
                <Button variant="secondary" size="md" stretch="auto" label={t("common.retry")} onClick={retry} />
              )}
            </div>
          </div>
        )}
        {isBusy && url && (
          <p
            role="status"
            className="absolute end-4 top-4 flex items-center gap-2 rounded-md bg-surface-1 px-2.5 py-1.5 text-body-xs-regular text-secondary shadow-raised-200"
          >
            <CircularProgress
              size="sm"
              variant="brand"
              value={0}
              indeterminate
              aria-label={t("pz-reports:preview.updating")}
            />
            {t("pz-reports:preview.updating")}
          </p>
        )}
      </div>
      <p className="shrink-0 border-t border-subtle px-4 py-2 text-body-xs-regular text-tertiary">
        {t("pz-reports:preview.about")}
      </p>
    </div>
  );
}

/** On a phone, where a page of a PDF does not fit beside anything. */
export function PreviewLink({ url, isBusy, onAsk }: { url: string | undefined; isBusy: boolean; onAsk: () => void }) {
  const { t } = useTranslation();
  if (url && !isBusy)
    return (
      <AnchorButton
        variant="secondary"
        size="md"
        label={t("pz-reports:preview.open")}
        render={<a href={url} target="_blank" rel="noreferrer" aria-label={t("pz-reports:preview.open")} />}
      />
    );
  return (
    <Button
      variant="secondary"
      size="md"
      stretch="auto"
      label={t("pz-reports:preview.make")}
      loading={isBusy}
      onClick={onAsk}
    />
  );
}
