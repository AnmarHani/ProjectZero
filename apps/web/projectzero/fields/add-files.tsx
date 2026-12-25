// SPDX-License-Identifier: AGPL-3.0-only

import { useRef, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { AttachOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { fileProblem } from "./uploads";
import type { TFileLimits } from "./uploads";

type Props = {
  limits: TFileLimits;
  /** How many more there is room for. */
  room: number;
  onAdd: (files: File[]) => void;
  /** What was refused, as text. "" once something else was chosen. */
  onProblem: (problem: string) => void;
  /** One file only, which takes the place of the one before. */
  single?: boolean;
  /** Only the sign, beside other buttons. */
  isSmall?: boolean;
  disabled?: boolean;
  loading?: boolean;
};

/** The button that opens the file window of the computer. */
export function AddFiles({ limits, room, onAdd, onProblem, single, isSmall, disabled, loading }: Props) {
  const { t } = useTranslation();
  const input = useRef<HTMLInputElement>(null);
  // The same file can be chosen again after it was removed.
  const [round, setRound] = useState(0);
  const label = t(`pz-fields:${single ? "add_file" : "add_files"}`);

  const add = (files: File[]) => {
    setRound(round + 1);
    if (files.length === 0) return;
    const refused = files.flatMap((file) => {
      const problem = fileProblem(file, limits);
      return problem ? [{ file, problem }] : [];
    });
    const good = files.filter((file) => refused.every((one) => one.file !== file));
    const taken = good.slice(0, Math.max(room, 0));
    if (taken.length < good.length) onProblem(t("pz-fields:file_problem.too_many", { most: limits.most }));
    else if (refused[0])
      onProblem(
        t(`pz-fields:file_problem.${refused[0].problem}`, {
          name: refused[0].file.name,
          size: Math.floor(limits.bytes / 1024 ** 2),
        })
      );
    else onProblem("");
    if (taken.length > 0) onAdd(taken);
  };

  const common = { disabled, loading, onClick: () => input.current?.click() };
  return (
    <>
      <input
        key={round}
        ref={input}
        type="file"
        multiple={!single}
        className="hidden"
        aria-label={label}
        onChange={({ target }) => add([...(target.files ?? [])])}
      />
      {isSmall ? (
        <Tooltip label={label}>
          <IconButton {...common} variant="ghost" size="md" aria-label={label} icon={<Icon icon={AttachOutline} />} />
        </Tooltip>
      ) : (
        <Button
          {...common}
          variant="secondary"
          size="md"
          stretch="auto"
          icon={<Icon icon={AttachOutline} />}
          label={label}
        />
      )}
    </>
  );
}
