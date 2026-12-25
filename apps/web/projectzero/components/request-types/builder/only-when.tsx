// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { AddOutline, CloseOutline, EditOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { ProjectZeroConditionBuilder } from "@/projectzero/components/condition-builder/root";
import { isEmptyTree } from "@/projectzero/components/condition-builder/tree";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { conditionText } from "../condition-text";
import { useOperands, withNamed } from "../operands";
import type { TQuestion } from "../types";
import type { TBuilderLanguage } from "./texts-input";

type Props = {
  /** What stands under the condition. */
  what: "question" | "section" | "step" | "chain";
  value: TConditionTree | null | undefined;
  onChange: (value: TConditionTree | undefined) => void;
  /** Those that it can ask about: for a question the ones above it. */
  offered: TQuestion[];
  all: TQuestion[];
  language: TBuilderLanguage;
  /** Why it keeps the type from being published. */
  error?: string;
};

/** A sentence when it is closed, and the conditions when it is open. */
export const OnlyWhen = observer(function OnlyWhen(props: Props) {
  const { what, value, onChange, offered, all, language, error } = props;
  const { t, currentLocale } = useTranslation();
  const operandsOf = useOperands();
  const [isOpen, setIsOpen] = useState(false);
  const [isUnfinished, setIsUnfinished] = useState(false);
  const titleId = useId();

  if (!isOpen && (!value || isEmptyTree(value)))
    return (
      <div className="-ms-2">
        <Button
          variant="ghost"
          size="md"
          stretch="auto"
          icon={<Icon icon={AddOutline} />}
          label={t("pz-conditions:only_when")}
          onClick={() => setIsOpen(true)}
        />
      </div>
    );

  const properties = withNamed(value, operandsOf(offered, language), operandsOf(all, language), t);
  return (
    <section aria-labelledby={titleId} className="flex flex-col gap-1.5">
      <div className="flex min-h-7 items-center justify-between gap-2">
        <h3 id={titleId} className="text-body-xs-medium text-primary">
          {t("pz-conditions:only_when")}
        </h3>
        {isOpen ? (
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={t("pz-conditions:done")}
            onClick={() => setIsOpen(false)}
          />
        ) : (
          <span className="flex shrink-0">
            <IconButton
              variant="ghost"
              size="sm"
              icon={<Icon icon={EditOutline} />}
              aria-label={t("pz-conditions:change")}
              onClick={() => setIsOpen(true)}
            />
            <IconButton
              variant="ghost"
              size="sm"
              icon={<Icon icon={CloseOutline} />}
              aria-label={t("pz-conditions:remove")}
              onClick={() => onChange(undefined)}
            />
          </span>
        )}
      </div>
      {isOpen ? (
        <>
          <ProjectZeroConditionBuilder
            value={value ?? {}}
            onChange={(tree) => onChange(isEmptyTree(tree) ? undefined : tree)}
            onIncompleteChange={setIsUnfinished}
            emptyMessage={t(`pz-conditions:always.${what}`)}
            properties={properties}
          />
          <p className="text-caption-md-regular text-tertiary">
            {t(isUnfinished ? "pz-conditions:not_finished" : `pz-conditions:about.${what}`)}
          </p>
        </>
      ) : (
        <p className="text-body-xs-regular break-words text-secondary">
          {conditionText(value!, properties, { t, locale: currentLocale })}
        </p>
      )}
      {error && (
        <p role="alert" className="text-caption-md-regular text-danger-primary">
          {error}
        </p>
      )}
    </section>
  );
});
