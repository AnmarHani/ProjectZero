// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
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
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { useMakeForm } from "../use-forms";
import { FilePart } from "./file-part";
import { GoogleCheck, GooglePart } from "./google";
import { importService, type TGoogleLook, type TSheetLook } from "./service";
import { SheetCheck } from "./sheet-check";

type TFound =
  | { from: "file"; file: File; look: TSheetLook; title: string; withAnswers: boolean }
  | { from: "google"; address: string; look: TGoogleLook; withAnswers: boolean; keepsOn: boolean };

const isEmpty = (found: TFound) =>
  found.from === "file" &&
  found.look.layout === "answers" &&
  !found.look.columns?.some(({ type }) => type !== "skip" && type !== "sent_at");

/** Makes a form out of a file or of a form at Google: first where it is, then what becomes of it. */
export function ImportDialog({ make, onClose }: { make: ReturnType<typeof useMakeForm>; onClose: () => void }) {
  const { t } = useTranslation();
  const [found, setFound] = useState<TFound | null>(null);
  const [isLooking, setIsLooking] = useState<"file" | "google" | null>(null);
  const [refused, setRefused] = useState<{ from: "file" | "google"; text: string } | null>(null);
  const { busy, from } = make;

  const look = async (where: "file" | "google", ask: () => Promise<TFound>) => {
    setIsLooking(where);
    setRefused(null);
    try {
      setFound(await ask());
    } catch (error) {
      setRefused({ from: where, text: (error as TPzError).message || t("pz-common:try_again") });
    }
    setIsLooking(null);
  };
  const choose = (file: File) =>
    look("file", async () => {
      const seen = await importService.look(file);
      return { from: "file", file, look: seen, title: seen.title, withAnswers: seen.layout === "answers" };
    });
  const again = (columns: TSheetLook["columns"], sheet?: string) => {
    if (found?.from !== "file") return;
    void look("file", async () => ({
      ...found,
      look: await importService.look(found.file, sheet ?? found.look.sheet, columns ?? []),
    }));
  };
  const act = () => {
    if (!found) return;
    if (found.from === "google")
      return void from(() => importService.takeFromGoogle(found.address, found.withAnswers, found.keepsOn));
    const { file, look: seen, title, withAnswers } = found;
    void from(() => importService.take(file, seen.sheet, seen.columns ?? [], title.trim(), withAnswers));
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="lg">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t(`pz-questionnaires:import.${found ? "check" : "title"}`)}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            {!found && (
              <div className="flex flex-col divide-y divide-subtle [&>section]:py-5 [&>section:first-child]:pt-0 [&>section:last-child]:pb-0">
                <FilePart
                  busy={isLooking === "file"}
                  refused={refused?.from === "file" ? refused.text : ""}
                  onChoose={(file) => void choose(file)}
                />
                <GooglePart
                  busy={isLooking === "google"}
                  refused={refused?.from === "google" ? refused.text : ""}
                  onLook={(address) =>
                    void look("google", async () => ({
                      from: "google",
                      address,
                      look: await importService.lookAtGoogle(address),
                      withAnswers: true,
                      keepsOn: false,
                    }))
                  }
                />
              </div>
            )}
            {found?.from === "file" && (
              <SheetCheck
                {...found}
                refused={refused?.text ?? ""}
                isLooking={!!isLooking}
                onTitle={(title) => setFound({ ...found, title })}
                onAnswers={(withAnswers) => setFound({ ...found, withAnswers })}
                onChange={again}
              />
            )}
            {found?.from === "google" && (
              <GoogleCheck
                {...found}
                onAnswers={(withAnswers) => setFound({ ...found, withAnswers, keepsOn: found.keepsOn && withAnswers })}
                onKeepsOn={(keepsOn) => setFound({ ...found, keepsOn })}
              />
            )}
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-questionnaires:start.back")}
            disabled={!!busy}
            onClick={() => {
              setRefused(null);
              if (found) setFound(null);
              else onClose();
            }}
          />
          {found && (
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-questionnaires:import.make")}
              loading={busy === "import"}
              disabled={!!isLooking || isEmpty(found)}
              onClick={act}
            />
          )}
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
