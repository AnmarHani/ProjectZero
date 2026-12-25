// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import { reorderWithEdge } from "@atlaskit/pragmatic-drag-and-drop-hitbox/util/reorder-with-edge";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Input } from "@makeplane/propel/components/input";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { InputGroup } from "@makeplane/propel/elements/input";
import { Swatch } from "@makeplane/propel/elements/swatch";
import { AddOutline } from "@makeplane/propel/icons";
import { ColorSwatchPicker } from "@plane/blocks/common";
import { LABEL_COLOR_OPTIONS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { ProposedIcon } from "@/projectzero/ai/fill-bar";
import { swap } from "@/projectzero/components/request-types/builder/form-edit";
import { LanguageSwitch } from "@/projectzero/components/request-types/builder/language-switch";
import { MoveMenu } from "@/projectzero/components/request-types/builder/move-menu";
import { textsInput } from "@/projectzero/components/request-types/builder/texts-input";
import type { TBuilderLanguage } from "@/projectzero/components/request-types/builder/texts-input";
import { GripRow } from "@/projectzero/components/grip-row";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { optionKey } from "./draft";
import type { TDraftOption } from "./draft";
import type { TPanelProps } from "./type-panels";

/** As many as the server takes. */
const MOST = 200;

/** The options of a dropdown or of labels: their names, colours and order. */
export function OptionsEditor({ config: { options }, onConfigChange, errors, proposed }: TPanelProps) {
  const { t, currentLocale } = useTranslation();
  const [language, setLanguage] = useState<TBuilderLanguage>(currentLocale === "ar" ? "ar" : "en");
  const listId = useId();
  const write = (next: TDraftOption[]) => onConfigChange({ options: next });
  const change = (option: TDraftOption, values: Partial<TDraftOption>) =>
    write(options.map((one) => (one === option ? { ...one, ...values } : one)));
  const add = () => {
    const color = LABEL_COLOR_OPTIONS[options.length % LABEL_COLOR_OPTIONS.length].toLowerCase();
    if (options.length < MOST)
      write([...options, { key: crypto.randomUUID(), id: null, label: { en: "", ar: "" }, color }]);
  };
  const move = (index: number, by: -1 | 1) => {
    const next = swap(options, index, by);
    return next && (() => write(next));
  };

  return (
    <fieldset
      tabIndex={-1}
      data-pz-invalid={errors.options ? true : undefined}
      aria-describedby={errors.options && `${listId}-error`}
      className="flex flex-col gap-1.5 outline-none"
    >
      <legend className="sr-only">{t("pz-field-settings:options.title")}</legend>
      <div className="flex items-center justify-between gap-2">
        <span aria-hidden className="text-body-xs-medium text-primary">
          {t("pz-field-settings:options.title")}
        </span>
        <div className="w-fit">
          <LanguageSwitch value={language} onChange={setLanguage} />
        </div>
      </div>
      <div className="flex flex-col gap-0.5">
        {options.map((option, index) => {
          const { onChange, ...input } = textsInput(option.label, language, (label) => change(option, { label }));
          const number = t("pz-field-settings:options.option", { number: index + 1 });
          const name = inLanguage(option.label, language) || number;
          return (
            <GripRow
              key={option.key}
              listId={listId}
              index={index}
              onDrop={(from, edge) =>
                write(
                  reorderWithEdge({
                    list: options,
                    startIndex: from,
                    indexOfTarget: index,
                    closestEdgeOfTarget: edge,
                    axis: "vertical",
                  })
                )
              }
            >
              <Popover>
                <PopoverTrigger
                  render={
                    <IconButton
                      variant="secondary"
                      size="lg"
                      aria-label={t("pz-field-settings:options.color", { name })}
                      icon={<Swatch fill={option.color} />}
                    />
                  }
                />
                <PopoverContent variant="rich" side="bottom" align="start">
                  <ColorSwatchPicker
                    colors={LABEL_COLOR_OPTIONS}
                    value={option.color}
                    onChange={(color) => change(option, { color })}
                  />
                </PopoverContent>
              </Popover>
              <InputGroup size="lg">
                <Input
                  {...input}
                  size="lg"
                  type="text"
                  placeholder={input.placeholder || number}
                  aria-label={number}
                  onChange={onChange}
                  // Writing a list without leaving the keyboard: Enter starts the next option.
                  onKeyDown={(event) => {
                    if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
                    event.preventDefault();
                    add();
                  }}
                  // oxlint-disable-next-line jsx-a11y/no-autofocus -- the option that "Add option" has just made
                  autoFocus={option.id === null && !input.value && index === options.length - 1}
                />
              </InputGroup>
              <ProposedIcon shown={!!proposed?.(optionKey(option.key), language)} />
              <MoveMenu
                label={t("pz-request-types:more", { name })}
                onUp={move(index, -1)}
                onDown={move(index, 1)}
                remove={{
                  label: t("pz-field-settings:options.remove"),
                  onClick: () => write(options.filter((one) => one !== option)),
                }}
              />
            </GripRow>
          );
        })}
      </div>
      {errors.options && (
        <p id={`${listId}-error`} className="text-body-2xs-regular text-danger-primary">
          {errors.options}
        </p>
      )}
      {options.some(({ id }) => id !== null) && (
        <p className="text-caption-md-regular text-tertiary">{t("pz-field-settings:options.kept")}</p>
      )}
      <div>
        <Button
          variant="ghost"
          size="md"
          stretch="auto"
          icon={<Icon icon={AddOutline} />}
          label={t("pz-field-settings:options.add")}
          disabled={options.length >= MOST}
          onClick={add}
        />
      </div>
    </fieldset>
  );
}
