# Backups and restoring

For the person who runs the server. It says what is saved, how to get it back, and what to do when a backup fails.

Run every command from the root of the repository on the server. They use a short name for the long Docker command, so paste this first in each new terminal:

```sh
orgdesk() { docker compose --env-file .env -f deployments/orgdesk/docker-compose.yml "$@"; }
```

## What is backed up

The `backup` service makes one backup a day, at 02:00 UTC if you have not changed `OD_BACKUP_HOUR`. It saves two things:

- the whole database: people, projects, work items, requests, settings and the audit log
- every uploaded file

If the server was off at that hour, or the backup could not be made, it tries again at the next full hour.

Each backup is a folder named after its date and time in UTC, such as `2026-12-17_020000`. Backups on the server are removed after 14 days (`OD_BACKUP_KEEP_DAYS`). The same backup is also copied off the server, if you have set a place for it.

**Not backed up:**

- The `.env` files. They hold passwords, so you keep them yourself. See the next section.
- The cache (Valkey) and the message queue (RabbitMQ). They hold nothing that has to last.
- The program itself. It is built again from this repository.

**Who can read a backup.** A backup is not encrypted, and it holds everything, including personal tasks and private requests. Give access to its storage only to people who may see all of that, and turn on encryption there if the storage offers it.

## Keep the secret key somewhere else

Copy these three files to your password manager or secret store, and again whenever you change them:

- `.env`
- `apps/api/.env`
- `apps/live/.env`

The most important line is `SECRET_KEY` in `apps/api/.env`. OrgDesk encrypts the passwords saved in its settings with it, such as those of the email relay and the sign-in provider. A backup holds them only in encrypted form. Without the same key, everything else comes back, but somebody has to enter each of those passwords again.

Do not store the key next to the backups. Whoever has both can read the passwords.

## Set up the copy off the server

Without this copy, the backups are lost together with the server. Do this before the first people sign in. All settings go into the `.env` file in the root of the repository.

**A bucket,** at Amazon S3 or any store that works the same way:

```sh
OD_BACKUP_TARGET=s3://my-bucket/orgdesk
OD_BACKUP_S3_ENDPOINT=https://s3.amazonaws.com
OD_BACKUP_S3_ACCESS_KEY=...
OD_BACKUP_S3_SECRET_KEY=...
```

Create the bucket yourself. Give the key the right to list, read and write in it, but not to delete. Then nobody who breaks into the server can delete your backups with it. Turn on versioning too, so that nothing can be lost by overwriting it.

**A network share:** mount it on the server at `/mnt/orgdesk-backup`, in `/etc/fstab` so that it comes back after a restart. The service writes as root, so the share must let this server's root user write. Then set:

```sh
OD_BACKUP_TARGET=/mnt/orgdesk-backup
```

If the share is mounted somewhere else, put that folder in `OD_BACKUP_MOUNT` as well.

Now apply the settings and make the first backup:

```sh
orgdesk up -d
orgdesk run --rm backup backup.sh
```

The last line must end with `ok, copied off the server`.

**Cleaning up there.** OrgDesk never deletes anything off the server. You will find one folder per backup, and one folder `files` that all of them share.

- You can delete old dated folders. In a bucket, an expiry rule for names that start with `orgdesk/20` does it for you.
- Never delete `files`, and never let a rule expire it. Every backup needs it.
- A file that someone deletes in OrgDesk leaves the backups on the server after 14 days. Off the server it stays in `files`.

## Make a backup now

Do this before every update.

```sh
orgdesk run --rm backup backup.sh
```

To see the backups on this server:

```sh
orgdesk run --rm backup ls /backups
```

## Restore on a new server

Use this when the old server is gone. Plan for up to four hours.

1. Install Docker with Docker Compose 2.24 or newer, and get this repository in the same version as on the old server, or a newer one. An older version cannot use the backup.
2. Put the three `.env` files from your secret store back in place. Check that `SECRET_KEY` in `apps/api/.env` is the old one.
3. If the copy is on a network share, mount the share at the same folder as before.
4. Build the images. Do not start anything yet.

   ```sh
   orgdesk build
   ```

5. Find the newest dated folder in your bucket or on the share.
6. Restore it. Give the full address of the folder:

   ```sh
   deployments/orgdesk/backup/restore.sh s3://my-bucket/orgdesk/2026-12-17_020000
   ```

   or, from a share:

   ```sh
   deployments/orgdesk/backup/restore.sh /mnt/orgdesk-backup/2026-12-17_020000
   ```

   The script copies the files back, restores the database and starts OrgDesk.

   If you have the backup somewhere else, copy the dated folder and the folder `files` into `/mnt/orgdesk-backup` on the new server, and give the second command.

