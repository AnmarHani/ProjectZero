# Backups and restoring

For the person who runs the server. It says what is saved, how to get it back, and what to do when a backup fails.

Run every command in the folder of the server, where `.env` is: `/opt/projectzero`, or the root of the repository if the server runs from the source code. If `./projectzero` is missing there, use `deployments/projectzero/projectzero` instead.

## What is backed up

The `backup` service makes one backup a day, at 02:00 UTC if you have not changed `PZ_BACKUP_HOUR`. It saves two things:

- the whole database: people, projects, work items, requests, settings and the audit log
- every uploaded file

If the server was off at that hour, or the backup could not be made, it tries again at the next full hour.

Each backup is a folder named after its date and time in UTC, such as `2026-12-17_020000`. Backups on the server are removed after 14 days (`PZ_BACKUP_KEEP_DAYS`). The same backup is also copied off the server, if you have set a place for it.

**Not backed up:**

- The `.env` files. They hold passwords, so you keep them yourself. See the next section.
- The cache (Valkey) and the message queue (RabbitMQ). They hold nothing that has to last.
- The program itself. It is in the release, or built again from the source code.

**Who can read a backup.** A backup holds everything, including personal tasks and private requests.

- **On this server** it is not encrypted, like the database beside it. Whoever can sign in to the server as root can read it.
- **Off the server** it is encrypted when `PZ_BACKUP_KEY` is set in `.env`. `prepare.sh` writes a key for each new server. The storage then shows only the dates of the backups, the internal ids of the workspaces, and the number and size of the files. The database, the uploaded files and their names cannot be read there.
- **Without that key** nobody can read the copies off the server, and nobody can restore them.

