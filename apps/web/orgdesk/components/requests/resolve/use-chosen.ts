// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useRequestCommand } from "../detail/use-request";

/** Shows a chosen value at once, while the server is asked. When the server refuses it, the old one is back. */
export function useChosen<T>(value: T, save: (value: T) => Promise<unknown>) {
  const command = useRequestCommand();
  const [chosen, setChosen] = useState<{ value: T } | null>(null);

  const shown = chosen ? chosen.value : value;

  const choose = async (next: T) => {
    // Not `value`: whoever goes back to it while the server still works on the first choice means it.
    if (next === shown) return;
    const choice = { value: next };
    const forget = () => setChosen((now) => (now === choice ? null : now));
    setChosen(choice);
    await command(() =>
      save(next).catch((refusal) => {
        forget();
        throw refusal;
      })
    );
    forget();
  };

  return [shown, choose] as const;
}
