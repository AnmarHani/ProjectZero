// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Badge } from "@makeplane/propel/components/badge";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { DownloadOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { saveFile } from "@/projectzero/save-file";
import { CodeBlock } from "./code-block";
import { CopyButton } from "./copy-button";
import type { TOutcome, TSaid } from "./send";

/** What a person reads at once, and what a page can show without standing still. */
const [AT_FIRST, AT_MOST] = [30_000, 1_000_000];
/** Statuses of which there is more to say than the answer itself does. */
const KNOWN: Record<number, string> = {
  401: "token",
  403: "not_allowed",
  404: "not_found",
  409: "conflict",
  413: "too_large",
  429: "too_many",
};

function useSize() {
  const { t } = useTranslation();
  return (bytes: number) => {
    if (bytes < 1000) return t("pz-api-reference:said.bytes", { count: bytes });
    const [unit, size] = bytes < 1_000_000 ? ["kilobytes", bytes / 1000] : ["megabytes", bytes / 1_000_000];
    return t(`pz-api-reference:said.${unit}`, { size: size.toFixed(1).replace(/\.0$/, "") });
  };
}

function Said({ said }: { said: TSaid }) {
  const { t } = useTranslation();
  const sizeOf = useSize();
  const [isWhole, setIsWhole] = useState(false);
  const { status, isOk, milliseconds, file, name, text } = said;
  const isLong = !!text && text.length > AT_FIRST;
  const shown = text && (isLong && !isWhole ? text.slice(0, AT_FIRST) : text);
  const known = status >= 500 ? "server" : KNOWN[status];
  return (
    <>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <Badge size="md" variant={isOk ? "success" : "danger"} label={String(status)} />
        <p className="text-body-xs-regular text-secondary">
          {t("pz-api-reference:said.took", { milliseconds, size: sizeOf(file.size) })}
        </p>
        {file.size > 0 && (
          <div className="ms-auto flex gap-1">
            {text && <CopyButton text={text} about={t("pz-api-reference:said.copy")} />}
            <Button
              variant="ghost"
              size="sm"
              stretch="auto"
              icon={<Icon icon={DownloadOutline} />}
              label={t("pz-api-reference:said.save")}
              onClick={() => saveFile(file, name)}
            />
          </div>
        )}
      </div>
      {!isOk && known && (
        <p className="text-body-xs-regular text-secondary">{t(`pz-api-reference:refusal.${known}`)}</p>
      )}
      {shown ? (
        <CodeBlock
          text={shown}
          language={name.endsWith(".json") ? "json" : undefined}
          label={t("pz-api-reference:said.title")}
          className="max-h-120"
        />
      ) : (
        <p className="text-body-xs-regular text-secondary">
          {file.size ? t("pz-api-reference:said.file", { name }) : t("pz-api-reference:said.empty")}
        </p>
      )}
      {isLong && !isWhole && (
        <div className="flex flex-wrap items-center gap-3 text-body-xs-regular text-secondary">
          <p>{t(text.length > AT_MOST ? "pz-api-reference:said.too_long" : "pz-api-reference:said.long")}</p>
          {text.length <= AT_MOST && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-api-reference:said.whole")}
              onClick={() => setIsWhole(true)}
            />
          )}
        </div>
      )}
    </>
  );
}

/** What the server said to a call that was sent from here. */
export function AnswerPanel({ outcome }: { outcome: TOutcome }) {
  const { t } = useTranslation();
  return (
    <section aria-label={t("pz-api-reference:said.title")} className="flex flex-col gap-3">
      {typeof outcome === "string" ? (
        <Banner
          variant={outcome === "link" ? "info" : "danger"}
          placement="inline"
          title={t(`pz-api-reference:said.${outcome}`)}
          description={t(`pz-api-reference:said.${outcome}_about`)}
        />
      ) : (
        <Said said={outcome} />
      )}
    </section>
  );
}
