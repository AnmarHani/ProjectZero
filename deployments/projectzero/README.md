# Running ProjectZero in production

This folder starts ProjectZero. It builds on the `docker-compose.yml` in the root of the repository, so do not copy services out of that file.

## Before the first start

From the root of the repository, with the address people will open and the address of your load balancer:

```sh
deployments/projectzero/prepare.sh https://desk.example.com 10.0.0.5
```

It writes `.env`, `apps/api/.env` and `apps/live/.env` with fresh passwords and keys, and never changes files that are there already. Without any address it prepares a trial on this computer at http://localhost:8080.

The server does not start with a password or key from the example files, so do not copy those by hand. The log then names the settings to change. On a server that has run with them, change the password in the running service first, then in `.env` and `apps/api/.env`:

```sh
docker compose exec plane-db psql -U plane -c '\password'
docker compose exec -u rabbitmq plane-mq rabbitmqctl change_password plane
```

The storage takes its key from `.env` at each start. `LIVE_SERVER_SECRET_KEY` is the same in `apps/api/.env` and `apps/live/.env`. A new `SECRET_KEY` signs everybody out, and the passwords saved in the settings have to be entered again.

Each network address, which a whole office may share, can use the sign-in pages 60 times a minute (`AUTHENTICATION_RATE_LIMIT` in `apps/api/.env`, for example `120/minute`). Wrong passwords are refused after 10 in 15 minutes for one account and 50 for one address.

Keep a copy of `SECRET_KEY` from `apps/api/.env` and of `PZ_BACKUP_KEY` from `.env` in your secret store. Without the first, saved passwords such as the email relay's cannot be read after a restore. Without the second, nobody can restore a backup from its copy off this server. Then look through the settings in `.env`:

