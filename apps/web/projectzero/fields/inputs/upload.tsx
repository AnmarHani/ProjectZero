// SPDX-License-Identifier: AGPL-3.0-only

import { useContext, useState } from "react";
import { AddFiles } from "../add-files";
import { FileRow } from "../file-row";
import { filesOf } from "../types";
import { FormFiles, choose, forget } from "../uploads";
import { FieldFrame } from "./frame";
import type { TInputProps } from "./frame";

/** Files from the computer, as the answer to a question. They are sent together with the form. */
export function UploadInput(props: TInputProps) {
  const { field, value, onChange, disabled, error, compact, id, label, description } = props;
  const { limits, count } = useContext(FormFiles);
  const [problem, setProblem] = useState("");
  const files = filesOf(value);
  const isSingle = field.type === "file";

  const add = (added: File[]) => {
    const values = added.map(choose);
    if (isSingle) files.forEach(forget);
    onChange(isSingle ? values[0] : [...files, ...values]);
  };
  const remove = (file: (typeof files)[number]) => {
    forget(file);
    setProblem("");
    const rest = files.filter((one) => one !== file);
    onChange(isSingle || rest.length === 0 ? null : rest);
  };

  return (
    <FieldFrame
      compact={compact}
      id={id}
      label={label}
      description={description}
      required={field.required}
      error={problem || error}
    >
      {files.length > 0 && (
        <ul className="flex flex-col gap-1">
          {files.map((file) => (
            <FileRow key={file.id} file={file} onRemove={() => remove(file)} disabled={disabled} />
          ))}
        </ul>
      )}
      <div>
        <AddFiles
          limits={limits}
          room={limits.most - count + (isSingle ? files.length : 0)}
          onAdd={add}
          onProblem={setProblem}
          single={isSingle}
          disabled={disabled}
        />
      </div>
    </FieldFrame>
  );
}
