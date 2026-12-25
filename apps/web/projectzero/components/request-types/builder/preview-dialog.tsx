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
import { ProjectZeroFormRenderer } from "@/projectzero/components/forms/form-renderer";
import type { TAnswers, TForm } from "@/projectzero/components/forms/types";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { DEPARTMENT_OPERAND, formAfter } from "../conditions";
import type { TFormDraft, TRequestType } from "../types";
import { LanguageSwitch } from "./language-switch";
import type { TBuilderLanguage } from "./texts-input";

/** Questions that were never saved have no ID yet, so their key stands in for it. */
const asForm = ({ sections }: TFormDraft): TForm => ({
  sections: sections.map((section) => ({
    ...section,
    questions: section.questions.map((question) => ({
      ...question,
      field_id: question.field_id ?? question.key,
      options: question.options.map(({ key, id, label }) => ({ id: id ?? key, key, label })),
    })),
  })),
});

type Props = { type: TRequestType; language: TBuilderLanguage; onClose: () => void };

/** The form as people will see it. The fields can be tried, and nothing is saved. */
export function PreviewDialog({ type, language: first, onClose }: Props) {
  const { t } = useTranslation();
  const [language, setLanguage] = useState(first);
  const [answers, setAnswers] = useState<TAnswers>({});
  const { my_departments: mine = [], calendar, draft } = type;
  const known = new Map(mine.length > 0 ? [[DEPARTMENT_OPERAND, new Set(mine)]] : []);
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="lg">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-request-types:preview.title")}</DialogTitle>
            </DialogHeading>
            <LanguageSwitch value={language} onChange={setLanguage} />
          </DialogHeader>
          <DialogBody>
            <div dir={language === "ar" ? "rtl" : "ltr"} lang={language} className="flex flex-col gap-6 pb-2">
              <h2 className="text-h5-medium text-primary">{inLanguage(type.name, language)}</h2>
              <ProjectZeroFormRenderer
                form={formAfter({ ...asForm(draft.form), calendar }, answers, known).form}
                values={answers}
                onChange={(fieldId, value) => setAnswers((before) => ({ ...before, [fieldId]: value }))}
                locale={language}
              />
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" onClick={onClose} label={t("close")} />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
