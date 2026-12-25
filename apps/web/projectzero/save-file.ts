// SPDX-License-Identifier: AGPL-3.0-only

/** Gives the person a file that was loaded, under this name. */
export function saveFile(file: Blob, name: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = name;
  link.click();
  URL.revokeObjectURL(link.href);
}
