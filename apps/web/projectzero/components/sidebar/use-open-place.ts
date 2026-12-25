// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import useLocalStorage from "@/hooks/use-local-storage";

/** Whether a department or a folder is open. Kept for the next visit, and opened when its page comes up. */
export function useOpenPlace(id: string, isHere: boolean) {
  const { storedValue, setValue: setIsOpen } = useLocalStorage(`pz_place_open_${id}`, false);
  useEffect(() => {
    if (isHere) setIsOpen(true);
  }, [isHere, setIsOpen]);
  return { isOpen: !!storedValue, setIsOpen };
}
