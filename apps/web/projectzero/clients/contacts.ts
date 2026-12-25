// SPDX-License-Identifier: AGPL-3.0-only

import type { TContact } from "@/projectzero/services/clients.service";

/** As many as the server keeps for a client. */
export const MOST_CONTACTS = 50;

// The server checks an address properly; this only catches what is plainly not one, before anything is sent.
const LOOKS_LIKE_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PHONE = /^[0-9+()./ -]*$/;

/** A row nobody has typed in is not a contact. It is left out when the form is saved. */
export const isBlank = (contact: TContact) =>
  !(contact.name + contact.role + contact.email + contact.phone + contact.note).trim();

/** What keeps a contact from being saved, or null. */
export function contactProblem(contact: TContact): "name" | "email" | "phone" | null {
  if (isBlank(contact)) return null;
  if (!contact.name.trim()) return "name";
  if (contact.email && !LOOKS_LIKE_EMAIL.test(contact.email)) return "email";
  if (!PHONE.test(contact.phone)) return "phone";
  return null;
}

/** As they are sent: blank rows left out, and the spaces around each value taken away. */
export const cleaned = (contacts: TContact[]): TContact[] =>
  contacts
    .filter((contact) => !isBlank(contact))
    .map((contact) => ({
      name: contact.name.trim(),
      role: contact.role.trim(),
      email: contact.email.trim(),
      phone: contact.phone.trim(),
      note: contact.note.trim(),
    }));
