// SPDX-License-Identifier: AGPL-3.0-only

const KEY = "od-invitation";

/**
 * Registering with a password takes the secret of the invitation link, which stands behind the `#`. It leaves the
 * address bar at once and stays in the tab, because the server sends people back to the form when something was wrong.
 * Empty when the person came without a link.
 */
export function invitationSecret() {
  const given = new URLSearchParams(window.location.hash.slice(1)).get("invitation");
  if (given) {
    sessionStorage.setItem(KEY, given);
    window.history.replaceState(window.history.state, "", window.location.pathname + window.location.search);
  }
  return sessionStorage.getItem(KEY) ?? "";
}