7. Check it before you let people in:
   - `orgdesk ps` shows every service as running, except `migrator`, which stops when it has finished.
   - You can sign in, and you can open a work item and download a file attached to it.
   - The email settings page can send a test email. If it cannot, the `SECRET_KEY` is probably not the old one.
8. Point your load balancer at the new server.
9. Make a backup, and run the restore test below.

Everything that happened after the backup was made is lost, at most one day of work. Tell people from what time on they have to repeat theirs. Reminders and emails that went out after the backup can go out a second time.

## Go back to an earlier backup on the same server

Use this when the data is damaged but the server is fine. Nobody can use OrgDesk in the meantime.

```sh
orgdesk run --rm backup ls /backups
deployments/orgdesk/backup/restore.sh 2026-12-17_020000 --replace
```

Without `--replace` the script stops as soon as it finds people in the database, so you cannot overwrite a working system by accident.

The backup is first restored beside the current database, and takes its place only when it is complete. If something fails before that, the current database stays as it is, and the script tells you how to start OrgDesk again.

The database you replaced is kept. The script prints its name, such as `plane_replaced_20261217093000`. It still holds everybody's data, so delete it when you are sure that you do not need it:

```sh
orgdesk exec plane-db sh -c 'dropdb -U "$POSTGRES_USER" plane_replaced_20261217093000'
```

Files that were added after the backup stay in the file store, where nobody can open them.

## Test that a backup can be restored

Nobody knows whether a backup works until it has been restored. Run this test before launch, and then at the start of January, April, July and October:

```sh
orgdesk run --rm backup restore-test.sh
```

It restores the newest backup on this server into a scratch database of its own and compares it with the live system: how many rows the 20 largest tables had, the newest entry of the audit log, the name and size of every file, and the content of ten files picked at random. Then it deletes the scratch database. The live data is only read, so you can run it while people work. It needs free disk space for a second copy of the database.

The last line says `ok` or names what did not match. The result also appears on the Background jobs page.

**Before launch, also practise a full restore** on a spare machine, from the copy off the server. Follow "Restore on a new server" up to step 7, write down how long it takes, and keep to these three rules:

- Before step 6, block the spare machine's way to your email relay. It has the real settings and the real addresses, and would send real reminders.
- Leave `OD_BACKUP_TARGET` empty on the spare machine, so that it does not add its own backups to the real ones. The script does not need that setting.
- When you are done, delete the data. This command removes everything OrgDesk holds on the machine where you run it, so make sure that it is the spare one: `orgdesk down --volumes`.

## What the warnings on the Background jobs page mean

Org admins find this page in the settings.

| What the page says | What it means | What to do |
|---|---|---|
| No place off this server is set | `OD_BACKUP_TARGET` is empty. Backups are made, but they are lost if this server is lost | Follow "Set up the copy off the server" |
| The last backup is older than 26 hours | No backup has worked for more than a day, or none has been made yet. Usually the `backup` service is not running, or the server was off | Run `orgdesk ps backup`. If it is not running, run `orgdesk up -d backup`. Then make a backup by hand |
| The last backup failed | The last try did not finish. If only the copy off the server failed, the backup on this server is still there | Run `orgdesk logs --tail 50 backup` to see the reason, and find it in the table below. When it is solved, make a backup by hand |
| The last restore test failed | The newest backup does not match the live system, so do not rely on it | Make a new backup and run the test again. If it fails again, keep the older backups and find the cause before you delete any of them |

**What the log of the backup service says**

| Message | What to do |
|---|---|
| `The folder … is on this server's own disk` | The share is not mounted. Mount it. The service notices at the next full hour. To copy at once, make a backup by hand |
| `The folder … does not exist in the backup container` | `OD_BACKUP_TARGET` names a folder that the service cannot see. Mount the share at `/mnt/orgdesk-backup`, or put its folder in `OD_BACKUP_MOUNT`, and run `orgdesk up -d backup` |
| `bucket does not exist`, `Access Denied` or `the access key … does not exist` | Check the bucket's name in `OD_BACKUP_TARGET` and the three `OD_BACKUP_S3_` settings. After a change, run `orgdesk up -d backup` |
| `no space left on device` | The disk is full. Lower `OD_BACKUP_KEEP_DAYS`, or make room. Backups share the disk with the database, so do this today |
| `server version mismatch` | The database was updated, but the backup service was not. Give `deployments/orgdesk/backup/Dockerfile` the same `postgres` version as `plane-db`, then run `orgdesk build backup` and `orgdesk up -d backup` |
| `Waiting for another backup, restore or restore test to end` | Nothing is wrong. Only one of them runs at a time |
