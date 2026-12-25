// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { isEqual, sortBy, uniq } from "lodash-es";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { copyTextToClipboard } from "@plane/utils";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { signInSettingsService as service } from "@/projectzero/services/signin-settings.service";
import type { TGoogleMethod } from "@/projectzero/services/signin-settings.service";
import { TestResult } from "./test-result";

/** In the order in which the server keeps them. */
const domainsOf = (text: string) =>
  sortBy(
    uniq(
      text
        .toLowerCase()
        .split(/[\s,;،]+/)
        .filter(Boolean)
    )
  );
/** The server ends a test after ten minutes. */
const LONGEST_WAIT = 10 * 60 * 1000;

type Props = {
  saved: TGoogleMethod;
  isWaiting: boolean;
  onWait: (isWaiting: boolean) => void;
  onChanged: (saved: TGoogleMethod) => void;
};

/** What Google gave the organization, and a test of it. */
export function GoogleForm({ saved, isWaiting, onWait, onChanged }: Props) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState({
    client_id: saved.client_id,
    client_secret: "",
    domains: saved.allowed_domains.join(", "),
  });
  const [busy, setBusy] = useState<"save" | "test" | null>(null);
  const [refused, setRefused] = useState<string[]>([]);
  const [problem, setProblem] = useState("");
  const [isCopied, setIsCopied] = useState(false);
  const testedBefore = useRef<string>(undefined);

  const { client_id, client_secret } = typed;
  const allowed_domains = domainsOf(typed.domains);
  const isOtherClient = client_id !== saved.client_id;
  // The server deletes a secret that belonged to another client.
  const isSecretLost = saved.secret_set && isOtherClient && !client_secret;
  const isChanged = isOtherClient || !!client_secret || !isEqual(allowed_domains, saved.allowed_domains);
  const isReady = !!saved.client_id && saved.secret_set && saved.allowed_domains.length > 0;

  const testedAt = saved.last_test?.at;
  useEffect(() => {
    if (!isWaiting) return undefined;
    if (testedAt && testedAt !== testedBefore.current) return onWait(false);
    const end = setTimeout(() => onWait(false), LONGEST_WAIT);
    return () => clearTimeout(end);
  }, [isWaiting, onWait, testedAt]);

  const change = (values: Partial<typeof typed>) => {
    setTyped({ ...typed, ...values });
    setRefused([]);
    setProblem("");
  };

  const { fixed_by } = saved;
  /** What a field says that the server's own file decides. */
  const fixed = (variable: string | undefined) =>
    variable ? { disabled: true, description: t("pz-settings:fixed_by", { variable }) } : undefined;

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setBusy("save");
    setProblem("");
    onWait(false);
    try {
      const typedNow = { client_id, allowed_domains, ...(client_secret && { client_secret }) };
      // Other settings need another test, so a method that is on goes off.
      const values = { ...typedNow, ...(saved.enabled && { enabled: false }) };
      onChanged(await service.saveGoogle(fixed_by.client_id ? { allowed_domains } : values));
    } catch (refusal) {
      const { details, message } = refusal as TPzError;
      const fields = Object.keys((details?.fields as object) ?? {});
      setRefused(fields);
      if (!fields.length) setProblem(message || t("pz-settings:try_again"));
    } finally {
      setBusy(null);
    }
  };

  const test = async () => {
    setBusy("test");
    setProblem("");
    testedBefore.current = testedAt;
    // Opened at the click itself, because browsers block a window that comes later.
    const opened = window.open("", "_blank", "popup,width=520,height=720");
    try {
      const { address, last_test } = await service.testGoogle();
      if (!address) {
        opened?.close();
        return onChanged({ ...saved, last_test });
      }
      if (!opened) return setProblem(t("pz-signin:test.blocked"));
      opened.opener = null;
      opened.location.href = address;
      onWait(true);
    } catch (refusal) {
      opened?.close();
      setProblem((refusal as TPzError).message || t("pz-settings:try_again"));
    } finally {
      setBusy(null);
    }
  };

  const copy = async () => {
    await copyTextToClipboard(saved.callback_address);
    setIsCopied(true);
  };

  const secretHint = () => {
    if (isSecretLost) return t("pz-signin:google.secret_lost");
    return t(saved.secret_set ? "pz-signin:google.secret_saved" : "pz-signin:google.secret_about");
  };

  return (
    <form className="@container flex flex-col gap-5 py-2" onSubmit={(event) => void save(event)} noValidate>
      <div className="grid items-end gap-x-6 gap-y-5 @min-[40rem]:grid-cols-2">
        <InputField
          size="lg"
          orientation="vertical"
          dir="ltr"
          autoComplete="off"
          maxLength={255}
          placeholder="840195096245-0p2t….apps.googleusercontent.com"
          label={t("pz-signin:google.client_id")}
          description={t("pz-signin:google.client_id_about")}
          value={client_id}
          onChange={(event) => change({ client_id: event.target.value.trim() })}
          error={refused.includes("client_id") ? t("pz-signin:google.client_id_refused") : undefined}
          {...fixed(fixed_by.client_id)}
        />
        <InputField
          size="lg"
          orientation="vertical"
          type="password"
          dir="ltr"
          autoComplete="new-password"
          maxLength={500}
          label={t("pz-signin:google.client_secret")}
          description={secretHint()}
          value={client_secret}
          onChange={(event) => change({ client_secret: event.target.value.trim() })}
          {...fixed(fixed_by.client_secret)}
        />
      </div>
      <InputField
        size="lg"
        orientation="vertical"
        dir="ltr"
        placeholder="example.org"
        label={t("pz-signin:google.domains")}
        description={t("pz-signin:google.domains_about")}
        value={typed.domains}
        onChange={(event) => change({ domains: event.target.value })}
        error={refused.includes("allowed_domains") ? t("pz-signin:google.domains_refused") : undefined}
      />
      <div className="flex items-end gap-2">
        <div className="min-w-0 flex-1">
          <InputField
            size="lg"
            orientation="vertical"
            dir="ltr"
            readOnly
            label={t("pz-signin:google.callback")}
            description={t("pz-signin:google.callback_about")}
            value={saved.callback_address}
            onFocus={(event) => event.target.select()}
          />
        </div>
        <Button
          variant="secondary"
          size="lg"
          stretch="auto"
          label={t(isCopied ? "pz-people:links.copied" : "pz-signin:google.copy")}
          aria-label={t("pz-signin:google.callback_copy")}
          onClick={() => void copy()}
        />
      </div>
      {problem && (
        <Banner variant="danger" placement="inline" title={t("pz-settings:not_saved")} description={problem} />
      )}
      {isChanged && saved.enabled && !fixed_by.enabled && (
        <Banner variant="warning" placement="inline" title={t("pz-signin:google.goes_off")} />
      )}
      {!isChanged && <TestResult test={saved.last_test} isWaiting={isWaiting} isOn={saved.enabled} />}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          label={t("save")}
          loading={busy === "save"}
          disabled={!isChanged}
        />
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t(isWaiting ? "pz-signin:test.again" : "pz-signin:test.start")}
          loading={busy === "test"}
          disabled={!isReady || isChanged}
          onClick={() => void test()}
        />
        {isChanged && isReady && (
          <span className="text-caption-md-regular text-tertiary">{t("pz-signin:test.save_first")}</span>
        )}
      </div>
    </form>
  );
}
