---
title: Check the backups
words: backup, backups, restore, recovery, lost data, copy off the server, failed jobs, background jobs, last backup
page: /{workspace}/settings/jobs
permission: org.jobs.read
---

The server saves the database and all files once a day. This page says whether that works.

1. Open **Settings**, then **Backups and jobs**.
2. Look at **Last backup**. It should be from last night.
3. Look at **Copy off this server**. Without it, the backups are lost together with the server. Whoever runs the server sets the place for it.
4. Press **Open the backup guide** to restore a backup, or to test one.

Test a restore every three months. A backup nobody has restored is only a hope. **Failed jobs** below shows other work the server gave up on.
