// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useRef, useState } from "react";
import { useParams } from "next/navigation";
import { InputField } from "@makeplane/propel/components/input-field";
import { Button } from "@makeplane/propel/components/button";
import {
  Menu,
  MenuContent,
  MenuGroup,
  MenuItem,
  MenuLabel,
  MenuSeparator,
  MenuTrigger,
} from "@makeplane/propel/components/menu";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import { TextBody } from "../bodies/text";
import { dataWidgets, documentVariable, insertVariable } from "../text-variables";
import type { TDashboard, TFilterTree } from "../types";
import { describe, LONGEST_TEXT } from "./spec";

type Props = {
  dashboard: TDashboard;
  cardId: string;
  visitFilters: TFilterTree;
  text: string;
  error?: string;
  onChange: (text: string) => void;
};

export function TextField({ dashboard, cardId, visitFilters, text, error, onChange }: Props) {
  const { t, currentLocale } = useTranslation();
  const area = useRef<HTMLTextAreaElement | null>(null);
  const [tooLong, setTooLong] = useState(false);
  const { workspaceSlug } = useParams<{ workspaceSlug: string }>();
  const [link, setLink] = useState<string | null>(null);
  const [invalidLink, setInvalidLink] = useState(false);
  const widgets = dataWidgets(dashboard.cards, cardId);

  const insert = (name: string) => {
    const start = area.current?.selectionStart ?? text.length;
    const end = area.current?.selectionEnd ?? start;
    const next = insertVariable(text, name, start, end);
    setTooLong(!next);
    if (!next) return;
    onChange(next.text);
    requestAnimationFrame(() => area.current?.setSelectionRange(next.caret, next.caret));
  };

  return (
    <div data-pz-invalid={error ? true : undefined} className="flex flex-col gap-2">
      <TextAreaField
        ref={(element: HTMLElement | null) => {
          area.current = element instanceof HTMLTextAreaElement ? element : null;
        }}
        size="lg"
        autoResize
        maxRows={12}
        maxLength={LONGEST_TEXT}
        dir="auto"
        label={t("pz-dashboards:editor.text")}
        placeholder={t("pz-dashboards:editor.text_placeholder")}
        value={text}
        onChange={(event) => {
          setTooLong(false);
          onChange(event.target.value);
        }}
        error={tooLong ? t("pz-dashboards:variables.no_room") : error}
      />
      <div className="flex flex-wrap gap-2">
        <Menu>
          <MenuTrigger
            render={
              <Button
                type="button"
                size="md"
                stretch="auto"
                variant="secondary"
                label={t("pz-dashboards:variables.insert")}
              />
            }
          />
          <MenuContent finalFocus={area}>
            <MenuItem label={t("pz-dashboards:variables.dashboard")} onClick={() => insert("dashboard")} />
            <MenuItem label={t("pz-dashboards:variables.viewer")} onClick={() => insert("viewer")} />
            <MenuItem label={t("pz-dashboards:variables.today")} onClick={() => insert("today")} />
            {widgets.length > 0 && (
              <>
                <MenuSeparator />
                <MenuGroup>
                  <MenuLabel>{t("pz-dashboards:variables.totals")}</MenuLabel>
                  {widgets.map((widget) => (
                    <MenuItem
                      key={widget.id}
                      label={widget.title || describe(widget.spec, {}, currentLocale)}
                      description={
                        widget.spec.measures?.length === 2 && !widget.spec.combine
                          ? t("pz-dashboards:variables.first")
                          : undefined
                      }
                      onClick={() => insert(`widget:${widget.id}`)}
                    />
                  ))}
                </MenuGroup>
              </>
            )}
          </MenuContent>
        </Menu>
        <Button
          type="button"
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("pz-dashboards:presets.doc")}
          onClick={() => {
            setInvalidLink(false);
            setLink(link === null ? "" : null);
          }}
        />
      </div>
      {link !== null && (
        <div className="flex flex-col items-start gap-2 rounded-md border border-subtle p-2">
          <div className="w-full">
            <InputField
              type="text"
              dir="ltr"
              orientation="vertical"
              size="md"
              label={t("pz-dashboards:presets.paste")}
              error={invalidLink ? t("pz-dashboards:presets.invalid_doc") : undefined}
              value={link}
              onChange={(event) => {
                setLink(event.target.value);
                setInvalidLink(false);
              }}
            />
          </div>
          <Button
            type="button"
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-dashboards:presets.insert_doc")}
            disabled={!link.trim()}
            onClick={() => {
              const token = documentVariable(link, window.location.origin, workspaceSlug);
              if (!token) return setInvalidLink(true);
              insert(token);
              setLink(null);
            }}
          />
        </div>
      )}
      {text.includes("{{") && (
        <div className="flex min-w-0 flex-col gap-1 rounded-md border border-subtle bg-layer-1 p-3">
          <span className="text-caption-sm-medium text-tertiary">{t("pz-dashboards:editor.preview_badge")}</span>
          <TextBody dashboard={dashboard} cardId={cardId} visitFilters={visitFilters} text={text} />
        </div>
      )}
    </div>
  );
}
