// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { API_BASE_URL } from "@plane/constants";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { copyTextToClipboard } from "@plane/utils";
import { ReferenceLink } from "@/projectzero/api-reference/reference-link";
import { isolated } from "@/projectzero/i18n/label";
import type { TNewToken } from "./types";

type TLine = "secret" | "try";

/** The secret of a token, this once: the server keeps only what is needed to recognize it. */
export function SecretDialog({ token, onClose }: { token: TNewToken; onClose: () => void }) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState<TLine>();
  const lines: Record<TLine, string> = {
    secret: token.secret,
    try: `curl -H "Authorization: Bearer ${token.secret}" ${API_BASE_URL || window.location.origin}/api/v1/me/`,
  };

  const copy = async (line: TLine) => {
    try {
      await copyTextToClipboard(lines[line]);
      setCopied(line);
    } catch {
      setToast({ type: "error", title: t("pz-tokens:secret.not_copied") });
    }
  };

  return (
    // A press beside the window or on Escape must not lose a secret that nobody has yet.
    <Dialog open disablePointerDismissal onOpenChange={(open) => !open && copied && onClose()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-tokens:secret.title", { name: isolated(token.name) })}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-5 pb-2">
              <Banner
                variant="warning"
                placement="inline"
                title={t("pz-tokens:secret.once")}
                description={t("pz-tokens:secret.once_about")}
              />
              {(["secret", "try"] as const).map((line) => (
                <div key={line} role="group" aria-label={t(`pz-tokens:secret.${line}`)} className="flex flex-col gap-2">
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-body-sm-medium text-primary">{t(`pz-tokens:secret.${line}`)}</span>
                    <Button
                      variant={line === "secret" ? "primary" : "secondary"}
                      size="sm"
                      stretch="auto"
                      label={t(copied === line ? "pz-tokens:secret.copied" : "pz-tokens:secret.copy")}
                      onClick={() => void copy(line)}
                    />
                  </div>
                  <code
                    dir="ltr"
                    className="block rounded-md border border-subtle bg-layer-1 px-3 py-2 text-start font-code text-body-xs-regular break-all text-primary select-all"
                  >
                    {lines[line]}
                  </code>
                  {line === "try" && (
                    <p className="text-body-xs-regular text-tertiary">
                      {t("pz-tokens:secret.try_about")} <ReferenceLink isBeside />
                    </p>
                  )}
                </div>
              ))}
              <span role="status" className="sr-only">
                {copied && t("pz-tokens:secret.copied")}
              </span>
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("pz-tokens:secret.done")} onClick={onClose} />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
