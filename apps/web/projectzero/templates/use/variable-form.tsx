// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo } from "react";
import { useTranslation } from "@plane/i18n";
import type { TPlanProblem, TVariable } from "@/projectzero/services/template.service";
import { problemOf, questionOf } from "../variables";
import { VariableInput } from "./variable-input";

type Props = {
  variables: TVariable[];
  values: Record<string, unknown>;
  projectId: string | null;
  problems: TPlanProblem[];
  onChange: (key: string, value: unknown) => void;
  disabled?: boolean;
};

/** The draft preview and the published version ask the same questions in the same order. */
export function VariableForm({ variables, values, projectId, problems, disabled, onChange }: Props) {
  const { t } = useTranslation();
  const questions = useMemo(
    () =>
      variables.map((variable) => ({ key: variable.key, variable, question: questionOf(variable, (key) => t(key)) })),
    [variables, t]
  );
  return questions.map(({ key, variable, question }) => {
    const error = problemOf(problems, key);
    return (
      <div key={key} className="flex flex-col gap-1">
        <VariableInput
          variable={variable}
          question={question}
          projectId={projectId ?? undefined}
          value={values[key]}
          disabled={disabled}
          onChange={(value) => onChange(key, value)}
        />
        {error && <p className="text-body-xs-regular text-danger-primary">{error}</p>}
      </div>
    );
  });
}
