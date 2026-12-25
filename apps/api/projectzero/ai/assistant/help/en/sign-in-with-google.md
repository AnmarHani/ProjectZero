---
title: Let people sign in with Google
words: google, sign in, sign-in, login, log in, single sign-on, sso, oauth, client id, client secret, password sign-in, approved domains
page: /{workspace}/settings/sign-in
permission: org.signin.manage
---

People can sign in with their Google account from work, beside a password or in place of it.

1. Open **Settings**, then **Sign-in**, and copy the **Callback address**.
2. In the Google Cloud console, create an OAuth client for a web application. Add the address there as an authorized redirect URI.
3. Enter the **Client ID** and the **Client secret** here, and your **Approved domains**. Save.
4. Press **Test** and sign in with Google in the window that opens. After that, switch Google on.

One way to sign in always stays on. Make the emergency account before you switch off passwords.
