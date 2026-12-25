// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { useParams } from "next/navigation";
import useSWR, { useSWRConfig } from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useAppRouter } from "@/hooks/use-app-router";
import { useUser } from "@/hooks/store/user";
import { trimNames } from "@/projectzero/components/name-fields";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { templateService } from "@/projectzero/services/template.service";
import type { TSaveSource } from "../save-as.store";

const gone = (problem?: TPzError) => problem?.code === "not_found";

export function useSaveAs({ kind, id, title }: TSaveSource, close: () => void) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const router = useAppRouter();
  const { workspaceSlug } = useParams();
  const { mutate: refresh } = useSWRConfig();
  const [names, setNames] = useState(() =>
    /\p{Script=Arabic}/u.test(title) ? { en: "", ar: title.trim() } : { en: title.trim(), ar: "" }
  );
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<TPzError>();
  const [asVariables, setAsVariables] = useState(true);
  const source = { kind, id };
  // The preview with variables counts distinct people. Ask for the plain preview only if the checkbox changes.
  const cacheKey = ["pz-template-save", user?.id, currentLocale, kind, id];
  const options = { revalidateOnFocus: false, shouldRetryOnError: false };
  const converted = useSWR(
    user ? [...cacheKey, true] : null,
    () => templateService.previewFrom({ source, people_as_variables: true }),
    options
  );
  const people = converted.data?.counts.variables ?? 0;
  const plain = useSWR(
    !asVariables && people ? [...cacheKey, false] : null,
    () => templateService.previewFrom({ source, people_as_variables: false }),
    options
  );
  const selected = asVariables || !people ? converted : plain;
  const error: TPzError | undefined = converted.error ?? selected.error;
  const message = (problem: TPzError) =>
    gone(problem) ? t("pz-templates:save.gone." + kind) : problem.message || t("pz-common:try_again");
  const preview = error ? undefined : selected.data;
  const name = trimNames(names);
  const ready = !!preview && !busy && !gone(failure) && !!(name.en || name.ar);
  async function save() {
    if (!ready) return;
    setBusy(true);
    setFailure(undefined);
    try {
      const saved = await templateService.saveFrom({ source, name, people_as_variables: asVariables && people > 0 });
      close();
      void refresh((key) => Array.isArray(key) && key[0] === "pz-templates");
      setToast({
        type: "success",
        title: t("pz-templates:save.saved"),
        actionItems: [
          {
            label: t("pz-templates:save.open"),
            primary: true,
            onClick: () => router.push(`/${String(workspaceSlug)}/templates/${saved.id}`),
          },
        ],
      });
    } catch (refusal) {
      setFailure(refusal as TPzError);
    } finally {
      setBusy(false);
    }
  }
  return {
    names,
    setNames,
    people,
    asVariables,
    setAsVariables,
    preview,
    ready,
    busy,
    save,
    error: error && message(error),
    failure: failure && message(failure),
    retry: converted.error ? converted.mutate : selected.mutate,
  };
}
