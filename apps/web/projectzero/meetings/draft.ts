// SPDX-License-Identifier: AGPL-3.0-only

import type { TMeeting, TMeetingEdit, TMeetingInput } from "@/projectzero/services/meetings.service";

/** The form's copy of a Meeting while it is changed, with what is wrong with it. */

export type TPersonDraft = { key: string; name: string; email: string };
export type TDraft = Omit<TMeetingInput, "starts_at" | "ends_at" | "people"> & {
  starts_at: string | null;
  ends_at: string | null;
  people: TPersonDraft[];
};
export type TPart = "starts_at" | "ends_at" | "place" | "join_url" | "people";
/** Codes of `pz-meetings:edit.error`, as the server sends them. A participant's are under the key of their row. */
export type TProblems = Partial<Record<TPart, string>> & { person: Record<string, { name?: string; email?: string }> };

// As the server (`items/meetings.py`).
export const MOST_PEOPLE = 50;
const LONGEST_MS = 7 * 24 * 60 * 60 * 1000;
const FIRST_LENGTH_MS = 30 * 60 * 1000;
export const LONGEST_PLACE = 300;
export const LONGEST_NAME = 200;
export const LONGEST_EMAIL = 254;
const LOOKS_LIKE_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

let lastKey = 0;
export const newKey = () => `person-${(lastKey += 1)}`;

const later = (moment: string, ms: number) => new Date(new Date(moment).getTime() + ms).toISOString();

/** A new start keeps the length of the meeting until an end has been picked explicitly. */
export function withStart(draft: TDraft, next: string | null, keepEnd = false): Partial<TDraft> {
  const { starts_at: before, ends_at: end } = draft;
  if (!next || keepEnd) return { starts_at: next };
  if (before && end) return { starts_at: next, ends_at: later(next, Date.parse(end) - Date.parse(before)) };
  return { starts_at: next, ends_at: end ?? later(next, FIRST_LENGTH_MS) };
}

export const draftOf = (meeting: TMeeting): TDraft => ({
  starts_at: meeting.starts_at,
  ends_at: meeting.ends_at,
  place: meeting.place,
  join_url: meeting.join_url,
  people: meeting.people.map(({ name, email = "" }) => ({ key: newKey(), name, email })),
});

/** An empty draft, for a Meeting that does not exist yet. */
export const emptyDraft = (): TDraft => ({ starts_at: null, ends_at: null, place: "", join_url: "", people: [] });

/** What is sent to the server, trimmed. Null while a time is missing. */
export function inputOf(draft: TDraft): TMeetingInput | null {
  if (!draft.starts_at || !draft.ends_at) return null;
  return {
    starts_at: draft.starts_at,
    ends_at: draft.ends_at,
    place: draft.place.trim(),
    join_url: draft.join_url.trim(),
    people: draft.people.map(({ name, email }) => ({ name: name.trim(), email: email.trim() })),
  };
}

/** Leave untouched fields on the server, including imported participants and their answers. */
export function editOf(draft: TDraft, original: TDraft): TMeetingEdit | null {
  const input = inputOf(draft);
  if (!input) return null;
  const changed: TMeetingEdit = {};
  for (const key of ["place", "join_url", "starts_at", "ends_at"] as const) {
    if (draft[key] !== original[key]) changed[key] = input[key];
  }
  const samePeople =
    draft.people.length === original.people.length &&
    draft.people.every(
      ({ name, email }, index) => name === original.people[index].name && email === original.people[index].email
    );
  if (!samePeople) changed.people = input.people;
  return changed;
}

/** What the server would refuse, found before it is asked. It has the last word. */
export function problemsOf(draft: TDraft): TProblems {
  const found: TProblems = { person: {} };
  if (!draft.starts_at) found.starts_at = "required";
  if (!draft.ends_at) found.ends_at = "required";
  if (draft.starts_at && draft.ends_at) {
    const length = new Date(draft.ends_at).getTime() - new Date(draft.starts_at).getTime();
    if (length <= 0) found.ends_at = "ends_before_start";
    else if (length > LONGEST_MS) found.ends_at = "lasts_too_long";
  }
  if (draft.people.length > MOST_PEOPLE) found.people = "too_many";
  const seen = new Set<string>();
  for (const { key, name, email } of draft.people) {
    const wrong: TProblems["person"][string] = {};
    if (!name.trim()) wrong.name = "required";
    const address = email.trim().toLowerCase();
    if (address && !LOOKS_LIKE_EMAIL.test(address)) wrong.email = "not_an_email";
    else if (address && seen.has(address)) wrong.email = "duplicate";
    if (address) seen.add(address);
    if (wrong.name || wrong.email) found.person[key] = wrong;
  }
  return found;
}

export const hasProblems = (problems: TProblems) =>
  Object.keys(problems).some((part) => part !== "person") || Object.keys(problems.person).length > 0;

/** The first code of a part. */
const first = (codes: unknown) => (Array.isArray(codes) && typeof codes[0] === "string" ? codes[0] : undefined);

/** The server's `details.fields` of `invalid_meeting`, with a participant's index turned into the key of their row. */
export function problemsFrom(fields: unknown, people: TPersonDraft[]): TProblems {
  const found: TProblems = { person: {} };
  if (!fields || typeof fields !== "object") return found;
  for (const [part, codes] of Object.entries(fields as Record<string, unknown>)) {
    if (part !== "people") {
      if (["starts_at", "ends_at", "place", "join_url"].includes(part)) found[part as TPart] = first(codes);
    } else if (Array.isArray(codes)) {
      found.people = first(codes);
    } else if (codes && typeof codes === "object") {
      for (const [index, wrong] of Object.entries(codes as Record<string, Record<string, unknown>>)) {
        const row = people[Number(index)];
        if (row) found.person[row.key] = { name: first(wrong?.name), email: first(wrong?.email) };
      }
    }
  }
  return found;
}
