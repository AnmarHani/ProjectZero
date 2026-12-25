// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useLocation } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { MicOutline, StopOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { aiSettingsService } from "@/projectzero/services/ai-settings.service";
import { useAccess } from "@/projectzero/store/use-access";
import { createDictation, recognitionOf } from "./dictation";
import type { TDictation } from "./dictation";
import { canRecord, createRecording, openMicrophone } from "./recording";

const prefix = "pz-ai:dictation.";

/** Who turns speech into text here: the server of the organization, this browser, or nobody and why. */
type TWay = "server" | "browser" | "insecure" | "missing";

function wayOf(hasServer: boolean): TWay {
  if (hasServer && canRecord()) return "server";
  if (recognitionOf(window)) return "browser";
  // Browsers give the microphone only to pages with a secure address.
  return window.isSecureContext ? "missing" : "insecure";
}

export function DictationControl({ onText }: { onText: (text: string) => void }) {
  const { key } = useLocation();
  const { currentLocale } = useTranslation();
  return (
    <Dictation key={`${key}:${currentLocale}`} onText={onText} locale={currentLocale === "ar" ? "ar-SA" : "en-US"} />
  );
}

function Dictation({ onText, locale }: { onText: (text: string) => void; locale: "ar-SA" | "en-US" }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { me, can } = useAccess();
  const hint = useId();
  const [way, setWay] = useState<TWay>();
  const [disclosure, setDisclosure] = useState(false);
  const [state, setState] = useState<TDictation["state"]>();
  const [refusal, setRefusal] = useState("");
  const consent = useRef(false);
  const mic = useRef<HTMLButtonElement>(null);
  const start = useRef<HTMLButtonElement>(null);
  const session = useRef<ReturnType<typeof createDictation | typeof createRecording> | undefined>(undefined);
  const active = state === "starting" || state === "listening" || state === "finishing";

  const hasServer = !!me?.speech;
  useEffect(() => setWay(me && wayOf(hasServer)), [me, hasServer]);
  useLayoutEffect(() => {
    if (disclosure) start.current?.focus();
  }, [disclosure]);
  useLayoutEffect(() => {
    const leave = () => {
      if (!session.current) return;
      session.current.cancel();
      session.current = undefined;
      setState("cancelled");
    };
    const onVisibility = () => {
      if (document.visibilityState === "hidden") leave();
    };
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("pagehide", leave);
    return () => {
      session.current?.cancel();
      session.current = undefined;
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pagehide", leave);
    };
  }, []);

  if (!way) return null;
  const isPossible = way === "server" || way === "browser";
  const isHeardHere = way === "server";

  function listen() {
    const Recognition = recognitionOf(window);
    if (session.current || !(isHeardHere || Recognition)) return;
    consent.current = true;
    setDisclosure(false);
    mic.current?.focus();
    const publish = (notice: TDictation) => {
      setState(notice.state);
      setRefusal(notice.state === "refused" ? notice.text : "");
      if (!["starting", "listening", "finishing"].includes(notice.state)) session.current = undefined;
      if (notice.state === "added") onText(notice.text);
    };
    const language = locale === "ar-SA" ? "ar" : "en";
    session.current =
      isHeardHere || !Recognition
        ? createRecording(
            openMicrophone,
            (recording, signal) => aiSettingsService.textOf(recording, language, signal),
            publish
          )
        : createDictation(Recognition, locale, publish);
    void session.current.start();
  }

  function cancel() {
    session.current?.cancel();
    session.current = undefined;
    setDisclosure(false);
    if (active) setState("cancelled");
    mic.current?.focus();
  }

  return (
    <div
      role="group"
      className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 max-md:[--control-height-md:2.75rem]"
      onKeyDown={(event) => {
        if (event.key !== "Escape" || (!active && !disclosure)) return;
        event.preventDefault();
        event.stopPropagation();
        cancel();
      }}
    >
      <IconButton
        ref={mic}
        type="button"
        variant={active ? "secondary" : "ghost"}
        size="md"
        aria-label={t(prefix + (active ? "stop" : "open"))}
        aria-expanded={!active ? disclosure : undefined}
        aria-disabled={state === "finishing" || undefined}
        icon={<Icon icon={active ? StopOutline : MicOutline} />}
        onClick={() => {
          if (active) session.current?.stop();
          else if (consent.current) listen();
          else setDisclosure(true);
        }}
      />
      {disclosure && (
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
          <p id={hint} className="basis-full text-body-xs-regular text-secondary">
            {t(prefix + (isPossible ? `disclosure.${way}` : `why.${way}`))}{" "}
            {way === "missing" && can("org.ai.manage") && (
              <Link href={`/${workspaceSlug}/settings/ai/?tab=voice`} className="text-accent-primary underline">
                {t(prefix + "why.connect")}
              </Link>
            )}
          </p>
          {isPossible && (
            <Button
              ref={start}
              type="button"
              variant="secondary"
              size="md"
              stretch="auto"
              label={t(prefix + "start")}
              aria-describedby={hint}
              onClick={listen}
            />
          )}
          <Button
            ref={isPossible ? undefined : start}
            type="button"
            variant="ghost"
            size="md"
            stretch="auto"
            label={t(isPossible ? prefix + "cancel" : "common.close")}
            aria-describedby={isPossible ? undefined : hint}
            onClick={cancel}
          />
        </div>
      )}
      {active && (
        <Button type="button" variant="ghost" size="md" stretch="auto" label={t(prefix + "cancel")} onClick={cancel} />
      )}
      <span role="status" className="text-body-xs-regular text-secondary">
        {state && !disclosure ? refusal || t(prefix + state) : ""}
      </span>
    </div>
  );
}
