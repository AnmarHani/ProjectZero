# Backups and updates

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/screens/home-en-dark.webp">
  <img src="../../images/screens/home-en-light.webp" alt="Backups and updates">
</picture>

## Check the backups

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/backups-en-dark.webp">
  <img src="../../../apps/web/public/help/backups-en-light.webp" alt="Check the backups">
</picture>

The server saves the database and all files once a day. This page says whether that works.

1. Open **Settings**, then **Backups and jobs**.
2. Look at **Last backup**. It should be from last night.
3. Look at **Copy off this server**. Without it, the backups are lost together with the server. Whoever runs the server sets the place for it.
4. Press **Open the backup guide** to restore a backup, or to test one.

Test a restore every three months. A backup nobody has restored is only a hope. **Failed jobs** below shows other work the server gave up on.

## Update the app

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/updates-en-dark.webp">
  <img src="../../../apps/web/public/help/updates-en-light.webp" alt="Update the app">
</picture>

This page says which version runs and whether there is a newer one.

1. Open **Settings**, then **Server**, and press **Check now**. Or switch on **Look for updates every day**: the admins then get a notice about each new version.
2. Read the **Release notes**.
3. Press **Update to** with the number of the version, and confirm. If a command is shown instead, run it on the server.

A backup is made first. Then the app is closed for some minutes, so choose an hour when few people work. If the new version does not start, the server goes back to the earlier one.

The check is off until an admin switches it on. It sends nothing about your server.

## Change the address or HTTPS

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/address-and-https-en-dark.webp">
  <img src="../../../apps/web/public/help/address-and-https-en-light.webp" alt="Change the address or HTTPS">
</picture>

The address and its certificate are set on the server. A wrong address in the settings would lock everybody out.

1. Open **Settings**, then **Server**, and go to **Address and HTTPS**. It shows the address, who takes care of HTTPS, and how long the certificate is valid.
2. Copy the command that is shown there.
3. Run it on the server, in the folder of the app. It asks for the new address and checks it.

A warning appears here fourteen days before the certificate ends. If the server fetches it by itself, check that ports 80 and 443 are open.

[All guides](README.md)
