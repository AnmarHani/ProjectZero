// SPDX-License-Identifier: AGPL-3.0-only

import { useLocation, useNavigate, useSearchParams } from "react-router";

/** Which request is open over a list. It is in the address, so reload keeps it and Back closes it. */
export function useOpenRequest() {
  const navigate = useNavigate();
  const { state } = useLocation();
  const [params, setParams] = useSearchParams();
  const number = params.get("request");
  return {
    number,
    open: (next: string) =>
      setParams(
        (current) => {
          current.set("request", next);
          return current;
        },
        number ? { replace: true, state } : { state: { isOverList: true } }
      ),
    close: () =>
      state?.isOverList
        ? navigate(-1)
        : setParams(
            (current) => {
              current.delete("request");
              return current;
            },
            { replace: true }
          ),
  };
}
