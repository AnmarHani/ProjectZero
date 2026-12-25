// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { DownloadOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { qrCode } from "@/projectzero/components/qr";
import { fileName } from "@/projectzero/dashboards/export-pdf/page";

/** The white edge that a reader needs around the code. */
const EDGE = 4;

/** The address to hold a phone to, on a screen or on a printed page. */
export function QrPicture({ address, name }: { address: string; name: string }) {
  const { t } = useTranslation();
  const code = useMemo(() => qrCode(address), [address]);
  if (!code) return null;
  const size = code.length + 2 * EDGE;
  const path = code
    .flatMap((row, y) => row.flatMap((isDark, x) => (isDark ? `M${x + EDGE} ${y + EDGE}h1v1h-1z` : [])))
    .join("");

  const download = () => {
    const scale = Math.ceil(1024 / size);
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = size * scale;
    const paper = canvas.getContext("2d");
    if (!paper) return;
    paper.fillStyle = "#ffffff";
    paper.fillRect(0, 0, canvas.width, canvas.height);
    paper.fillStyle = "#000000";
    paper.scale(scale, scale);
    paper.fill(new Path2D(path));
    const link = document.createElement("a");
    link.href = canvas.toDataURL("image/png");
    link.download = fileName(name, new Date()).replace(/\.pdf$/, ".png");
    link.click();
  };

  return (
    <div className="flex flex-col items-center gap-2">
      {/* Black on white in the dark too, because not every phone reads it the other way round. */}
      <svg
        role="img"
        aria-label={t("pz-questionnaires:share.qr")}
        viewBox={`0 0 ${size} ${size}`}
        shapeRendering="crispEdges"
        className="size-40 rounded-lg border border-subtle bg-white"
      >
        <path d={path} fill="black" />
      </svg>
      <Button
        variant="ghost"
        size="sm"
        stretch="auto"
        icon={<Icon icon={DownloadOutline} />}
        label={t("pz-questionnaires:share.qr_download")}
        onClick={download}
      />
    </div>
  );
}
