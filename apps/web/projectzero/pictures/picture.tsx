// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { PauseOutline, PlayOutline } from "@makeplane/propel/icons";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";

/** Whether the element is on the screen, asked again and again. */
export const useIsSeen = <T extends Element>() => {
  const ref = useRef<T>(null);
  const [isSeen, setIsSeen] = useState(false);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new IntersectionObserver(([entry]) => setIsSeen(!!entry?.isIntersecting), { threshold: 0.3 });
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return { ref, isSeen };
};

type TMotionButton = {
  isMoving: boolean;
  onChange: (isMoving: boolean) => void;
  /** Also where less motion is wanted: a drawing then stands finished, but a recording can still be watched. */
  isAlways?: boolean;
};

/** Something that moves by itself needs a way to stop it. */
export function MotionButton({ isMoving, onChange, isAlways }: TMotionButton) {
  const { t } = useTranslation();
  return (
    <span className={cn("absolute end-2 bottom-2 rounded-md bg-surface-1", { "motion-reduce:hidden": !isAlways })}>
      <IconButton
        variant="secondary"
        size="sm"
        aria-label={t(isMoving ? "pz-help:clip.pause" : "pz-help:clip.play")}
        icon={<Icon icon={isMoving ? PauseOutline : PlayOutline} />}
        onClick={() => onChange(!isMoving)}
      />
    </span>
  );
}

type Props = { label: string; children: ReactNode; className?: string };

/** A drawing without words, 480 by 270, that moves while it is on the screen. In Arabic it is mirrored. */
export function Picture({ label, children, className }: Props) {
  const { ref, isSeen } = useIsSeen<HTMLDivElement>();
  const [isMoving, setIsMoving] = useState(true);
  return (
    <div
      ref={ref}
      data-moving={isSeen}
      data-still={!isMoving}
      className={cn("pz-picture relative overflow-hidden rounded-lg bg-accent-subtle", className)}
    >
      <svg viewBox="0 0 480 270" role="img" aria-label={label} className="pz-mirror-inline block w-full">
        {children}
      </svg>
      <MotionButton isMoving={isMoving} onChange={setIsMoving} />
    </div>
  );
}
