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

A new version is installed on the server, by whoever runs it. The app never asks another server whether there is one.

1. Open **Settings**, then **Backups and jobs**, and check that the **Last backup** is from today.
2. On the server, get the new version of the source code.
3. Build and start it again, with the two commands under "Start and update" in the guide of the deployment.
4. Open the app and look at the version, under **Help** and **About**.

The app is away for a few minutes while it starts. Choose an hour when few people work, and tell them before.

[All guides](README.md)
