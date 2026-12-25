# Security

<img src="../../images/screens/audit-en-light.webp" alt="Security">

## Audit log

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/audit-log-en-dark.webp">
  <img src="../../../apps/web/public/help/audit-log-en-light.webp" alt="Audit log">
</picture>

1. Open **Settings**, then **Audit log**.
2. Narrow it by **Person**, **Action**, **Place** or **Date**, or search for a number or a network address.
3. Open an entry to see what was there before and after.

The log records who changed settings, people, roles and access, and who opened or deleted what. Entries stay as they were written. Entries about items you cannot open are left out.

## Open a record with emergency access

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/emergency-access-en-dark.webp">
  <img src="../../../apps/web/public/help/emergency-access-en-light.webp" alt="Open a record with emergency access">
</picture>

1. Open **Settings**, then **Emergency access** under **Security**.
2. Enter the number of the work item or request and choose **Continue**. An entry of the **Audit log** offers the same.
3. Read who is told, which for a request are the managers of its department, and enter a reason. Choose **Open for 24 hours** to read it. The action is recorded in the audit log.

## Delete a request for good

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/delete-a-request-for-good-en-dark.webp">
  <img src="../../../apps/web/public/help/delete-a-request-for-good-en-light.webp" alt="Delete a request for good">
</picture>

Requests are kept. If one must not exist any more, two people delete it together.

1. An org admin opens **Settings**, then **Emergency access** under **Security**.
2. Under **Delete a request for good**, they enter its number and the reason and press **Ask to delete**.
3. The managers of the department are told. One of them opens the request and presses **Delete for good** or **Keep it**. Nobody can agree to their own wish.

The request goes with its answers, comments, files and decisions, and nobody can bring it back. The requester is told. The audit log keeps the number, both names and the reason.

## Get back in when nobody can sign in

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/way-back-in-en-dark.webp">
  <img src="../../../apps/web/public/help/way-back-in-en-light.webp" alt="Get back in when nobody can sign in">
</picture>

One account opens the admin console even when email or Google sign-in is broken. It belongs to nobody and opens no project.

1. Open **Settings**, then **Setup guide**, and choose the step **Way back in**.
2. Enter an address no person uses here and press **Create the account**.
3. Scan the code with an authenticator app. Print the sheet or save it as a file. It is shown only once.
4. Keep the sheet where you keep your other emergency passwords.

If nobody can sign in, open the address of the app with **/admin** at the end and sign in with this account.

## Give a program an account of its own

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/service-accounts-en-dark.webp">
  <img src="../../../apps/web/public/help/service-accounts-en-light.webp" alt="Give a program an account of its own">
</picture>

A service account belongs to a program and to no person, so its work goes on when somebody leaves.

1. Open **Settings**, then **API and service accounts**, and choose **New service account**.
2. Give it a name and a **Responsible person**, who gets the notices about it.
3. Add a role in a department or project. Until then it can do nothing, and it never gets more than you may do there.
4. Make a token for each program and copy its secret.

What it writes stands under its own name. It never sees personal tasks or private docs of people. **Pause** stops it at once and deletes nothing.

## Allow or switch off tokens and AI agents

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/rules-for-tokens-en-dark.webp">
  <img src="../../../apps/web/public/help/rules-for-tokens-en-light.webp" alt="Allow or switch off tokens and AI agents">
</picture>

1. Open **Settings**, then **API and service accounts**.
2. **Personal access tokens** says whether people may make tokens for their own programs. **Sign-in for AI agents** says whether they may connect agents by signing in.
3. **Longest lifetime** limits how long any token works.

Switching one off only pauses the tokens, and switching it on lets them work again. **All access tokens** shows whose they are, what they may do and when they were last used. Revoke those that nobody uses any more. The audit log keeps who made, changed and revoked them.

[All guides](README.md)
