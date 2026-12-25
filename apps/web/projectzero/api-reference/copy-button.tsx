// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { CopyOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { copyTextToClipboard } from "@plane/utils";

type Props = {
  /** The text itself, or how to make it when somebody asks. */
  text: string | (() => string);
  label?: string;
  /** Which of several texts on the page it copies, for screen readers. */
  about?: string;
  icon?: ReactNode;
  variant?: "ghost" | "secondary";
};

export function CopyButton({ text, label, about, icon = <Icon icon={CopyOutline} />, variant = "ghost" }: Props) {
  const { t } = useTranslation();
  const [isCopied, setIsCopied] = useState(false);

  useEffect(() => {
    if (!isCopied) return;
    const timer = setTimeout(() => setIsCopied(false), 2000);
    return () => clearTimeout(timer);
  }, [isCopied]);

  const copy = async () => {
    try {
      await copyTextToClipboard(typeof text === "string" ? text : text());
      setIsCopied(true);
    } catch {
      setToast({ type: "error", title: t("pz-tokens:secret.not_copied") });
    }
  };

  return (
    <>
      <Button
        variant={variant}
        size="sm"
        stretch="auto"
        icon={icon}
        label={isCopied ? t("pz-tokens:secret.copied") : (label ?? t("pz-tokens:secret.copy"))}
        aria-label={isCopied ? undefined : about}
        onClick={() => void copy()}
      />
      <span role="status" className="sr-only">
        {isCopied && t("pz-tokens:secret.copied")}
      </span>
    </>
  );
}
