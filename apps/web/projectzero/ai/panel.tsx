// SPDX-License-Identifier: AGPL-3.0-only

import { useLayoutEffect, useRef, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { TextArea, TextAreaGroup } from "@makeplane/propel/components/text-area";
import { AiStar1Outline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { appendDictation } from "./dictation";
import { DictationControl } from "./dictation-control";
import { isArabic } from "./text";
import { useAiWriting } from "./use-ai-writing";
import type { TAiRequest } from "./write";

type Props = {
  /** What the answer is about. Empty when there is nothing yet. */
  text: string;
  /** Filled in, and changed or sent by the person. */
  suggestion?: string;
  onInsert: (answer: string) => void;
  onReplace: (answer: string) => void;
  onClose: () => void;
};

/** Help with writing: say what to do, watch the answer arrive, and only then decide whether to use it. */
export function AiPanel({ text, suggestion = "", onInsert, onReplace, onClose }: Props) {
  const { t } = useTranslation();
  const { moment, answer, position, seconds, error, isBusy, ask, askAgain, stop, discard } = useAiWriting();
  const [instruction, setInstruction] = useState(suggestion);
  const time = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

  const other = isArabic(text) ? "en" : "ar";
  const ready: [string, Pick<TAiRequest, "action" | "target_language">][] = [
    ["improve", { action: "improve" }],
    ["shorter", { action: "shorter" }],
    ["fix", { action: "fix" }],
    [`to_${other}`, { action: "translate", target_language: other }],
  ];

  const askForInstruction = () => {
    if (instruction.trim()) void ask({ action: "custom", text, instruction: instruction.trim() });
  };
  const use = (put: Props["onInsert"]) => () => {
    put(answer);
    onClose();
  };

  // The newest line stays in view, unless the person has scrolled up to read.
  const box = useRef<HTMLDivElement>(null);
  const follows = useRef(true);
  useLayoutEffect(() => {
    if (box.current && follows.current) box.current.scrollTop = box.current.scrollHeight;
  }, [answer]);

  const status = {
    before: "",
    waiting: t("pz-ai:waiting"),
    writing: t("pz-ai:writing"),
    done: t("pz-ai:done"),
    stopped: t("pz-ai:stopped"),
    failed: error || t("pz-ai:unreachable"),
  }[moment];
  const button = { size: "sm", stretch: "auto" } as const;

  return (
    <div className="flex w-112 max-w-full flex-col gap-3">
      {text && (
        <div className="rounded-md bg-layer-1 px-3 py-2 text-body-xs-regular text-secondary">
          <p dir="auto" className="line-clamp-2">
            {text}
          </p>
        </div>
      )}

      {moment === "before" && (
        <>
          {text && (
            <div className="flex flex-wrap gap-2">
              {ready.map(([key, request]) => (
                <Button
                  key={key}
                  {...button}
                  variant="secondary"
                  label={t(`pz-ai:${key}`)}
                  onClick={() => void ask({ ...request, text })}
                />
              ))}
            </div>
          )}
          <TextAreaGroup resize="none">
            <TextArea
              size="md"
              surface="field"
              autoResize
              maxRows={5}
              dir={instruction ? "auto" : undefined}
              aria-label={t("pz-ai:instruction")}
              placeholder={t(text ? "pz-ai:tell" : "pz-ai:tell_nothing_yet")}
              value={instruction}
              onChange={(event) => setInstruction(event.target.value)}
              onKeyDown={(event) => {
                if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
                // The form behind it would be sent as well.
                event.preventDefault();
                event.stopPropagation();
                askForInstruction();
              }}
            />
          </TextAreaGroup>
          <DictationControl onText={(spoken) => setInstruction((draft) => appendDictation(draft, spoken))} />
        </>
      )}

      {moment !== "before" && (
        <div className="flex flex-col gap-1">
          <p className="flex items-center gap-2 text-body-xs-medium text-secondary">
            <AiStar1Outline className={isBusy ? "size-4 animate-pulse" : "size-4"} aria-hidden="true" />
            <span role="status" className={moment === "failed" ? "text-danger-primary" : undefined}>
              {status}
            </span>
            {moment !== "failed" && <span className="text-tertiary tabular-nums">{time}</span>}
          </p>
          {moment === "waiting" && (position > 0 || seconds >= 10) && (
            <p className="text-caption-sm-regular text-tertiary">
              {position > 0 ? t("pz-ai:ahead", { count: position - 1 }) : t("pz-ai:slow")}
            </p>
          )}
          {answer && (
            <div
              ref={box}
              // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- so that the keyboard can scroll it
              tabIndex={0}
              role="group"
              aria-label={t("pz-ai:answer")}
              onScroll={({ currentTarget: { scrollTop, scrollHeight, clientHeight } }) => {
                follows.current = scrollHeight - scrollTop - clientHeight < 24;
              }}
              dir="auto"
              className="max-h-48 overflow-y-auto rounded-md border border-subtle px-3 py-2 text-body-sm-regular whitespace-pre-wrap text-primary outline-none focus-visible:border-accent-strong"
            >
              {answer}
            </div>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2">
        {moment === "before" && (
          <>
            <p className="me-auto text-caption-sm-regular text-tertiary">{t("pz-ai:where_it_goes")}</p>
            <Button {...button} variant="secondary" label={t("close")} onClick={onClose} />
            <Button
              {...button}
              variant="primary"
              label={t("pz-ai:write")}
              disabled={!instruction.trim()}
              onClick={askForInstruction}
            />
          </>
        )}
        {isBusy && <Button {...button} variant="secondary" label={t("pz-ai:stop")} onClick={stop} />}
        {!isBusy && moment !== "before" && (
          <>
            <Button {...button} variant="ghost" label={t("pz-ai:discard")} onClick={discard} />
            <Button {...button} variant="secondary" label={t("pz-ai:again")} onClick={askAgain} />
            {answer && (
              <Button
                {...button}
                variant={moment === "done" && !text ? "primary" : "secondary"}
                label={t(text ? "pz-ai:insert_below" : "pz-ai:insert")}
                onClick={use(onInsert)}
              />
            )}
            {/* Half an answer does not take the place of a whole text. */}
            {moment === "done" && text && (
              <Button {...button} variant="primary" label={t("pz-ai:replace")} onClick={use(onReplace)} />
            )}
          </>
        )}
      </div>
    </div>
  );
}
