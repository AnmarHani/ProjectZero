# Install ProjectZero on a server

For the person who runs the server. It takes about half an hour, most of it waiting.

## What you need

- A computer with Linux and 8 GB of memory or more, with an x86 (amd64) or ARM (arm64) processor, and 40 GB of free disk. It works for a few people with 4 GB.
- [Docker](https://docs.docker.com/engine/install/) with Docker Compose 2.26.1 or newer. `docker compose version` shows yours.
- A name for it, such as `desk.example.com`, that leads to this server or to your load balancer.
- One of three ways for HTTPS. [HTTPS and your domain](https-and-domain.md) helps you choose:
  - `auto`: the server gets a free certificate by itself
  - `files`: you have a certificate
  - `proxy`: a load balancer in front of the server takes care of it

## Install a release

1. Download the two files of the newest release, and check that they arrived whole. Write the version you want in the first line:

   ```sh
   version=1.0.0
   page=https://github.com/AnmarHani/ProjectZero/releases/download/v$version
   curl -fLO $page/projectzero-$version.tar.gz -fLO $page/SHA256SUMS
   sha256sum --check --ignore-missing SHA256SUMS
   ```

   The last line must say `OK`.

2. Unpack it and start:

   ```sh
   tar -xzf projectzero-$version.tar.gz
   sudo projectzero-$version/projectzero install
   ```

   It asks for the folder, the address and the way of HTTPS. Then it makes up the passwords, downloads the images and starts the app. With `files` it stops once, so that you can put your certificate into the folder `certs`. Then run the same command again.

3. Open the address and enter the setup code that is shown at the end.

If it stops with an error, repair the reason and run the same command again. It goes on where it was.

Everything is now in one folder, `/opt/projectzero` if you did not choose another one:

| What                                      | What it holds                                                                    |
| ----------------------------------------- | -------------------------------------------------------------------------------- |
| `.env`, `apps/api/.env`, `apps/live/.env` | The settings. [All settings of a server](configuration.md) explains each of them |
| `projectzero`                             | The command for everything else. It is also in your path                         |
| `releases`                                | The files of this version, and of the one before after an update                 |
| `certs`                                   | Your certificate, with the way `files`                                           |
| `state`                                   | How the last update went, and its log                                            |

The data itself is in volumes of Docker.

To install without questions, for example from a script:

```sh
sudo projectzero-1.0.0/projectzero install --yes --dir /opt/projectzero --domain desk.example.com --https auto --email it@example.com
```

`--balancer 10.0.0.5` names the load balancer for `--https proxy`, `--set NAME=value` writes a setting into `.env`, and `--updater` lets admins start an update in the app.

## From the source code

To try it on your own computer, or to run a version that you have changed:

```sh
git clone https://github.com/AnmarHani/ProjectZero.git && cd ProjectZero
deployments/projectzero/prepare.sh
docker compose up -d --build
```

It answers at http://localhost:8080, and `docker compose logs api` shows the setup code. For a real server, give `prepare.sh` the address and the load balancer, or the way of HTTPS:

```sh
deployments/projectzero/prepare.sh https://desk.example.com 10.0.0.5
deployments/projectzero/prepare.sh --https auto https://desk.example.com
```

`prepare.sh` never changes files that are there already. The command `./projectzero` works here as well.

## Keep two keys somewhere else

Before people start, copy these two lines to your password manager or secret store:

- `SECRET_KEY` from `apps/api/.env`. Without it, saved passwords such as that of the email server cannot be read after a restore.
- `PZ_BACKUP_KEY` from `.env`. Without it, nobody can restore a backup from its copy off this server.

Then [set up that copy](../backup-and-restore.md#set-up-the-copy-off-the-server). Until you do, the backups are lost together with the server.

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

Run this and the other `docker compose` commands in the folder of the server.

## The organization Owner

For an installation without a browser, a command sets up the organization and its first Owner instead. Replace the example name, URL slug and email:

```sh
docker compose exec api python manage.py pz_bootstrap --name "Example" --slug example --org-admin owner@example.com
```

Running the command again keeps the current Owner. If the command created the account and you use password sign-in, set a password at the prompt:

```sh
docker compose exec api python manage.py reset_password owner@example.com
```

If the Owner cannot sign in, or there is none, make sure who the replacement is and use their existing active account:

```sh
docker compose exec api python manage.py pz_transfer_owner replacement@example.com
```

The previous Owner becomes an Admin. Both people and the other Admins receive a notice, and the audit log records the transfer. For a planned handover, the Owner can transfer ownership in the organization settings before anyone deactivates the account.

On the first update of a server from before December 2026, the earliest active Admin grant determines the Owner. Ties favor a named person, then the earliest membership, then the lowest user ID. If a team, department or everyone held Admin, the update gives that role individually to the active people it covered, and future members do not inherit it. Look through the list of Owner and Admins in the organization settings afterwards. If no active person held Admin, there is no Owner yet, and the command above names one.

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

## Passwords

The server does not start with a password or key from the example files. The log then names the settings to change. On a server that has run with them, change the password in the running service first, then in `.env` and `apps/api/.env`:

```sh
docker compose exec plane-db psql -U plane -c '\password'
docker compose exec -u rabbitmq plane-mq rabbitmqctl change_password plane
```

The storage takes its key from `.env` at each start. The passwords of the cache stand in two places each: `VALKEY_PASSWORD` in `.env` and `REDIS_URL` in `apps/api/.env`, `VALKEY_LIVE_PASSWORD` in `.env` and `REDIS_URL` in `apps/live/.env`. `./projectzero config check` finds two places that do not agree.

Each network address, which a whole office may share, can use the sign-in pages 60 times a minute (`AUTHENTICATION_RATE_LIMIT`). Wrong passwords are refused after 10 in 15 minutes for one account and 50 for one address.

## Memory

Each service has a limit, so that one that runs wild is ended and started again, and does not take the whole server with it. The limits are far above normal use, and together they are more than the server has. The database may use half of the memory, the API and the worker 40% each.

The limits are written into `.env` for the memory of the server when it is installed. If the server got more memory, set those you need yourself, for example `PZ_MEMORY_DB=16g`, and run `docker compose up -d`. What is not set has a limit for a server with 8 GB. [All settings of a server](configuration.md#speed-and-memory) names them.

The worker starts one process for each processor. On a server with many processors and little memory, give `PZ_MEMORY_WORKER` at least 200 MB for each. To see what the services use, run `docker stats --no-stream`.

## What the parts can reach

Only the proxy opens a port. To open it at one address of the server only, give the address as well: `LISTEN_HTTP_PORT=10.0.0.5:80`. The database, the queue and the cache have a network of their own, which the web apps and the proxy cannot reach. Each container keeps at most 100 MB of log, so send the logs elsewhere if you need them for longer.

## What leaves this server

ProjectZero sends no usage data to anybody. The code that did this in Plane is removed, not switched off, and a test fails if it comes back. It looks for a newer version only when an admin presses the button for it or switches the daily check on, and says nothing about your server then. [Updates](updates.md#look-for-a-newer-version) says more.

The proxy also tells the browser to load programs, styles, fonts and data only from your address, and to send data nowhere else. If another proxy serves the pages, give it the same `Content-Security-Policy` as in `apps/proxy/Caddyfile.projectzero`, and send `/.well-known/oauth-*` to the API as there, where AI agents read how to sign in.

The server contacts others only for what you set up yourself: your email server, sign-in with Google, GitHub, GitLab or Gitea, your AI server, Calendly, Unsplash pictures, and the storage for backups. With `auto` it asks Let's Encrypt for a certificate.

One thing is up to the people who write: a picture pasted from another website is loaded from that website, by the browser of everyone who opens the text, and by this server when the text is exported to PDF.

Building the images yourself downloads packages from the public registries of npm, Python, Alpine and Docker. The build tools are told not to report anything.

## Delete old requests

Managers of a department can delete its closed requests in its settings, with the consent of a second person. The same from the server, here for the requests of IT that ended before 2025:

```sh
docker compose exec api python manage.py pz_purge --department IT --before 2025-01-01
```

It counts the requests that were resolved, closed, rejected or withdrawn before that day and asks before it deletes them, unless you add `--yes`. Open requests and drafts stay. The requests go with their files, comments and notices, and the audit log records how many.

## Look after it

| Command                      | What it does                                                      |
| ---------------------------- | ----------------------------------------------------------------- |
| `./projectzero status`       | Shows what runs, in which version, and the last backup and update |
| `./projectzero config check` | Looks for mistakes in the settings, and changes nothing           |
| `./projectzero logs api`     | Shows the last lines of the log of one service, or of all         |
| `./projectzero backup`       | Makes a backup now. [Backups](../backup-and-restore.md) says more |
| `./projectzero update`       | Installs a newer version. [Updates](updates.md) says more         |
