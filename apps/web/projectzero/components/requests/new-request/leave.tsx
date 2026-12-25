// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useEffectEvent, useRef, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { useNewWorkWindow } from "./use-new-work";

type Props = {
  isChanged: boolean;
  /** What would be saved. */
  what?: "draft" | "changes";
  onSave?: () => void;
};

/**
 * "Discard", as in Plane's window: closes it, or asks first when something would be lost. Escape does the same. Without
 * `onSave` there is nothing to keep it in.
 */
export function LeaveButton({ isChanged, what = "draft", onSave }: Props) {
  const { t } = useTranslation();
  const { busy, close } = useNewWorkWindow();
  const [isAsking, setIsAsking] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const texts = onSave ? what : "task";

  const leave = () => {
    if (busy) return;
    if (isChanged) setIsAsking(true);
    else close();
  };

  const onKeyDown = useEffectEvent((event: KeyboardEvent) => {
    const { key, target } = event;
    // An open list or calendar has the focus, and takes the key for itself.
    const isInWindow = target instanceof Element && target.closest("[role=dialog]")?.contains(button.current);
    if (key !== "Escape" || !(isInWindow || target === document.body)) return;
    event.stopPropagation();
    leave();
  });
  useEffect(() => {
    // On the way down, before Plane's window and its hidden description take the key.
    document.addEventListener("keydown", onKeyDown, true);
    return () => document.removeEventListener("keydown", onKeyDown, true);
  }, []);

  return (
    <>
      <Button
        ref={button}
        variant="secondary"
        size="md"
        stretch="auto"
        label={t(isChanged ? "discard" : "cancel")}
        disabled={!!busy}
        onClick={leave}
      />
      <Dialog open={isAsking} onOpenChange={setIsAsking}>
        <DialogContent size="sm">
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t(`pz-new-request:leave.${texts}.title`)}</DialogTitle>
                <DialogDescription>{t(`pz-new-request:leave.${texts}.text`)}</DialogDescription>
              </DialogHeading>
            </DialogHeader>
          </DialogMain>
          <DialogActions>
            {/* The first one has the focus, and loses nothing. */}
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-new-request:leave.stay")}
              onClick={() => setIsAsking(false)}
            />
            <Button
              variant={onSave ? "secondary" : "primary"}
              size="md"
              stretch="auto"
              label={t("discard")}
              onClick={close}
            />
            {onSave && (
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t(`pz-new-request:${what}.save`)}
                onClick={() => {
                  setIsAsking(false);
                  onSave();
                }}
              />
            )}
          </DialogActions>
        </DialogContent>
      </Dialog>
    </>
  );
}
