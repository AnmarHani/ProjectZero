// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ComponentType } from "react";
import type { FieldType } from "../../model";
import { AnswersField } from "./answers";
import {
  ChoiceField,
  ConnectionField,
  FieldField,
  ItemField,
  LabelsField,
  PeopleField,
  ProjectField,
  StatusesField,
  StatusField,
  SwitchField,
  WhereField,
} from "./choose";
import type { ControlProps } from "./frame";
import { CasesField, ChangesField, CodesField, CompareField, ConditionsField, InputsField, RowsField } from "./lists";
import { TextField } from "./text";
import { DateField, DurationField, NumberField, RepeatField, TimeField } from "./time";

// Made when it is asked for, because lists have settings of their own and lead back here.
const controls = (): Record<FieldType, ComponentType<ControlProps>> => ({
  text: TextField,
  long_text: TextField,
  url: TextField,
  json: TextField,
  code: TextField,
  file: TextField,
  number: NumberField,
  switch: SwitchField,
  choice: ChoiceField,
  choices: ChoiceField,
  people: PeopleField,
  project: ProjectField,
  where: WhereField,
  status: StatusField,
  statuses: StatusesField,
  field: FieldField,
  labels: LabelsField,
  item: ItemField,
  connection: ConnectionField,
  changes: ChangesField,
  conditions: ConditionsField,
  compare: CompareField,
  rows: RowsField,
  inputs: InputsField,
  cases: CasesField,
  codes: CodesField,
  answers: AnswersField,
  repeat: RepeatField,
  duration: DurationField,
  date: DateField,
  time: TimeField,
});

/** The control of a setting by its type alone, so that a new step needs nothing here. */
export function FieldControl(props: Omit<ControlProps, "label">) {
  const { field } = props;
  // A type that this version of the page does not know is still a text for those who know what it takes.
  const Control = controls()[field.type] ?? TextField;
  return <Control {...props} label={field.label ?? field.key.replaceAll("_", " ")} />;
}
