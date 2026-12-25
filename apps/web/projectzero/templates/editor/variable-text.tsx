/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Editor } from "@tiptap/core";
import { useTranslation } from "@plane/i18n";
import { LiteTextEditor } from "@/components/editor/lite-text";
import { useWorkspace } from "@/hooks/store/use-workspace";
import type { TVariable } from "@/projectzero/services/template.service";
import {
  descriptionChips,
  descriptionValue,
  titleContent,
  titleNodes,
  tokenName,
  variableNode,
} from "./description-variables";
import { split } from "./tokens";
import { chipClasses, nameOf, VariableChip, VariableMenu } from "./variable-menu";

type Props = {
  value: string;
  variables: TVariable[];
  label: string;
  id: string;
  readOnly: boolean;
  multiline?: boolean;
  problemId?: string;
  onChange: (value: string) => void;
  onNew: () => void;
};

function Title({ value, variables }: { value: string; variables: TVariable[] }) {
  let offset = 0;
  return (
    <>
      {split(value).map((token) => {
        offset += ("text" in token ? token.text : token.expr).length;
        if ("text" in token) return token.text;
        const variable = variables.find((v) => v.key === token.key);
        return variable ? <VariableChip variable={variable} key={variable.key + offset} /> : token.expr;
      })}
    </>
  );
}

/** An outline can contain 500 titles. Mount a single-line editor only for a title being edited. */
export function VariableText({
  value,
  variables,
  label,
  id,
  readOnly,
  multiline = false,
  problemId,
  onChange,
  onNew,
}: Props) {
  const { t, currentLocale } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  const [editing, setEditing] = useState(false);
  const [trigger, setTrigger] = useState<DOMRect | null>(null);
  const instance = useRef<Editor | null>(null);
  const replace = useRef(0);
  const mount = useRef<HTMLDivElement>(null);
  const names = new Map(variables.map((v) => [v.key, nameOf(v, currentLocale)]));
  const latest = useRef({ value, names, onChange });
  latest.current = { value, names, onChange };
  const open = useCallback((rect: DOMRect, length = 0) => {
    replace.current = length;
    setTrigger(rect);
  }, []);
  const close = useCallback(() => {
    setTrigger(null);
    instance.current?.commands.focus();
  }, []);
  const extensions = useMemo(
    () => [
      variableNode({
        label: (key) => latest.current.names.get(key) ?? key,
        ready: (editor) => {
          instance.current = editor;
          editor.view.dom.setAttribute("role", "textbox");
          editor.view.dom.setAttribute("aria-label", label);
          editor.view.dom.setAttribute("aria-multiline", String(multiline));
        },
        open,
        multiline,
        classes: chipClasses,
      }),
    ],
    [open, label, multiline]
  );
  useEffect(() => {
    if (!editing || multiline || readOnly || !mount.current) return;
    const editor = new Editor({
      element: mount.current,
      extensions: [...titleNodes, ...extensions],
      content: titleContent(latest.current.value, latest.current.names),
      autofocus: "end",
      injectCSS: false,
      editorProps: {
        attributes: {
          role: "textbox",
          "aria-label": label,
          dir: "auto",
          class: "min-h-5 w-full outline-none whitespace-pre-wrap break-words",
        },
        handleKeyDown: (_view, event) => {
          if (event.key !== "Enter" || event.isComposing) return false;
          editor.commands.blur();
          return true;
        },
        handlePaste(view, event) {
          const text = event.clipboardData?.getData("text/plain");
          if (!text) return false;
          view.dispatch(view.state.tr.insertText(text.replace(/[\r\n]+/g, " ")));
          return true;
        },
      },
      onUpdate: ({ editor: current }) => latest.current.onChange(current.getText()),
    });
    instance.current = editor;
    return () => {
      instance.current = null;
      editor.destroy();
    };
  }, [editing, extensions, multiline, readOnly, label]);
  useEffect(() => {
    const editor = instance.current;
    if (!editor || editor.isDestroyed) return;
    if (multiline) {
      if (descriptionValue(editor.getHTML()) !== value && !editor.isFocused)
        editor.commands.setContent(descriptionChips(value, latest.current.names), { emitUpdate: false });
    } else if (editor.getText() !== value)
      editor.commands.setContent(titleContent(value, latest.current.names), { emitUpdate: false });
  }, [value, multiline]);
  const pick = (key: string) => {
    const editor = instance.current;
    if (!editor || editor.isDestroyed) return;
    const { from, to } = editor.state.selection;
    editor
      .chain()
      .focus()
      .insertContentAt(
        { from: Math.max(multiline ? 1 : 0, from - replace.current), to },
        { type: tokenName, attrs: { key, expr: "{{" + key + "}}" } }
      )
      .run();
    setTrigger(null);
  };
  const placeholder = t("pz-templates:editor.title_placeholder", { example: "{{name}}" });
  return (
    <div className="flex min-w-0 flex-1 items-start gap-1">
      {multiline ? (
        <div className="min-w-0 flex-1 rounded-md border border-subtle bg-surface-1 px-2 py-1 focus-within:border-accent-strong">
          <LiteTextEditor
            id={id}
            editable={!readOnly}
            extensions={extensions}
            initialValue={descriptionChips(value || "<p></p>", names)}
            workspaceId={currentWorkspace?.id ?? ""}
            workspaceSlug={currentWorkspace?.slug ?? ""}
            disabledExtensions={["image", "mention"]}
            uploadFile={async () => ""}
            duplicateFile={async () => ""}
            placeholder={label}
            showSubmitButton={false}
            variant="full"
            editorClassName="min-h-20"
            onChange={(_json, html) => latest.current.onChange(descriptionValue(html))}
          />
        </div>
      ) : editing && !readOnly ? (
        <div
          id={id}
          ref={mount}
          aria-describedby={problemId}
          className="min-h-8 min-w-0 flex-1 rounded-md border border-transparent bg-surface-1 px-2 py-1 text-body-sm-regular focus-within:border-accent-strong"
        />
      ) : (
        <div
          id={id}
          dir="auto"
          role="textbox"
          aria-readonly={readOnly}
          aria-label={label}
          tabIndex={readOnly ? -1 : 0}
          aria-invalid={!!problemId}
          aria-describedby={problemId}
          onFocus={() => !readOnly && setEditing(true)}
          className="min-h-8 min-w-0 flex-1 cursor-text rounded-md border border-transparent px-2 py-1 text-body-sm-medium break-words hover:border-subtle aria-invalid:border-danger-strong"
        >
          {value ? <Title value={value} variables={variables} /> : <span className="text-tertiary">{placeholder}</span>}
        </div>
      )}
      {!readOnly && (
        <VariableMenu
          variables={variables.filter((v) => multiline || v.type !== "long_text")}
          trigger={trigger}
          open={(rect) => {
            if (!multiline) setEditing(true);
            open(rect);
          }}
          onPick={pick}
          onClose={close}
          onNew={() => {
            setTrigger(null);
            setEditing(false);
            onNew();
          }}
          label={t(multiline ? "pz-templates:editor.insert_description" : "pz-templates:editor.put_variable")}
        />
      )}
    </div>
  );
}
