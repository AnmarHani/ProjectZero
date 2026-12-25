# Email and sign-in

<img src="../../images/screens/email-en-light.webp" alt="Email and sign-in">

## Set up the email server

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/email-server-en-dark.webp">
  <img src="../../../apps/web/public/help/email-server-en-light.webp" alt="Set up the email server">
</picture>

Invitations, notices and forgotten passwords go out through your own email server.

1. Open **Settings**, then **Email**.
2. Under **Mail server**, enter the server, the port, the security and the **Sender address**. Add a username and a password if your server asks for them. Save.
3. Under **Send a test email**, press **Send test** and look into your mailbox.
4. On **Notifications**, choose for each kind whether it goes by email: off, optional or required.

**Emails not delivered** lists what did not arrive, with the reason. Press **Retry** when the cause is gone.

## Let people sign in with Google

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/sign-in-with-google-en-dark.webp">
  <img src="../../../apps/web/public/help/sign-in-with-google-en-light.webp" alt="Let people sign in with Google">
</picture>

People can sign in with their Google account from work, beside a password or in place of it.

1. Open **Settings**, then **Sign-in**, and copy the **Callback address**.
2. In the Google Cloud console, create an OAuth client for a web application. Add the address there as an authorized redirect URI.
3. Enter the **Client ID** and the **Client secret** here, and your **Approved domains**. Save.
4. Press **Test** and sign in with Google in the window that opens. After that, switch Google on.

One way to sign in always stays on. Make the emergency account before you switch off passwords.

[All guides](README.md)
