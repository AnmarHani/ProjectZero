// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { TChallenge, TProof } from "./proof";
import type { TAsked, TEnd, TPage, TValues } from "./types";

export type TSent = {
  version: number;
  values: TValues;
  /** What the page has said is kept of the person. The server keeps no more than that. */
  keeps: TAsked["keeps"];
  seconds?: number;
  copy?: boolean;
  proof?: TProof | null;
  /** A field that no person sees. */
  fax?: string;
};

/** The addresses behind the link of a form, for anybody who has it. */
class PublicFormService extends PzApiService {
  page = (key: string) => this.call<TPage>("get", `/f/${key}/`);
  challenge = (key: string) => this.call<TChallenge>("get", `/f/${key}/challenge/`);
  send = (key: string, body: TSent) => this.call<TEnd>("post", `/f/${key}/answers/`, body);
  change = (key: string, body: TSent) => this.call<TEnd>("put", `/f/${key}/answers/`, body);
  upload = (key: string, question: string, file: File) => {
    const data = new FormData();
    data.append("question", question);
    data.append("file", file);
    return this.call<{ id: string; name: string }>("post", `/f/${key}/files/`, data);
  };
  people = (q: string) =>
    this.call<{ results: { id: string; name: string }[] }>("get", "/meetings/people/", undefined, { params: { q } });
}

export const publicFormService = new PublicFormService();

export const publicPictureUrl = (key: string, picture: string) => `/api/pz/f/${key}/pictures/${picture}/`;
