// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { RefObject } from "react";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { AiStar1Outline } from "@makeplane/propel/icons";
import type { EditorRefApi } from "@plane/editor";
import { useTranslation } from "@plane/i18n";
import { AiPanel } from "./panel";
import { htmlOf, selectedText, textOf } from "./text";

type Props = {
  editorRef: RefObject<EditorRefApi | null>;
  /** The title of the work item, from which a first description can be written. */
  title: string;
};

const BUTTON = "flex items-center gap-1 rounded-sm bg-surface-2 px-1.5 py-1 text-caption-sm-regular hover:bg-layer-1";

/** The AI buttons under a description. They work on what is selected, or on the whole description. */
export function DescriptionAi({ editorRef, title }: Props) {
  const { t } = useTranslation();
  const [opened, setOpened] = useState<{ text: string; isSelection: boolean; suggestion?: string }>();

  const whole = () => editorRef.current?.getDocument().html ?? "";
  const open = () => {
    const selection = selectedText(editorRef.current);
    setOpened({ text: selection || textOf(whole()), isSelection: Boolean(selection) });
  };
  const put = (isBelow: boolean) => (answer: string) => {
    const editor = editorRef.current;
    if (opened?.isSelection) editor?.insertText(htmlOf(answer), isBelow);
    else editor?.setEditorValue(`${opened?.text && isBelow ? whole() : ""}${htmlOf(answer)}`, true);
  };

  return (
    <Popover open={Boolean(opened)} onOpenChange={(isOpen) => !isOpen && setOpened(undefined)}>
      {title.trim() && (
        <button
          type="button"
          className={BUTTON}
          onClick={() =>
            setOpened({ text: "", isSelection: false, suggestion: t("pz-ai:draft_for", { title: title.trim() }) })
          }
        >
          <AiStar1Outline className="size-3.5" aria-hidden="true" />
          {t("pz-ai:from_title")}
        </button>
      )}
      <PopoverTrigger openOnClick={false} render={<button type="button" className={BUTTON} onClick={open} />}>
        <AiStar1Outline className="size-4" aria-hidden="true" />
        {t("pz-ai:button")}
      </PopoverTrigger>
      <PopoverContent variant="rich" side="top" align="end" aria-label={t("pz-ai:button")}>
        <PopoverBody>
          {opened && (
            <AiPanel
              text={opened.text}
              suggestion={opened.suggestion}
              onInsert={put(true)}
              onReplace={put(false)}
              onClose={() => setOpened(undefined)}
            />
          )}
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
}
