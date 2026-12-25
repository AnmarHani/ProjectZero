// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { formService } from "./form.service";
import type { TForm } from "./types";

const isThere = (error: TPzError) => error.code !== "not_found";

export function useForms() {
  const { data: user } = useUser();
  return useSWR<Awaited<ReturnType<typeof formService.list>>, TPzError>(
    user && ["pz-forms", user.id],
    formService.list
  );
}

export function useExamples() {
  const { data: user } = useUser();
  return useSWR<Awaited<ReturnType<typeof formService.examples>>, TPzError>(
    user && ["pz-form-examples", user.id],
    formService.examples,
    { revalidateOnFocus: false }
  );
}

/** The form for whoever works on it. Only the page itself brings it up to date, so that nothing jumps while one writes. */
export function useForm(id: string) {
  const { data: user } = useUser();
  return useSWR<TForm, TPzError>(user && ["pz-form", user.id, id], () => formService.one(id), {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
    shouldRetryOnError: isThere,
  });
}

export function useReloadForms() {
  const { mutate } = useSWRConfig();
  return () => void mutate((key) => Array.isArray(key) && key[0] === "pz-forms");
}

/** Says why something did not work, in the words of the server. */
export function useRefusal() {
  const { t } = useTranslation();
  return (error: unknown) =>
    setToast({ type: "error", title: (error as TPzError).message || t("pz-common:try_again") });
}

/** Makes a form of the reader's own and opens it. `busy` names the one that is being made. */
export function useMakeForm(workspaceSlug: string) {
  const router = useAppRouter();
  const reload = useReloadForms();
  const refuse = useRefusal();
  const [busy, setBusy] = useState<string | null>(null);
  const make = async (key: string, create: () => Promise<TForm>) => {
    if (busy) return;
    setBusy(key);
    try {
      const { id } = await create();
      reload();
      router.push(`/${workspaceSlug}/forms/${id}/`);
    } catch (error) {
      refuse(error);
    }
    setBusy(null);
  };
  return {
    busy,
    copy: (id: string) => make(id, () => formService.copy(id)),
    fromExample: (key: string) => make(key, () => formService.create({ example: key })),
    describe: (description: string) => make("describe", () => formService.create({ description })),
    startEmpty: () => make("empty", () => formService.create({})),
    from: (create: () => Promise<TForm>) => make("import", create),
  };
}
