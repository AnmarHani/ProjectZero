// SPDX-License-Identifier: AGPL-3.0-only

import { isValidElement } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import ReactMarkdown from "react-markdown";
import type { Components } from "react-markdown";
import { useTranslation } from "@plane/i18n";
import { CodeBlock } from "./code-block";
import type { TBlock } from "./guide";
import { mentioned } from "./model";
import { useReference } from "./reference";

/** A name from the reference inside a sentence. Where it is an address with its method, it leads there. */
function InlineCode({ children }: { children?: ReactNode }) {
  const { reference, hrefOf } = useReference();
  const text = String(children);
  const operation = mentioned(reference.operations, text);
  const code = (
    <code
      dir="ltr"
      className="rounded-sm bg-layer-1 px-[0.2em] py-px font-code text-[0.92em] [overflow-wrap:anywhere] text-primary [unicode-bidi:isolate]"
    >
      {text}
    </code>
  );
  if (!operation) return code;
  return (
    <Link
      href={hrefOf(operation.id)}
      className="rounded-sm underline decoration-(--border-color-strong) underline-offset-3 hover:decoration-(--text-color-accent-primary) [&>code]:text-accent-primary"
    >
      {code}
    </Link>
  );
}

function Block({ children }: { children?: ReactNode }) {
  const { t } = useTranslation();
  const text = isValidElement<{ children?: ReactNode }>(children) ? String(children.props.children).trim() : "";
  return (
    <CodeBlock
      text={text}
      language={text.startsWith("curl") ? "curl" : "json"}
      label={t("pz-api-reference:example")}
      className="my-3"
    />
  );
}

const PARTS: Components = {
  p: ({ children }) => <p className="my-2 first:mt-0 last:mb-0">{children}</p>,
  ul: ({ children }) => <ul className="my-2 flex list-disc flex-col gap-1.5 ps-5">{children}</ul>,
  ol: ({ children }) => <ol className="my-2 flex list-decimal flex-col gap-1.5 ps-5">{children}</ol>,
  strong: ({ children }) => <strong className="font-semibold text-primary">{children}</strong>,
  code: InlineCode,
  pre: Block,
};
const IN_LINE: Components = { ...PARTS, p: ({ children }) => children };

/** A text of the reference. `isInline` puts it into a line that is there already. */
export const Markdown = ({ children, isInline }: { children: string; isInline?: boolean }) => (
  <ReactMarkdown components={isInline ? IN_LINE : PARTS}>{children}</ReactMarkdown>
);

/** A part of the guide, with its tables. */
export function Blocks({ blocks }: { blocks: TBlock[] }) {
  return blocks.map((block, at) =>
    block.kind === "text" ? (
      // oxlint-disable-next-line react/no-array-index-key
      <Markdown key={at}>{block.text}</Markdown>
    ) : (
      <div
        // oxlint-disable-next-line react/no-array-index-key
        key={at}
        // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex
        tabIndex={0}
        role="group"
        aria-label={block.head.join(", ")}
        className="my-3 overflow-x-auto rounded-md border border-subtle"
      >
        <table className="w-full min-w-120 text-start text-body-xs-regular">
          <thead className="bg-layer-1 text-primary">
            <tr>
              {block.head.map((cell) => (
                <th key={cell} scope="col" className="px-3 py-2 text-start font-medium">
                  <Markdown isInline>{cell}</Markdown>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {block.rows.map((row) => (
              <tr key={row[0]} className="border-t border-subtle align-top">
                {row.map((cell, column) => (
                  // oxlint-disable-next-line react/no-array-index-key
                  <td key={column} className="px-3 py-2">
                    <Markdown isInline>{cell}</Markdown>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )
  );
}
