/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TMeetingPerson } from "@/projectzero/services/emergency.service";

type Props = {
  person: TMeetingPerson;
  displayName?: string;
  outsideLabel: string;
  answersLabel: string;
};

export function MeetingParticipant({ person, displayName, outsideLabel, answersLabel }: Props) {
  const { name, email, user_id, answers = [] } = person;
  return (
    <li className="flex min-w-0 flex-col gap-0.5">
      <bdi className="break-words" dir="auto">
        {displayName?.trim() || name}
      </bdi>
      {email && (
        <span className="truncate text-tertiary rtl:text-end" dir="ltr" title={email}>
          {email}
        </span>
      )}
      {!user_id && <span className="text-tertiary">{outsideLabel}</span>}
      {answers.length > 0 && (
        <details>
          <summary className="cursor-pointer text-body-xs-medium text-secondary">{answersLabel}</summary>
          <dl className="mt-1 flex flex-col gap-1 ps-3">
            {answers.map(({ question, answer }) => (
              <div key={`${question}\n${answer}`}>
                <dt className="text-tertiary" dir="auto">
                  {question}
                </dt>
                <dd className="break-words whitespace-pre-wrap" dir="auto">
                  {answer}
                </dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </li>
  );
}