While `PZ_BACKUP_KEY` is empty, whoever can open the bucket or the share can read everything in it. The Backups and jobs page then says so. [Encrypt the copy off the server](#encrypt-the-copy-off-the-server) shows how to change that.

## Keep the secret keys somewhere else

Copy these three files to your password manager or secret store, and again whenever you change them:

- `.env`
- `apps/api/.env`
- `apps/live/.env`

Two lines matter most:

- `PZ_BACKUP_KEY` in `.env` encrypts the copies off the server. Without it, they cannot be read by anybody. If the server is lost and the key with it, everything is lost.
- `SECRET_KEY` in `apps/api/.env` encrypts the passwords saved in the settings, such as those of the email relay and the sign-in provider. A backup holds them only in encrypted form. Without the same key, everything else comes back, but somebody has to enter each of those passwords again.

Never store these keys next to the backups. Whoever has both can read everything.

## Set up the copy off the server

Without this copy, the backups are lost together with the server. Do this before the first people sign in. All settings go into `.env`.

**A bucket,** at Amazon S3 or any store that works the same way:

```sh
PZ_BACKUP_TARGET=s3://my-bucket/projectzero
PZ_BACKUP_S3_ENDPOINT=https://s3.amazonaws.com
PZ_BACKUP_S3_ACCESS_KEY=...
PZ_BACKUP_S3_SECRET_KEY=...
```

Create the bucket yourself. Give the access key the right to list, read and write in it, but not to delete. Then nobody who breaks into the server can delete your backups with it. Turn on versioning too, so that nothing can be lost by overwriting it.

**A network share:** mount it on the server at `/mnt/projectzero-backup`, in `/etc/fstab` so that it comes back after a restart. The service writes as root, so the share must let this server's root user write. Then set:

```sh
PZ_BACKUP_TARGET=/mnt/projectzero-backup
```

If the share is mounted somewhere else, put that folder in `PZ_BACKUP_MOUNT` as well.

Now apply the settings and make the first backup:

```sh
docker compose up -d
./projectzero backup
```

The last line must end with `ok, copied off the server, encrypted`. Without `, encrypted` at the end, `PZ_BACKUP_KEY` is empty.

**Cleaning up there.** ProjectZero never deletes anything off the server. You will find one folder per backup, and one folder that all of them share: `files-encrypted`, or `files` for backups that are not encrypted.

- You can delete old dated folders. In a bucket, an expiry rule for names that start with `projectzero/20` does it for you.
- Never delete the shared folder while there is a dated folder that needs it, and never let a rule expire it.
- A file that someone deletes in ProjectZero leaves the backups on the server after 14 days. Off the server it stays in the shared folder.

## Encrypt the copy off the server

A server that `prepare.sh` has set up does this from the start. On an older one, set the key yourself:

1. Make a key, and write it into `.env` as `PZ_BACKUP_KEY`:

   ```sh
   openssl rand -hex 32
   ```

2. Save the key in your secret store before you go on.
3. Apply it, and make a backup:

   ```sh
   docker compose up -d
   ./projectzero backup
   ```

   This backup sends every uploaded file once more, into the folder `files-encrypted`, so it takes as long as the first one, and the storage needs room for both. The next ones send only new files.

4. The older backups stay as they are, not encrypted, and can still be restored. Delete their dated folders when you no longer need them, and then the folder `files`. If the bucket keeps old versions, delete those as well.

The encryption is that of [rclone](https://rclone.org/crypt/), a free program that is also used to read the copies back. So the backups can be opened without ProjectZero as well: a `crypt` remote with this key as its password, and with the names of folders left as they are.

**To change the key,** do the same with a new one. A backup can be restored only with the key it was made with, so keep the old key until the last backup made with it is gone. Both kinds of files lie in `files-encrypted`, where you cannot tell them apart. To get rid of the old ones, set `PZ_BACKUP_TARGET` to a new folder together with the new key, and delete the old folder later.

## Make a backup now

`./projectzero update` does this by itself before it changes anything. Do it by hand before you update a server that you build from the source code.

```sh
./projectzero backup
```

To see the backups on this server:

```sh
./projectzero backup list
```

## Restore on a new server

Use this when the old server is gone. Plan for up to four hours.

1. Install Docker with Docker Compose 2.26.1 or newer, and get ProjectZero in the same version as on the old server, or a newer one. An older version cannot use the backup. From a release, [download and unpack it](self-hosting/install.md#install-a-release) and make the folder of the server, here for version 1.0.0:

   ```sh
   mkdir -p /opt/projectzero/releases
   mv projectzero-1.0.0 /opt/projectzero/releases/1.0.0
   cd /opt/projectzero
   ```

   From the source code, get the repository and go into its folder.

2. Put the three `.env` files from your secret store back in place, and the folder `certs` if you had one. In `.env`, `COMPOSE_FILE` must name the version that you have just put there, such as `releases/1.0.0/docker-compose.yml`, and `PZ_HOME` this folder. Check that `PZ_BACKUP_KEY` in `.env` and `SECRET_KEY` in `apps/api/.env` are the old ones.
3. If the copy is on a network share, mount the share at the same folder as before.
4. Get the images. Do not start anything yet.

   ```sh
   docker compose pull --ignore-buildable
   docker compose build
   ```

   With a release only the first command is needed.

5. Find the newest dated folder in your bucket or on the share.
6. Restore it. Give the full address of the folder:

   ```sh
   ./projectzero restore s3://my-bucket/projectzero/2026-12-17_020000
   ```

   or, from a share:

   ```sh
   ./projectzero restore /mnt/projectzero-backup/2026-12-17_020000
   ```

   The script decrypts the backup if it is encrypted, copies the files back, restores the database and starts ProjectZero.

   If you have the backup somewhere else, copy the dated folder and the folder `files-encrypted`, or `files` for a backup that is not encrypted, into `/mnt/projectzero-backup` on the new server, and give the second command.

7. Check it before you let people in:
   - `docker compose ps --all` shows every service as running, except `migrator`, which stops when it has finished.
   - You can sign in, and you can open a work item and download a file attached to it.
   - The email settings page can send a test email. If it cannot, the `SECRET_KEY` is probably not the old one.
8. Point your load balancer at the new server.
9. Make a backup, and run the restore test below.

Everybody signs in again, because sign-ins are not kept in backups. Everything that happened after the backup was made is lost, at most one day of work. Tell people from what time on they have to repeat theirs. Reminders and emails that went out after the backup can go out a second time.

## Go back to an earlier backup on the same server

Use this when the data is damaged but the server is fine. Nobody can use ProjectZero in the meantime.

```sh
./projectzero backup list
./projectzero restore 2026-12-17_020000 --replace
```

Without `--replace` the script stops as soon as it finds people in the database, so you cannot overwrite a working system by accident.

The backup is first restored beside the current database, and takes its place only when it is complete. If something fails before that, the current database stays as it is, and the script tells you how to start ProjectZero again.

The database you replaced is kept. The script prints its name, such as `plane_replaced_20261217093000`. It still holds everybody's data, so delete it when you are sure that you do not need it:

```sh
docker compose exec plane-db sh -c 'dropdb -U "$POSTGRES_USER" plane_replaced_20261217093000'
```

Files that were added after the backup stay in the file store, where nobody can open them.

## Test that a backup can be restored

Nobody knows whether a backup works until it has been restored. Run this test before launch, and then at the start of January, April, July and October:

```sh
./projectzero backup test
```

It restores the newest backup on this server into a scratch database of its own and compares it with the live system: how many rows the 20 largest tables had, the newest entry of the audit log, the name and size of every file, and the content of ten files picked at random. Then it deletes the scratch database. The live data is only read, so you can run it while people work. It needs free disk space for a second copy of the database.

The last line says `ok` or names what did not match. The result also appears on the Backups and jobs page.

**Before launch, also practise a full restore** on a spare machine, from the copy off the server. Follow "Restore on a new server" up to step 7, write down how long it takes, and keep to these three rules:

- Before step 6, block the spare machine's way to your email relay. It has the real settings and the real addresses, and would send real reminders.
- Leave `PZ_BACKUP_TARGET` empty on the spare machine, so that it does not add its own backups to the real ones. The script does not need that setting.
- When you are done, delete the data. This command removes everything ProjectZero holds on the machine where you run it, so make sure that it is the spare one: `docker compose down --volumes`.

## What the warnings on the Backups and jobs page mean

Org admins find this page in the settings, under Data.

| What the page says                     | What it means                                                                                                                           | What to do                                                                                                                           |
| -------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| No place off this server is set        | `PZ_BACKUP_TARGET` is empty. Backups are made, but they are lost if this server is lost                                                 | Follow "Set up the copy off the server"                                                                                              |
| The last backup is older than 26 hours | No backup has worked for more than a day, or none has been made yet. Usually the `backup` service is not running, or the server was off | Run `docker compose ps backup`. If it is not running, run `docker compose up -d backup`. Then make a backup by hand                  |
| The last backup failed                 | The last try did not finish. If only the copy off the server failed, the backup on this server is still there                           | Run `./projectzero logs backup` to see the reason, and find it in the table below. When it is solved, make a backup by hand          |
| The last restore test failed           | The newest backup does not match the live system, so do not rely on it                                                                  | Make a new backup and run the test again. If it fails again, keep the older backups and find the cause before you delete any of them |

**What the log of the backup service says**

| Message                                                                                                      | What to do                                                                                                                                                                                                                     |
| ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `The folder … is on this server's own disk`                                                                  | The share is not mounted. Mount it. The service notices at the next full hour. To copy at once, make a backup by hand                                                                                                          |
| `The folder … does not exist in the backup container`                                                        | `PZ_BACKUP_TARGET` names a folder that the service cannot see. Mount the share at `/mnt/projectzero-backup`, or put its folder in `PZ_BACKUP_MOUNT`, and run `docker compose up -d backup`                                     |
| `NoSuchBucket`, `AccessDenied`, `InvalidAccessKeyId`, `SignatureDoesNotMatch` or `is a file not a directory` | Check the bucket's name in `PZ_BACKUP_TARGET` and the three `PZ_BACKUP_S3_` settings. After a change, run `docker compose up -d backup`                                                                                        |
| `no space left on device`                                                                                    | The disk is full. Lower `PZ_BACKUP_KEEP_DAYS`, or make room. Backups share the disk with the database, so do this today                                                                                                        |
| `server version mismatch`                                                                                    | The database was updated, but the backup service was not. Give `deployments/projectzero/backup/Dockerfile` the same `postgres` version as `plane-db`, then run `docker compose build backup` and `docker compose up -d backup` |
| `Waiting for another backup, restore or restore test to end`                                                 | Nothing is wrong. Only one of them runs at a time                                                                                                                                                                              |

**What `restore.sh` says**

In the first four cases your data is as it was. After the fourth, ProjectZero is stopped, and the script says how to start it again.

| Message                                                       | What to do                                                                                                                                                                                                              |
| ------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `There is no backup in …`                                     | Give the address of the dated folder itself, such as `s3://my-bucket/projectzero/2026-12-17_020000`                                                                                                                     |
| `… is encrypted, and PZ_BACKUP_KEY in .env is empty`          | Put the key from your secret store into `.env` and run the command again                                                                                                                                                |
| `… was encrypted with another key than PZ_BACKUP_KEY in .env` | The key was changed after this backup, or it belongs to another server. Put the key from that time into `.env`                                                                                                          |
| `The database in this backup is damaged or could not be read` | Look at the lines above it. If they say `failed to authenticate decrypted block`, the backup was changed or damaged in its storage: take another dated folder. Otherwise check the connection and run the command again |
| `Warning: some files in … are damaged and were left out`      | Everything else is restored. The lines above name the files. If the storage keeps older versions, get those back and restore once more with `--replace`                                                                 |
| `Warning: this backup had … files, and only … were found`     | Files are missing in the shared folder. Everything else is restored                                                                                                                                                     |
