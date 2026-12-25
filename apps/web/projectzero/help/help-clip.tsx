// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { useTheme } from "next-themes";
import { useTranslation } from "@plane/i18n";
import { MotionButton, useIsSeen } from "@/projectzero/pictures/picture";

const prefersStillness = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * A short recording without sound that shows how something is done, over and over. The files are in
 * `apps/web/public/help/`, one set for each language and theme: `<name>-<en|ar>-<light|dark>.mp4` and `.webp`, the
 * picture to start with. Nothing is loaded before it is seen, and whoever wants less motion starts it by hand.
 */
export function HelpClip({ name, label }: { name: string; label: string }) {
  const { currentLocale } = useTranslation();
  const { resolvedTheme } = useTheme();
  const { ref, isSeen } = useIsSeen<HTMLDivElement>();
  const video = useRef<HTMLVideoElement>(null);
  const [wasSeen, setWasSeen] = useState(false);
  const [isWanted, setIsWanted] = useState(() => !prefersStillness());
  const file = `/help/${name}-${currentLocale}-${resolvedTheme?.startsWith("dark") ? "dark" : "light"}`;

  if (isSeen && !wasSeen) setWasSeen(true);
  const isMoving = isSeen && isWanted;
  useEffect(() => {
    // A browser may refuse to start by itself. The button then does it.
    if (isMoving) void video.current?.play().catch(() => setIsWanted(false));
    else video.current?.pause();
  }, [isMoving, file, wasSeen]);

  return (
    <div ref={ref} className="relative aspect-video overflow-hidden rounded-lg bg-accent-subtle">
      {wasSeen && (
        <video
          key={file}
          ref={video}
          muted
          loop
          playsInline
          preload="metadata"
          poster={`${file}.webp`}
          aria-label={label}
          className="size-full object-cover"
        >
          <source src={`${file}.mp4`} type="video/mp4" />
        </video>
      )}
      <MotionButton isMoving={isWanted} onChange={setIsWanted} isAlways />
    </div>
  );
}
