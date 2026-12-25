// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FormEvent } from "react";
import { isEqual, pick } from "lodash-es";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { SECURITIES } from "@/projectzero/services/email-settings.service";
import type { TEmailSettings, TRelay, TSecurity } from "@/projectzero/services/email-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";

/** The usual port of each kind of connection. */
const PORTS: Record<TSecurity, number> = { tls: 587, ssl: 465, none: 25 };
const FIELDS = ["host", "port", "security", "username", "from_address"] as const;

type Props = {
  saved: TEmailSettings;
  /** What the fields start with instead, for a server that is known by its name. */
  start?: Partial<TRelay>;
  onSave: (relay: TRelay & { password?: string }) => Promise<unknown>;
};

export function RelayForm({ saved, start, onSave }: Props) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState({
    ...pick({ ...saved, ...start }, FIELDS),
    port: String(start?.port ?? saved.port),
    password: "",
  });
  const [isSaving, setIsSaving] = useState(false);
  const [refused, setRefused] = useState<string[]>([]);
  const [problem, setProblem] = useState("");

  const { password } = typed;
  const relay: TRelay = { ...pick(typed, FIELDS), port: Number(typed.port) };
  const isChanged = !!password || !isEqual(relay, pick(saved, FIELDS));
  const isOtherServer = relay.host !== saved.host || relay.port !== saved.port || relay.security !== saved.security;
  // The server deletes a password that belonged to another server.
  const isPasswordLost = saved.password_set && isOtherServer;
  const isPasswordMissing = !!relay.host && !!relay.username && !password && (isPasswordLost || !saved.password_set);

  const change = (values: Partial<typeof typed>) => {
    setTyped({ ...typed, ...values });
    setRefused(refused.filter((name) => !(name in values)));
    setProblem("");
  };
  const error = (name: (typeof FIELDS)[number]) => (refused.includes(name) ? t(`pz-email:${name}_refused`) : undefined);

  /** What a field says that the server's own file decides. */
  const fixed = (name: keyof TEmailSettings["fixed_by"]) => {
    const variable = saved.fixed_by[name];
    return variable ? { disabled: true, description: t("pz-settings:fixed_by", { variable }) } : undefined;
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setIsSaving(true);
    try {
      await onSave({ ...relay, ...(password && { password }) });
    } catch (refusal) {
      const { details, message } = refusal as TPzError;
      const fields = Object.keys((details?.fields as object) ?? {});
      setRefused(fields);
      if (!fields.length) setProblem(message || t("pz-settings:try_again"));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <form className="flex flex-col gap-6" onSubmit={(event) => void save(event)} noValidate>
      <SettingsHeading
        variant="h6"
        title={t("pz-email:relay")}
        description={t("pz-email:relay_about")}
        control={
          <Button
            type="submit"
            variant="primary"
            size="md"
            stretch="auto"
            label={t("save")}
            loading={isSaving}
            disabled={!isChanged}
          />
        }
      />
      {problem && (
        <Banner variant="danger" placement="inline" title={t("pz-settings:not_saved")} description={problem} />
      )}
      <div className="grid items-end gap-x-6 gap-y-5 @min-[40rem]:grid-cols-2">
        <InputField
          size="lg"
          orientation="vertical"
          dir="ltr"
          maxLength={255}
          placeholder="smtp.example.org"
          label={t("pz-email:host")}
          value={typed.host}
          onChange={(event) => change({ host: event.target.value.trim() })}
          error={error("host")}
          {...fixed("host")}
        />
        <InputField
          size="lg"
          orientation="vertical"
          type="number"
          min={1}
          max={65535}
          label={t("pz-email:port")}
          value={typed.port}
          onChange={(event) => change({ port: event.target.value })}
          error={error("port")}
          {...fixed("port")}
        />
        <SelectField<TSecurity>
          size="lg"
          label={t("pz-email:security")}
          options={SECURITIES.map((value) => ({ value, label: t(`pz-email:security_${value}`) }))}
          value={typed.security}
          // The port goes along, unless somebody chose another one.
          onValueChange={(security) =>
            security &&
            change({
              security,
              ...(relay.port === PORTS[typed.security] && { port: String(PORTS[security]) }),
            })
          }
          {...fixed("security")}
        />
        <InputField
          size="lg"
          orientation="vertical"
          type="email"
          dir="ltr"
          maxLength={255}
          placeholder="no-reply@example.org"
          label={t("pz-email:from_address")}
          description={t("pz-email:from_address_about")}
          value={typed.from_address}
          onChange={(event) => change({ from_address: event.target.value.trim() })}
          error={error("from_address")}
          {...fixed("from_address")}
        />
        <InputField
          size="lg"
          orientation="vertical"
          dir="ltr"
          autoComplete="off"
          maxLength={255}
          label={t("pz-email:username")}
          description={t("pz-email:username_about")}
          value={typed.username}
          onChange={(event) => change({ username: event.target.value })}
          error={error("username")}
          {...fixed("username")}
        />
        <InputField
          size="lg"
          orientation="vertical"
          type="password"
          dir="ltr"
          autoComplete="new-password"
          maxLength={500}
          label={t("pz-email:password")}
          description={t(
            isPasswordLost
              ? "pz-email:password_lost"
              : saved.password_set
                ? "pz-email:password_saved"
                : isPasswordMissing
                  ? "pz-email:password_missing"
                  : "pz-email:password_about"
          )}
          value={password}
          onChange={(event) => change({ password: event.target.value })}
          {...fixed("password")}
        />
      </div>
    </form>
  );
}
