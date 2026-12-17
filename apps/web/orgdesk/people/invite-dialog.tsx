// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { SelectField } from "@makeplane/propel/components/select-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { PlaceSelect } from "@/orgdesk/access/place-select";
import { OrgdeskRoleSelect } from "@/orgdesk/access/role-select";
import { OrgdeskAudiencePicker } from "@/orgdesk/components/audience-picker";
import { placeOf } from "@/orgdesk/services/access.service";
import type { TEntry, TPlaceOption } from "@/orgdesk/services/access.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { peopleService } from "@/orgdesk/services/people.service";
import type { TNewInvitation, TPersonRef } from "@/orgdesk/services/people.service";
import { useAccess } from "@/orgdesk/store/use-access";
import { OrgdeskManagerSelect } from "./manager-select";

type TAccessRow = { key: number; place: TPlaceOption | null; role: string | null };
type TLanguage = "default" | "en" | "ar";

type Props = {
  slug: string;
  onInvited: (made: TNewInvitation[]) => Promise<void>;
  onClose: () => void;
};

const idsOf = (entries: TEntry[], wanted: TEntry["kind"]) =>
  entries.flatMap(({ kind, id }) => (kind === wanted && id ? [id] : []));

/** Invites one person or several, with what they get at their first sign-in. */
export function InviteDialog({ slug, onInvited, onClose }: Props) {
  const { t } = useTranslation();
  const { can } = useAccess();
  const [typed, setTyped] = useState("");
  const [manager, setManager] = useState<TPersonRef | null>(null);
  const [joins, setJoins] = useState<TEntry[]>([]);
  const [rows, setRows] = useState<TAccessRow[]>([]);
  const [language, setLanguage] = useState<TLanguage>("default");
  const [error, setError] = useState("");
  const [emailError, setEmailError] = useState("");
  const [isSending, setIsSending] = useState(false);

  const emails = typed.split(/[\s,;]+/).filter(Boolean);
  const grants = rows.flatMap(({ place, role }) => (place && role ? [{ role, place: placeOf(place) }] : []));

  const changeRow = (key: number, values: Partial<TAccessRow>) =>
    setRows(rows.map((row) => (row.key === key ? { ...row, ...values } : row)));

  const send = async () => {
    const wrong = emails.find((email) => !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email));
    if (wrong) return setEmailError(t("od-people:invite.not_an_address", { value: wrong }));
    setIsSending(true);
    setError("");
    try {
      const made = await peopleService.invite(slug, emails, {
        manager: manager?.id ?? null,
        groups: idsOf(joins, "group"),
        departments: idsOf(joins, "department"),
        grants,
        locale: language === "default" ? null : language,
      });
      await onInvited(made);
    } catch (refusal) {
      const { details, message } = refusal as TOdError;
      if ((details?.fields as { emails?: unknown })?.emails) setEmailError(t("od-people:invite.check_addresses"));
      else setError(message || t("od-common:try_again"));
      setIsSending(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("od-people:invite.open")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-5 pb-2">
              <TextAreaField
                size="lg"
                rows={2}
                dir="ltr"
                label={t("od-people:invite.emails")}
                description={t("od-people:invite.emails_about")}
                value={typed}
                onChange={(event) => {
                  setTyped(event.target.value);
                  setEmailError("");
                }}
                error={emailError || undefined}
              />
              <p className="text-body-xs-regular text-tertiary">{t("od-people:invite.optional")}</p>
              <OrgdeskManagerSelect value={manager} onChange={setManager} />
              <OrgdeskAudiencePicker
                label={t("od-people:invite.joins")}
                kinds={["department", "group"]}
                value={joins}
                onChange={setJoins}
              />
              {can("org.access.manage") && (
                <div className="flex flex-col gap-2">
                  <span className="text-body-xs-medium text-primary">{t("od-access:grants.roles")}</span>
                  {rows.map(({ key, place, role }) => (
                    <div key={key} className="flex items-center gap-2">
                      <div className="min-w-0 flex-1">
                        {/* Another kind of place has other roles. */}
                        <PlaceSelect value={place} onChange={(next) => changeRow(key, { place: next, role: null })} />
                      </div>
                      <div className="min-w-0 flex-1">
                        <OrgdeskRoleSelect
                          placeType={place?.kind ?? "project"}
                          variant="select-md"
                          value={role}
                          onChange={(next) => changeRow(key, { role: next })}
                          disabled={!place}
                        />
                      </div>
                      <IconButton
                        variant="ghost"
                        size="sm"
                        aria-label={t("od-people:invite.remove_role")}
                        icon={<Icon icon={CloseOutline} />}
                        onClick={() => setRows(rows.filter((row) => row.key !== key))}
                      />
                    </div>
                  ))}
                  <div>
                    <Button
                      variant="secondary"
                      size="sm"
                      stretch="auto"
                      label={t("od-people:invite.add_role")}
                      onClick={() => setRows([...rows, { key: (rows.at(-1)?.key ?? 0) + 1, place: null, role: null }])}
                    />
                  </div>
                </div>
              )}
              <SelectField<TLanguage>
                size="lg"
                label={t("od-people:invite.language")}
                options={[
                  { value: "default", label: t("od-people:invite.language_default") },
                  { value: "en", label: "English" },
                  { value: "ar", label: "العربية" },
                ]}
                value={language}
                onValueChange={(next) => next && setLanguage(next)}
              />
              {error && <Banner variant="danger" placement="inline" title={error} />}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("od-people:invite.send", { count: Math.max(emails.length, 1) })}
            loading={isSending}
            // A row that is half filled in would give nothing, without a word about it.
            disabled={emails.length === 0 || grants.length < rows.length}
            onClick={() => void send()}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}
