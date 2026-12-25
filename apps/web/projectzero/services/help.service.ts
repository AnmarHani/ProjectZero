// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "./pz-api.service";

export type THelpLink = { key: string; title: string };
/** The key of a drawing in `projectzero/pictures/drawings.tsx`. */
type TWithPicture = { picture: string };

export type THelpEntry = THelpLink &
  TWithPicture & {
    /** The addresses after the organization where it is offered first. "*" stands for any one part. */
    places: string[];
  };
export type THelpGroup = { key: string; title: string; is_for_admins: boolean; articles: THelpEntry[] };

export type THelpArticle = THelpLink &
  TWithPicture & {
    /** Paragraphs and numbered steps, with the names of buttons between two asterisks. */
    body: string;
    /** Where it is done, or null. */
    page: string | null;
    group: THelpLink;
    clip: string | null;
    related: THelpLink[];
  };

export type TSupportMessage = { text: string; page?: string; picture?: File };

/** The help center, and the way to the people behind it. The texts are in the language of the person. */
class HelpService extends PzApiService {
  groups = () => this.call<{ groups: THelpGroup[] }>("get", "/help/").then(({ groups }) => groups);
  article = (key: string) => this.call<THelpArticle>("get", `/help/${encodeURIComponent(key)}/`);
  search = (text: string) =>
    this.call<{ results: (THelpLink & TWithPicture)[] }>("get", `/help/?q=${encodeURIComponent(text)}`).then(
      ({ results }) => results
    );
  write = ({ text, page, picture }: TSupportMessage) => {
    const form = new FormData();
    form.append("text", text);
    if (page) form.append("page", page);
    if (picture) form.append("picture", picture);
    return this.call<void>("post", "/support/", form);
  };
}

export const helpService = new HelpService();