| Variable                                                                      | Required               | Meaning                                                                                                                                               |
| ----------------------------------------------------------------------------- | ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `WEB_URL`                                                                     | Yes                    | The address people open. With `https://`, sign-in cookies are sent only over HTTPS                                                                    |
| `TRUSTED_PROXIES`                                                             | Yes                    | The address of your load balancer, the second one given to `prepare.sh`. Several are separated by spaces. See [below](#your-load-balancer)            |
| `VALKEY_PASSWORD`, `VALKEY_LIVE_PASSWORD`                                     | Yes                    | Passwords of the cache, one for the API and one for the realtime server. `prepare.sh` writes them, also into the two addresses that use them          |
| `GUNICORN_WORKERS`                                                            | No                     | API processes, 2 if not set                                                                                                                           |
| `LISTEN_HTTP_PORT`                                                            | No                     | Port for the load balancer, 80 if not set                                                                                                             |
| `STACK_SUBNET`                                                                | No                     | Addresses the containers use among themselves, `172.30.93.0/24` if not set. Change it if your network already uses that range                         |
| `CONNECT_SRC`                                                                 | No                     | Address of a file storage outside this server. Leave it empty otherwise                                                                               |
| `PZ_INVITATION_DAYS`                                                          | No                     | Days the link in an invitation works, 7 if not set                                                                                                    |
| `PZ_EMERGENCY_HOURS`                                                          | No                     | Hours an org admin can read an item after opening it with emergency access, 24 if not set                                                             |
| `PZ_TOKEN_CALLS_PER_MINUTE`                                                   | No                     | Calls a program may make in a minute with one access token, 300 if not set                                                                            |
| `PZ_MEMORY_DB` and others                                                     | No                     | The most memory each service may use. `prepare.sh` writes them. See [below](#memory)                                                                  |
| `PZ_BACKUP_TARGET`                                                            | Before launch          | Where the daily backup is copied to: an `s3://` address or the folder of a mounted network share. While it is empty, backups stay on this server only |
| `PZ_BACKUP_KEY`                                                               | Before launch          | Encrypts the copy off this server. `prepare.sh` writes one. While it is empty, whoever can open the bucket or the share can read everything in it     |
| `PZ_BACKUP_S3_ENDPOINT`, `PZ_BACKUP_S3_ACCESS_KEY`, `PZ_BACKUP_S3_SECRET_KEY` | For an `s3://` address | The store's address, Amazon S3 if not set, and the key for it                                                                                         |
| `PZ_BACKUP_MOUNT`                                                             | No                     | Where the network share is mounted on this server, `/mnt/projectzero-backup` if not set                                                               |
| `PZ_BACKUP_HOUR`                                                              | No                     | Hour of the daily backup in UTC, 2 if not set                                                                                                         |
| `PZ_BACKUP_KEEP_DAYS`                                                         | No                     | Days a backup stays on this server, 14 if not set                                                                                                     |

The stack does not start while a required variable is missing.

## Start and update

Run these from the root of the repository:

```sh
docker compose build
docker compose up -d
```

The line `COMPOSE_FILE` in `.env` tells Docker which services belong to the server. If your `.env` is older than `prepare.sh`, add `COMPOSE_FILE=deployments/projectzero/docker-compose.yml` to it.

Database changes are applied by the `migrator` service at each start.

If your `.env` has no `VALKEY_PASSWORD`, make up two passwords of letters and digits before you update, and write each of them in two places:

- `VALKEY_PASSWORD` in `.env`, and `REDIS_URL="redis://:<password>@plane-redis:6379/"` in `apps/api/.env`
- `VALKEY_LIVE_PASSWORD` in `.env`, and `REDIS_URL="redis://live:<password>@plane-redis:6379/"` in `apps/live/.env`

### The update to RabbitMQ 4

From December 2026 the job queue is RabbitMQ 4. It cannot open the data of version 3.13, so it starts empty, on a new volume. Work that still waits in the old queue, such as emails, would not be done. Let the queue run empty first, after `docker compose build` and before `docker compose up -d`:

```sh
docker compose stop proxy beat-worker
docker compose exec -u rabbitmq plane-mq rabbitmqctl list_queues -p plane name messages
```

The first command closes the app for everybody. Repeat the second one until it shows 0 for `celery`, then run `docker compose up -d`. A few can stay for hours when the address of a webhook does not answer, because its calls are tried again and again. Those calls are lost if you do not wait. If you changed `RABBITMQ_VHOST` in `apps/api/.env`, write that name in place of `plane` after `-p`.

The old volume stays as it is, so you can still go back to the version before. When everything works, you can delete it:

```sh
docker volume rm projectzero_rabbitmq_data
```

## Memory

Each service has a limit, so that one that runs wild is ended and started again, and does not take the whole server with it. The limits are far above normal use, and together they are more than the server has. The database may use half of the memory, the API and the worker 40% each.

`prepare.sh` writes the limits into `.env` for the memory of the server. If your `.env` is older or the server got more memory, set those you need yourself, for example `PZ_MEMORY_DB=16g`, and run `docker compose up -d`. What is not set has a limit for a server with 8 GB:

| Setting                                                                    | Service                        | If not set |
| -------------------------------------------------------------------------- | ------------------------------ | ---------- |
| `PZ_MEMORY_DB`                                                             | Database                       | 4g         |
| `PZ_MEMORY_API`, `PZ_MEMORY_WORKER`                                        | API, background jobs           | 3g each    |
| `PZ_MEMORY_REDIS`, `PZ_MEMORY_LIVE`, `PZ_MEMORY_MINIO`, `PZ_MEMORY_BACKUP` | Cache, realtime, files, backup | 2g each    |
| `PZ_MEMORY_MQ`, `PZ_MEMORY_PROXY`, `PZ_MEMORY_BEAT`                        | Job queue, proxy, timetable    | 1g each    |
| `PZ_MEMORY_WEB`, `PZ_MEMORY_ADMIN`                                         | Pages of the app and console   | 512m each  |

The worker starts one process for each processor. On a server with many processors and little memory, give `PZ_MEMORY_WORKER` at least 200 MB for each. To see what the services use, run `docker stats --no-stream`.

## What the parts can reach

Only the proxy opens a port. To open it at one address of the server only, give the address as well: `LISTEN_HTTP_PORT=10.0.0.5:80`. The database, the queue and the cache have a network of their own, which the web apps and the proxy cannot reach. Each container keeps at most 100 MB of log, so send the logs elsewhere if you need them for longer.

## The first person

A new server belongs to nobody. Each time it starts without an Owner, its log shows the address of the app and a setup code:

```sh
docker compose logs api
```

Open the address and enter the code. The app then asks for the name of the organization, your name, email and password, and makes you the Owner. A guide leads through the rest: name and logo, language, people, departments, teams, sign-in, email, AI and the emergency account. Every step can wait, and the guide stays in the organization settings.

- The code works once. A restart prints a new one and ends the old one.
- Ten wrong codes lock the page for 15 minutes, for everybody.
- For a new code without a restart, which also ends the lock:

```sh
docker compose exec api python manage.py pz_setup_code
```

## The organization Owner

For an installation without a browser, a command sets up the organization and its first Owner instead. Wait for the migrations, and replace the example name, URL slug and email:

```sh
docker compose exec api python manage.py pz_bootstrap --name "Example" --slug example --org-admin owner@example.com
```

Running the command again keeps the current Owner. If the command created the account and you use password sign-in, set a password at the prompt.

```sh
docker compose exec api python manage.py reset_password owner@example.com
```

On update, the earliest active Admin grant determines the Owner. Ties favor a named person, then the earliest membership, then the lowest user ID. If a team, department or everyone held Admin, the update gives that role individually to the active people it covered. Future members do not inherit Admin. Review the Owner and Admin list in organization settings after updating.

If no active person held Admin, the update leaves ownership unassigned. If the Owner cannot sign in, or ownership is unassigned, verify the replacement's identity and use their existing active account.

```sh
docker compose exec api python manage.py pz_transfer_owner replacement@example.com
```

The previous Owner becomes an Admin. Both people and the other Admins receive a notice, and the audit log records the transfer. For a planned handover, the Owner can transfer ownership in organization settings before anyone deactivates the account.

## The account of the admin console

`/admin` is the way in when nobody can sign in any more, for example after a wrong change to the Google settings. It has one account. The last step of the setup guide creates it, and so does this command:

```sh
docker compose exec api python manage.py pz_emergency_account --email emergency@example.com
```

Both show a password, an address for an authenticator app, and ten recovery codes. Nothing shows them a second time, so keep them where you keep your other emergency passwords. The account belongs to nobody: it is in no list of people and opens no project.

If the console has an account already, give its email address. The account keeps its password and everything it can open, and from then on the console also asks for a code. Until you run the command, the password alone opens the console.

- Codes lost: run the command again. The old codes and open sessions of the console end.
- Password lost: run `python manage.py reset_password <email>` the same way.
- Five wrong codes in ten minutes lock the account for fifteen minutes. Running the command again opens it at once.

## Delete old requests

Managers of a department can delete its closed requests in its settings, with the consent of a second person. The same from the server, here for the requests of IT that ended before 2025:

```sh
docker compose exec api python manage.py pz_purge --department IT --before 2025-01-01
```

It counts the requests that were resolved, closed, rejected or withdrawn before that day and asks before it deletes them, unless you add `--yes`. Open requests and drafts stay. The requests go with their files, comments and notices, and the audit log records how many.

## Backups

The `backup` service saves the database and the files once a day. [The backup runbook](../../docs/backup-and-restore.md) explains how to set up the copy off this server, how to restore, and how to test a restore.

After a change to the scripts in `backup/`, try them on a small stack of their own with `backup/test.sh`.

## What leaves this server

ProjectZero sends no usage data to anybody, and it does not ask anyone for a newer version. The code that did this in Plane is removed, not switched off, and a test fails if it comes back. The proxy also tells the browser to load programs, styles, fonts and data only from your address, and to send data nowhere else. If another proxy serves the pages, give it the same `Content-Security-Policy` as in `apps/proxy/Caddyfile.projectzero`, and send `/.well-known/oauth-*` to the API as there, where AI agents read how to sign in.

The server contacts others only for what you set up yourself: your email server, sign-in with Google, GitHub, GitLab or Gitea, your AI server, Calendly, Unsplash pictures, and the storage for backups. Caddy asks Let's Encrypt for a certificate only if you let it end HTTPS.

One thing is up to the people who write: a picture pasted from another website is loaded from that website, by the browser of everyone who opens the text, and by this server when the text is exported to PDF.

Building the images downloads packages from the public registries of npm, Python, Alpine and Docker. The build tools are told not to report anything.

## Your load balancer

Only the `proxy` service opens a port, and it speaks plain HTTP. The load balancer in front of it must:

- end HTTPS and forward plain HTTP to that port
- redirect HTTP to HTTPS
- allow a response of at least ten minutes for addresses under `/api/pz/ai/`, because a small AI server writes slowly
- use `/api/pz/health/ready` as its health check: it answers 200 when the server can work, and 503 when the database, the cache or the job queue cannot be reached

Keep the port closed to everyone except the load balancer.

`TRUSTED_PROXIES` names it. Only the load balancer is believed when it says which address a visitor comes from, and wrong passwords are counted by that address. So name the load balancer alone, not the network it is in.

- Without its address, all visitors count as one, and 50 wrong passwords in 15 minutes close the sign-in for everybody.
- A load balancer on this same computer usually shows as `172.30.93.1`, the first address of `STACK_SUBNET`.
- Until December 2026 `prepare.sh` wrote all private networks there. If your `.env` still says `10.0.0.0/8 172.16.0.0/12 192.168.0.0/16`, replace it and run `docker compose up -d`.
