// SPDX-License-Identifier: AGPL-3.0-only

import { cn } from "@plane/utils";
import type { TItemType } from "./types";

/* Each type of question has a shape of its own. It stands for the question in every list, and on the page of a form,
   where it fills up once the question is answered. Drawn in 24 by 24, in one colour. */

const STAR = "M12 2.6l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.4l-5.8 3.1 1.1-6.5L2.6 9.4l6.5-.9z";

const SHAPES: Record<TItemType, string[]> = {
  // One line of text, and several.
  short_text: ["M6.5 8.5h11a3.5 3.5 0 0 1 0 7h-11a3.5 3.5 0 0 1 0-7z"],
  long_text: [
    "M5 3h14a2.25 2.25 0 0 1 0 4.5H5A2.25 2.25 0 0 1 5 3z",
    "M5 9.75h14a2.25 2.25 0 0 1 0 4.5H5a2.25 2.25 0 0 1 0-4.5z",
    "M5 16.5h7A2.25 2.25 0 0 1 12 21H5a2.25 2.25 0 0 1 0-4.5z",
  ],
  // A round button, a square box, and a list that opens.
  choice: ["M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18z"],
  choices: ["M7.5 3h9A4.5 4.5 0 0 1 21 7.5v9a4.5 4.5 0 0 1-4.5 4.5h-9A4.5 4.5 0 0 1 3 16.5v-9A4.5 4.5 0 0 1 7.5 3z"],
  dropdown: ["M5 6.5h14c1.8 0 2.7 2.1 1.4 3.4l-6.6 6.9a2.5 2.5 0 0 1-3.6 0L3.6 9.9C2.3 8.6 3.2 6.5 5 6.5z"],
  // Two halves.
  yes_no: ["M11 3.1v17.8A9 9 0 0 1 11 3.1z", "M13 3.1a9 9 0 0 1 0 17.8z"],
  number: [
    "M12 2.8c.7 0 1.3.3 1.8.8l6.6 6.6c1 1 1 2.6 0 3.6l-6.6 6.6c-1 1-2.6 1-3.6 0l-6.6-6.6c-1-1-1-2.6 0-3.6l6.6-6.6c.5-.5 1.1-.8 1.8-.8z",
  ],
  // A page of a calendar, and a clock with a quarter gone.
  date: ["M4 9.5h16V16a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z", "M9 3h6a5 5 0 0 1 5 4.5H4A5 5 0 0 1 9 3z"],
  time: ["M11 4v7.5c0 .8.7 1.5 1.5 1.5H20a9 9 0 1 1-9-9z", "M13.5 3.1A9 9 0 0 1 20.9 10.5h-7.4z"],
  scale: ["M3 15h4.5v6H3z", "M9.75 9h4.5v12h-4.5z", "M16.5 3H21v18h-4.5z"],
  stars: [STAR],
  ranking: ["M3 3h18v4.5H3z", "M3 9.75h12v4.5H3z", "M3 16.5h6V21H3z"],
  table: ["M3 3h8v8H3z", "M13 3h8v8h-8z", "M3 13h8v8H3z", "M13 13h8v8h-8z"],
  email: ["M3 5.5h18l-7.4 7a2.4 2.4 0 0 1-3.2 0z", "M3 8.6l6 5.5a4.5 4.5 0 0 0 6 0l6-5.5v9.9H3z"],
  phone: ["M9 2.5h6A2.5 2.5 0 0 1 17.5 5v14a2.5 2.5 0 0 1-2.5 2.5H9A2.5 2.5 0 0 1 6.5 19V5A2.5 2.5 0 0 1 9 2.5z"],
  link: [
    "M8 7h3.5v3.5H8a1.5 1.5 0 0 0 0 3h3.5V17H8A5 5 0 0 1 8 7z",
    "M12.5 7H16a5 5 0 0 1 0 10h-3.5v-3.5H16a1.5 1.5 0 0 0 0-3h-3.5z",
  ],
  file: ["M7 3h6v5.5c0 1.1.9 2 2 2h5V18a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z", "M14.5 3l5.5 6h-5.5z"],
  person: ["M12 3a4.5 4.5 0 1 1 0 9 4.5 4.5 0 0 1 0-9z", "M12 13.5c4.7 0 8 3 8 7.5H4c0-4.5 3.3-7.5 8-7.5z"],
  section: ["M3 10h18v4H3z"],
};

type Props = {
  type: TItemType;
  /** Only its outline, for a question without an answer. */
  isOpen?: boolean;
  className?: string;
};

export const Shape = ({ type, isOpen = false, className }: Props) => (
  <svg
    aria-hidden
    viewBox="0 0 24 24"
    className={cn("shrink-0", className)}
    fill={isOpen ? "none" : "currentColor"}
    stroke="currentColor"
    strokeWidth={isOpen ? 1.5 : 0}
    strokeLinejoin="round"
  >
    {SHAPES[type].map((path) => (
      <path key={path} d={path} />
    ))}
  </svg>
);
