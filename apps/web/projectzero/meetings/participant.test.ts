/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import type { TMeetingPerson } from "@/projectzero/services/emergency.service";
import { MeetingParticipant } from "./participant";

const guest: TMeetingPerson = { kind: "guest", name: "Omar", email: "", user_id: null };
const render = (person: TMeetingPerson) =>
  renderToStaticMarkup(createElement(MeetingParticipant, { person, outsideLabel: "Guest", answersLabel: "Answers" }));

test("a manual guest with no answers renders the same as an empty answer list", () => {
  const html = render(guest);
  assert.match(html, /Omar.*Guest/);
  assert.doesNotMatch(html, /<details|Answers/);
  assert.equal(html, render({ ...guest, answers: [] }));
});

test("retained booking questions and answers stay visible on the participant", () => {
  const html = render({
    ...guest,
    kind: "invitee",
    answers: [
      { question: "Topic", answer: "Prices" },
      { question: "City", answer: "الرياض" },
    ],
  });
  assert.match(html, /<details>.*Answers.*Topic.*Prices.*City.*الرياض.*<\/details>/);
});

test("a matched account uses its display name, falling back to the recorded name", () => {
  const person = { ...guest, user_id: "member" };
  const name = (displayName?: string) =>
    renderToStaticMarkup(
      createElement(MeetingParticipant, { person, displayName, outsideLabel: "Guest", answersLabel: "Answers" })
    );
  assert.match(name("عمر"), /عمر/);
  assert.doesNotMatch(name("عمر"), /Omar|Guest/);
  assert.match(name(), /Omar/);
  assert.match(name(" "), /Omar/);
});
