// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { invitationSecret } from "./invitation-secret";

/** What Plane's sign-up form does not ask: the invitation and the person's name. The server reads both from the form. */
export function NewPersonFields() {
  const { t } = useTranslation();
  const [secret] = useState(invitationSecret);
  const name = useRef<HTMLInputElement>(null);

  // Plane puts the cursor into the password.
  useEffect(() => name.current?.focus(), []);

  return (
    <div className="mt-4">
      <input type="hidden" name="invitation" value={secret} />
      <InputField
        ref={name}
        size="xl"
        orientation="vertical"
        type="text"
        name="name"
        autoComplete="name"
        required
        maxLength={150}
        label={t("pz-people:join.name")}
        placeholder={t("pz-people:join.name_example")}
      />
    </div>
  );
}

/** In place of "Sign up disabled", for someone without an account. */
export function InvitationNeeded() {
  const { t } = useTranslation();
  return <>{t("pz-people:join.needs_invitation")}</>;
}
