// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { AddOutline, ArrowDownOutline, ArrowUpOutline, DeleteOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TContact } from "@/projectzero/services/clients.service";
import { MOST_CONTACTS, contactProblem } from "./contacts";

const EMPTY: TContact = { name: "", role: "", email: "", phone: "", note: "" };

type Props = {
  contacts: TContact[];
  onChange: (contacts: TContact[]) => void;
  /** After an attempt to save, so nobody is corrected while typing. */
  showsProblems: boolean;
};

/** The people at the client, in the order they are listed. They never sign in. */
export function ContactsEditor({ contacts, onChange, showsProblems }: Props) {
  const { t } = useTranslation();
  const change = (index: number, values: Partial<TContact>) =>
    onChange(contacts.map((contact, at) => (at === index ? { ...contact, ...values } : contact)));
  const move = (index: number, by: -1 | 1) => {
    const moved = [...contacts];
    [moved[index], moved[index + by]] = [moved[index + by], moved[index]];
    onChange(moved);
  };

  return (
    <fieldset className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <legend className="text-body-sm-medium text-primary">{t("pz-clients:contacts.title")}</legend>
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          icon={<AddOutline />}
          label={t("pz-clients:contacts.add")}
          onClick={() => onChange([...contacts, EMPTY])}
          disabled={contacts.length >= MOST_CONTACTS}
        />
      </div>
      {contacts.length === 0 && <p className="text-body-xs-regular text-tertiary">{t("pz-clients:contacts.none")}</p>}
      <ul className="flex flex-col gap-4">
        {contacts.map((contact, index) => {
          const problem = showsProblems ? contactProblem(contact) : null;
          const name = contact.name.trim() || String(index + 1);
          return (
            // The rows have no identity of their own, and each field shows what is in the list.
            // oxlint-disable-next-line react/no-array-index-key
            <li key={index} className="flex items-start gap-2 border-b border-subtle pb-4 last:border-b-0">
              <div className="grid min-w-0 flex-1 gap-2 @min-[36rem]:grid-cols-2">
                <InputField
                  size="md"
                  orientation="vertical"
                  dir="auto"
                  maxLength={120}
                  label={t("pz-clients:contacts.name")}
                  value={contact.name}
                  onChange={(event) => change(index, { name: event.target.value })}
                  error={problem === "name" ? t("pz-clients:contacts.name_needed") : undefined}
                />
                <InputField
                  size="md"
                  orientation="vertical"
                  dir="auto"
                  maxLength={120}
                  label={t("pz-clients:contacts.role")}
                  value={contact.role}
                  onChange={(event) => change(index, { role: event.target.value })}
                />
                <InputField
                  size="md"
                  orientation="vertical"
                  type="email"
                  dir="ltr"
                  maxLength={254}
                  label={t("pz-clients:contacts.email")}
                  value={contact.email}
                  onChange={(event) => change(index, { email: event.target.value.trim() })}
                  error={problem === "email" ? t("pz-clients:contacts.email_wrong") : undefined}
                />
                <InputField
                  size="md"
                  orientation="vertical"
                  type="tel"
                  dir="ltr"
                  maxLength={40}
                  label={t("pz-clients:contacts.phone")}
                  value={contact.phone}
                  onChange={(event) => change(index, { phone: event.target.value })}
                  error={problem === "phone" ? t("pz-clients:contacts.phone_wrong") : undefined}
                />
                <div className="@min-[36rem]:col-span-2">
                  <InputField
                    size="md"
                    orientation="vertical"
                    dir="auto"
                    maxLength={500}
                    label={t("pz-clients:contacts.note")}
                    value={contact.note}
                    onChange={(event) => change(index, { note: event.target.value })}
                  />
                </div>
              </div>
              <div className="flex pt-6">
                <IconButton
                  variant="ghost"
                  size="md"
                  icon={<Icon icon={ArrowUpOutline} />}
                  aria-label={t("pz-clients:contacts.move_up", { name })}
                  disabled={index === 0}
                  onClick={() => move(index, -1)}
                />
                <IconButton
                  variant="ghost"
                  size="md"
                  icon={<Icon icon={ArrowDownOutline} />}
                  aria-label={t("pz-clients:contacts.move_down", { name })}
                  disabled={index === contacts.length - 1}
                  onClick={() => move(index, 1)}
                />
                <IconButton
                  variant="ghost"
                  size="md"
                  icon={<Icon icon={DeleteOutline} />}
                  aria-label={t("pz-clients:contacts.remove", { name })}
                  onClick={() => onChange(contacts.filter((_, at) => at !== index))}
                />
              </div>
            </li>
          );
        })}
      </ul>
    </fieldset>
  );
}
