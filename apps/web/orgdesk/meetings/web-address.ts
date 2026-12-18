// SPDX-License-Identifier: AGPL-3.0-only

/** Only a web address is opened as a join link. Anything else stays text. */
export const isWebAddress = (address: string) => /^https?:\/\//i.test(address);
