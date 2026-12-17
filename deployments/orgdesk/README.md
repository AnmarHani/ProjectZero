# Running OrgDesk in production

This folder starts Plane with our additions. It builds on Plane's own `docker-compose.yml`, so do not copy services out of that file.

## Before the first start

1. Create the settings files from their examples, and replace every password and secret key in them:
   - `.env` from `.env.example`, both in the root of the repository
   - `apps/api/.env` from `apps/api/.env.example`
   - `apps/live/.env` from `apps/live/.env.example`
2. Add the lines of `deployments/orgdesk/.env.example` to the root `.env`.
3. Set `LIVE_SERVER_SECRET_KEY` to the same value in `apps/api/.env` and `apps/live/.env`.
4. Keep a copy of `SECRET_KEY` from `apps/api/.env` in your secret store. Without it, saved passwords such as the email relay's cannot be read after a restore.

| Variable | Required | Meaning |
|---|---|---|
| `WEB_URL` | Yes | The address people open. With `https://`, sign-in cookies are sent only over HTTPS |
| `TRUSTED_PROXIES` | Yes | Address ranges of your load balancers, separated by spaces |
| `GUNICORN_WORKERS` | No | API processes, 2 if not set |
| `LISTEN_HTTP_PORT` | No | Port for the load balancer, 80 if not set |
| `STACK_SUBNET` | No | Addresses the containers use among themselves, `172.30.93.0/24` if not set. Change it if your network already uses that range |
| `OD_INVITATION_DAYS` | No | Days the link in an invitation works, 7 if not set |
| `OD_EMERGENCY_HOURS` | No | Hours an org admin can read an item after opening it with emergency access, 24 if not set |
| `OD_BACKUP_TARGET` | Before launch | Where the daily backup is copied to: an `s3://` address or the folder of a mounted network share. While it is empty, backups stay on this server only |
| `OD_BACKUP_S3_ENDPOINT`, `OD_BACKUP_S3_ACCESS_KEY`, `OD_BACKUP_S3_SECRET_KEY` | For an `s3://` address | The store's address, Amazon S3 if not set, and the key for it |
| `OD_BACKUP_MOUNT` | No | Where the network share is mounted on this server, `/mnt/orgdesk-backup` if not set |
| `OD_BACKUP_HOUR` | No | Hour of the daily backup in UTC, 2 if not set |
| `OD_BACKUP_KEEP_DAYS` | No | Days a backup stays on this server, 14 if not set |

The stack does not start while a required variable is missing.

## Start and update

Run these from the root of the repository:

```sh
docker compose --env-file .env -f deployments/orgdesk/docker-compose.yml build
docker compose --env-file .env -f deployments/orgdesk/docker-compose.yml up -d
```

Database changes are applied by the `migrator` service at each start.

## The account of the admin console

`/god-mode` is the way in when nobody can sign in any more, for example after a wrong change to the Google settings. It has one account. Create it once the stack runs:

```sh
docker compose --env-file .env -f deployments/orgdesk/docker-compose.yml exec api python manage.py od_emergency_account --email emergency@example.com
```

The command prints a password, an address for an authenticator app, and ten recovery codes. Nothing shows them a second time, so keep them where you keep your other emergency passwords. The account belongs to nobody: it is in no list of people and opens no project.

If the console has an account already, give its email address. The account keeps its password and everything it can open, and from then on the console also asks for a code. Until you run the command, the password alone opens the console.

- Codes lost: run the command again. The old codes and open sessions of the console end.
- Password lost: run `python manage.py reset_password <email>` the same way.
- Five wrong codes in ten minutes lock the account for fifteen minutes. Running the command again opens it at once.

## Backups

The `backup` service saves the database and the files once a day. [The backup runbook](../../docs/runbook-backup.md) explains how to set up the copy off this server, how to restore, and how to test a restore.

After a change to the scripts in `backup/`, try them on a small stack of their own with `backup/test.sh`.

## Your load balancer

Only the `proxy` service opens a port, and it speaks plain HTTP. The load balancer in front of it must:

- end HTTPS and forward plain HTTP to that port
- redirect HTTP to HTTPS
- allow a response of at least ten minutes for addresses under `/api/od/ai/`, because a small AI server writes slowly
- use `/api/od/health/ready` as its health check: it answers 200 when the server can work, and 503 when the database, the cache or the job queue cannot be reached

Keep the port closed to everyone except the load balancer.
