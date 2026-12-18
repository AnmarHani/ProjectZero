// SPDX-License-Identifier: AGPL-3.0-only

/** What the author wrote, with its line breaks. It is text, never HTML. */
export function TextBody({ text }: { text: string }) {
  return (
    <p
      dir="auto"
      className="size-full overflow-y-auto text-body-sm-regular break-words whitespace-pre-wrap text-secondary"
    >
      {text}
    </p>
  );
}
