<!-- Made by scripts/projectzero/make_settings.py from deployments/projectzero/settings.json. -->

# All settings of a server

The settings are in three files in the folder of the server. `projectzero install` and `prepare.sh` write them, and most servers never need another change.

- `.env`: Docker, the proxy, backups, updates, and most of what is special to ProjectZero
- `apps/api/.env`: the API and the background jobs
- `apps/live/.env`: the realtime server

After a change, check the files and apply them, in the folder of the server:

```sh
./projectzero config check
docker compose up -d
```

A value with a space goes between double quotes. The app does not start while a required setting is empty.

## Address and HTTPS

`projectzero domain` changes the address and the way of HTTPS in all files at once. [HTTPS and your domain](https-and-domain.md) explains the three ways.

| Setting                | File                    | If not set                                       | Meaning                                                                                                                                                                                   |
| ---------------------- | ----------------------- | ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `WEB_URL`              | `.env`, `apps/api/.env` | Required                                         | The address people open, such as `https://desk.example.com`, without a slash at the end. With `https://`, sign-in cookies are sent only over HTTPS                                        |
| `PZ_TLS`               | `.env`                  | `proxy`                                          | Who ends HTTPS: `proxy` for a load balancer in front, `auto` for a certificate from Let's Encrypt, `files` for a certificate of your own                                                  |
| `TRUSTED_PROXIES`      | `.env`                  | Required                                         | The address of the load balancer in front, several with spaces between them. Only it is believed when it says which address a visitor comes from. `127.0.0.1/32` means that there is none |
| `CERT_EMAIL`           | `.env`                  | Empty                                            | With `PZ_TLS=auto`: where Let's Encrypt writes to when something is wrong with the certificate                                                                                            |
| `CERT_ACME_CA`         | `.env`                  | `https://acme-v02.api.letsencrypt.org/directory` | With `PZ_TLS=auto`: who gives the certificate. Let's Encrypt if not set, or the address of another certificate authority that speaks ACME                                                 |
| `LISTEN_HTTP_PORT`     | `.env`                  | `80`                                             | The port for HTTP. With an address in front it is open there only: `10.0.0.5:80`                                                                                                          |
| `LISTEN_HTTPS_PORT`    | `.env`                  | `443`                                            | The port for HTTPS, with `PZ_TLS=auto` or `files`                                                                                                                                         |
| `STACK_SUBNET`         | `.env`                  | `172.30.93.0/24`                                 | Addresses the containers use among themselves. Change it if your network already uses that range                                                                                          |
| `CONNECT_SRC`          | `.env`                  | Empty                                            | One more address that the browser may exchange data with. Only for a file storage outside this server                                                                                     |
| `CORS_ALLOWED_ORIGINS` | `apps/api/.env`         | Required                                         | The same address as `WEB_URL`. Pages from other addresses may not use the API                                                                                                             |

## Passwords and keys

`projectzero install` and `prepare.sh` make them up. Where two files are named, the value must be the same in both, except for `REDIS_URL`. A password of a running service has to be changed in the service as well, as [Passwords](install.md#passwords) shows.

| Setting                  | File                              | If not set | Meaning                                                                                                                                                                             |
| ------------------------ | --------------------------------- | ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `SECRET_KEY`             | `apps/api/.env`                   | Required   | Encrypts the passwords saved in the settings, and signs sessions. Keep a copy in your secret store. A new one signs everybody out, and the saved passwords have to be entered again |
| `POSTGRES_PASSWORD`      | `.env`, `apps/api/.env`           | Required   | Password of the database                                                                                                                                                            |
| `RABBITMQ_PASSWORD`      | `.env`, `apps/api/.env`           | Required   | Password of the job queue                                                                                                                                                           |
| `VALKEY_PASSWORD`        | `.env`                            | Required   | Password of the cache, for the API. It also stands in `REDIS_URL` in `apps/api/.env`                                                                                                |
| `VALKEY_LIVE_PASSWORD`   | `.env`                            | Required   | Password of the cache, for the realtime server. It also stands in `REDIS_URL` in `apps/live/.env`                                                                                   |
| `REDIS_URL`              | `apps/api/.env`, `apps/live/.env` | Required   | Address of the cache, with its password in it: `redis://:<password>@plane-redis:6379/` for the API, `redis://live:<password>@plane-redis:6379/` for the realtime server             |
| `AWS_ACCESS_KEY_ID`      | `.env`, `apps/api/.env`           | Required   | Name for the file storage                                                                                                                                                           |
| `AWS_SECRET_ACCESS_KEY`  | `.env`, `apps/api/.env`           | Required   | Key for the file storage                                                                                                                                                            |
| `LIVE_SERVER_SECRET_KEY` | `apps/api/.env`, `apps/live/.env` | Required   | With it the API and the realtime server know each other                                                                                                                             |

## Sign-in and limits

| Setting                      | File            | If not set  | Meaning                                                                                  |
| ---------------------------- | --------------- | ----------- | ---------------------------------------------------------------------------------------- |
| `PZ_INVITATION_DAYS`         | `.env`          | `7`         | Days the link in an invitation works                                                     |
| `PZ_EMERGENCY_HOURS`         | `.env`          | `24`        | Hours an org admin can read an item after opening it with emergency access               |
| `PZ_TOKEN_CALLS_PER_MINUTE`  | `.env`          | `300`       | Calls a program may make in a minute with one access token                               |
| `AUTHENTICATION_RATE_LIMIT`  | `apps/api/.env` | `60/minute` | How often one network address, which a whole office may share, can use the sign-in pages |
| `API_KEY_RATE_LIMIT`         | `apps/api/.env` | `60/minute` | How often a program may use the older API of Plane with one key                          |
| `SESSION_COOKIE_AGE`         | `apps/api/.env` | `604800`    | Seconds until people have to sign in again, seven days if not set                        |
| `SESSION_SAVE_EVERY_REQUEST` | `apps/api/.env` | `0`         | With `1` that time starts again each time somebody uses the app                          |
| `ADMIN_SESSION_COOKIE_AGE`   | `apps/api/.env` | `3600`      | The same for the admin console, in seconds                                               |

## Backups

[Backups and restoring](../backup-and-restore.md) explains them.

| Setting                   | File   | If not set                 | Meaning                                                                                                                                                                                              |
| ------------------------- | ------ | -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `PZ_BACKUP_TARGET`        | `.env` | Empty                      | Where the daily backup is copied to: an `s3://` address or the folder of a mounted network share. Set it before launch: while it is empty, backups stay on this server only                          |
| `PZ_BACKUP_KEY`           | `.env` | Empty                      | Encrypts the copy off this server. Keep it in your secret store, because nobody can read that copy without it. While it is empty, whoever can open the bucket or the share can read everything in it |
| `PZ_BACKUP_S3_ENDPOINT`   | `.env` | `https://s3.amazonaws.com` | For an `s3://` address: the address of the store                                                                                                                                                     |
| `PZ_BACKUP_S3_ACCESS_KEY` | `.env` | Empty                      | For an `s3://` address: the name of a key that may list, read and write there                                                                                                                        |
| `PZ_BACKUP_S3_SECRET_KEY` | `.env` | Empty                      | For an `s3://` address: the key itself                                                                                                                                                               |
| `PZ_BACKUP_MOUNT`         | `.env` | `/mnt/projectzero-backup`  | Where the network share is mounted on this server                                                                                                                                                    |
| `PZ_BACKUP_HOUR`          | `.env` | `2`                        | Hour of the daily backup, from 0 to 23, in UTC                                                                                                                                                       |
| `PZ_BACKUP_KEEP_DAYS`     | `.env` | `14`                       | Days a backup stays on this server. Nothing is ever removed at `PZ_BACKUP_TARGET`                                                                                                                    |

## Updates

[Updates](updates.md) explains them.

| Setting                    | File   | If not set                              | Meaning                                                                                                                                              |
| -------------------------- | ------ | --------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `PZ_UPDATER`               | `.env` | `0`                                     | `1` lets admins start an update in the app. Change it with `projectzero updater on` and `off`, which also write `COMPOSE_PROFILES`                   |
| `PZ_RELEASES_URL`          | `.env` | `the releases of ProjectZero at GitHub` | Where the server asks for a newer version, when an admin wants it to                                                                                 |
| `PZ_RELEASES_TOKEN`        | `.env` | Empty                                   | Only for releases that are private: a token that may read them and their images                                                                      |
| `PZ_IMAGES`                | `.env` | `ghcr.io/anmarhani`                     | Another registry that has a copy of the images. Each one must still have the checksum of the release                                                 |
| `PZ_UPDATE_DRAIN_SECONDS`  | `.env` | `120`                                   | How long an update waits for jobs that are still in the queue                                                                                        |
| `PZ_UPDATE_HEALTH_SECONDS` | `.env` | `300`                                   | How long a new version may take to answer before the server goes back to the old one                                                                 |
| `PZ_HOME`                  | `.env` | `/opt/projectzero`                      | The folder of the server. The updater needs it. Change it when you move the folder                                                                   |
| `COMPOSE_FILE`             | `.env` | Empty                                   | Which files Docker Compose reads. An update writes the folder of the new version into it. You can add a file with changes of your own, after a colon |
| `COMPOSE_PROFILES`         | `.env` | Empty                                   | `updater` while the updater is on                                                                                                                    |
| `COMPOSE_PROJECT_NAME`     | `.env` | `projectzero`                           | Another name for the containers and volumes, for a second server on the same computer. Never change it later: the data belongs to the name           |

## How long things are kept

| Setting                           | File            | If not set | Meaning                                                     |
| --------------------------------- | --------------- | ---------- | ----------------------------------------------------------- |
| `HARD_DELETE_AFTER_DAYS`          | `apps/api/.env` | `60`       | Days until something deleted is gone for good               |
| `UNUPLOADED_ASSET_DELETE_DAYS`    | `apps/api/.env` | `7`        | Days until the trace of an upload that broke off is removed |
| `API_ACTIVITY_LOG_RETENTION_DAYS` | `apps/api/.env` | `14`       | Days the log of calls to the older API is kept              |
| `WEBHOOK_LOG_RETENTION_DAYS`      | `apps/api/.env` | `14`       | Days the log of webhooks is kept                            |
| `EMAIL_LOG_RETENTION_DAYS`        | `apps/api/.env` | `7`        | Days the log of emails is kept                              |

## What the server may reach

| Setting                      | File            | If not set | Meaning                                                                                                                                  |
| ---------------------------- | --------------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `WEBHOOK_ALLOWED_IPS`        | `apps/api/.env` | Empty      | Addresses in your own network that webhooks may call, separated by commas, such as `10.0.0.0/8`. Without it they reach only the internet |
| `WEBHOOK_ALLOWED_HOSTS`      | `apps/api/.env` | Empty      | The same with names, such as `api.office.lan`                                                                                            |
| `WEBHOOK_DISALLOWED_DOMAINS` | `apps/api/.env` | Empty      | Names that webhooks may never call, separated by commas                                                                                  |
| `PZ_OUTBOUND_PROXY`          | `apps/api/.env` | Empty      | The address of a proxy that the calls to Calendly and the look for a newer version go through                                            |

## Uploaded files

The files are kept on this server. `AWS_S3_ENDPOINT_URL` can name another store that works like Amazon S3, but the daily backup saves only the one on this server. Then you have to take care of the files yourself.

| Setting                 | File                    | If not set | Meaning                                                                             |
| ----------------------- | ----------------------- | ---------- | ----------------------------------------------------------------------------------- |
| `FILE_SIZE_LIMIT`       | `.env`, `apps/api/.env` | `5242880`  | The largest file somebody can upload, in bytes, 5 MB if not set                     |
| `AWS_S3_BUCKET_NAME`    | `.env`, `apps/api/.env` | Required   | The bucket that holds the files. Do not change it once there are files              |
| `USE_MINIO`             | `apps/api/.env`         | `0`        | `1` for the store on this server, `0` for another one. `prepare.sh` writes `1`      |
| `AWS_S3_ENDPOINT_URL`   | `apps/api/.env`         | Empty      | Address of the store, `http://plane-minio:9000` for the one on this server          |
| `AWS_REGION`            | `apps/api/.env`         | Empty      | Region of another store                                                             |
| `MINIO_ENDPOINT_SSL`    | `apps/api/.env`         | `0`        | `1` when people reach the files over HTTPS although `WEB_URL` starts with `http://` |
| `SIGNED_URL_EXPIRATION` | `apps/api/.env`         | `3600`     | Seconds a link to a file works                                                      |

## Speed and memory

The memory limits are there for a service that runs wild. `prepare.sh` works them out from the memory of the server. [Memory](install.md#memory) says more.

| Setting                 | File             | If not set | Meaning                                                                  |
| ----------------------- | ---------------- | ---------- | ------------------------------------------------------------------------ |
| `GUNICORN_WORKERS`      | `.env`           | `2`        | Processes of the API. Start with the number of processors                |
| `PZ_MEMORY_DB`          | `.env`           | `4g`       | The most memory for the database, such as `16g` or `1500m`               |
| `PZ_MEMORY_API`         | `.env`           | `3g`       | The same for the API                                                     |
| `PZ_MEMORY_WORKER`      | `.env`           | `3g`       | The same for background jobs. Give it at least 200 MB for each processor |
| `PZ_MEMORY_REDIS`       | `.env`           | `2g`       | The same for the cache                                                   |
| `PZ_MEMORY_LIVE`        | `.env`           | `2g`       | The same for the realtime server                                         |
| `PZ_MEMORY_MINIO`       | `.env`           | `2g`       | The same for the file storage                                            |
| `PZ_MEMORY_BACKUP`      | `.env`           | `2g`       | The same for the backup                                                  |
| `PZ_MEMORY_MQ`          | `.env`           | `1g`       | The same for the job queue                                               |
| `PZ_MEMORY_PROXY`       | `.env`           | `1g`       | The same for the proxy                                                   |
| `PZ_MEMORY_BEAT`        | `.env`           | `1g`       | The same for the timetable                                               |
| `PZ_MEMORY_WEB`         | `.env`           | `512m`     | The same for the pages of the app                                        |
| `PZ_MEMORY_ADMIN`       | `.env`           | `512m`     | The same for the pages of the admin console                              |
| `COMPRESSION_LEVEL`     | `apps/live/.env` | `6`        | How hard the realtime server packs its answers, from 0 to 9              |
| `COMPRESSION_THRESHOLD` | `apps/live/.env` | `5000`     | From how many bytes on it packs them                                     |

## Settings that also have a page in the app

Change these in the app, on the page that is named. The variables count once, when the server starts for the first time, and from then on the page decides. What has no page keeps the value of that first start. With `SKIP_ENV_VAR=0` it is the other way round: the file always decides, and the page shows the fields locked.

| Setting                   | File            | If not set           | Page          | Meaning                                                                         |
| ------------------------- | --------------- | -------------------- | ------------- | ------------------------------------------------------------------------------- |
| `SKIP_ENV_VAR`            | `apps/api/.env` | `1`                  |               | `0` lets the variables below decide for good, and locks their fields in the app |
| `EMAIL_HOST`              | `apps/api/.env` | Empty                | Email         | The email server                                                                |
| `EMAIL_PORT`              | `apps/api/.env` | `587`                | Email         | Its port                                                                        |
| `EMAIL_HOST_USER`         | `apps/api/.env` | Empty                | Email         | The name to sign in there                                                       |
| `EMAIL_HOST_PASSWORD`     | `apps/api/.env` | Empty                | Email         | The password for it                                                             |
| `EMAIL_FROM`              | `apps/api/.env` | Empty                | Email         | The address that emails come from                                               |
| `EMAIL_USE_TLS`           | `apps/api/.env` | `1`                  | Email         | `1` for STARTTLS, which is usual on port 587                                    |
| `EMAIL_USE_SSL`           | `apps/api/.env` | `0`                  | Email         | `1` for TLS from the start, which is usual on port 465                          |
| `ENABLE_EMAIL_PASSWORD`   | `apps/api/.env` | `1`                  | Sign-in       | `1` lets people sign in with a password                                         |
| `ENABLE_MAGIC_LINK_LOGIN` | `apps/api/.env` | `0`                  | Sign-in       | `1` lets people sign in with a code by email                                    |
| `ENABLE_SIGNUP`           | `apps/api/.env` | `1`                  | None          | `0` lets in only people who were invited                                        |
| `IS_GOOGLE_ENABLED`       | `apps/api/.env` | `0`                  | Sign-in       | `1` for sign-in with Google                                                     |
| `GOOGLE_CLIENT_ID`        | `apps/api/.env` | Empty                | Sign-in       | The client ID from Google                                                       |
| `GOOGLE_CLIENT_SECRET`    | `apps/api/.env` | Empty                | Sign-in       | The key that belongs to it                                                      |
| `ENABLE_GOOGLE_SYNC`      | `apps/api/.env` | `0`                  | Admin console | `1` takes over name and picture from Google at each sign-in                     |
| `IS_GITHUB_ENABLED`       | `apps/api/.env` | `0`                  | None          | `1` for sign-in with GitHub                                                     |
| `GITHUB_CLIENT_ID`        | `apps/api/.env` | Empty                | None          | The client ID from GitHub                                                       |
| `GITHUB_CLIENT_SECRET`    | `apps/api/.env` | Empty                | None          | The key that belongs to it                                                      |
| `GITHUB_ORGANIZATION_ID`  | `apps/api/.env` | Empty                | None          | Lets in only members of this organization at GitHub                             |
| `ENABLE_GITHUB_SYNC`      | `apps/api/.env` | `0`                  | None          | `1` takes over name and picture from GitHub at each sign-in                     |
| `IS_GITLAB_ENABLED`       | `apps/api/.env` | `0`                  | None          | `1` for sign-in with GitLab                                                     |
| `GITLAB_HOST`             | `apps/api/.env` | `https://gitlab.com` | None          | The address of your GitLab                                                      |
| `GITLAB_CLIENT_ID`        | `apps/api/.env` | Empty                | None          | The client ID from GitLab                                                       |
| `GITLAB_CLIENT_SECRET`    | `apps/api/.env` | Empty                | None          | The key that belongs to it                                                      |
| `ENABLE_GITLAB_SYNC`      | `apps/api/.env` | `0`                  | None          | `1` takes over name and picture from GitLab at each sign-in                     |
| `IS_GITEA_ENABLED`        | `apps/api/.env` | `0`                  | None          | `1` for sign-in with Gitea                                                      |
| `GITEA_HOST`              | `apps/api/.env` | Empty                | None          | The address of your Gitea                                                       |
| `GITEA_CLIENT_ID`         | `apps/api/.env` | Empty                | None          | The client ID from Gitea                                                        |
| `GITEA_CLIENT_SECRET`     | `apps/api/.env` | Empty                | None          | The key that belongs to it                                                      |
| `ENABLE_GITEA_SYNC`       | `apps/api/.env` | `0`                  | None          | `1` takes over name and picture from Gitea at each sign-in                      |
| `UNSPLASH_ACCESS_KEY`     | `apps/api/.env` | Empty                | None          | A key for pictures from Unsplash                                                |

## Leave these as they are

The app or the Docker Compose files read them too, but there is no reason to change them on a server.

| Variable                         | Why                                                                          |
| -------------------------------- | ---------------------------------------------------------------------------- |
| `ADMIN_BASE_PATH`                | Everything answers at `WEB_URL`, so the parts need no address of their own   |
| `ADMIN_BASE_URL`                 | Everything answers at `WEB_URL`, so the parts need no address of their own   |
| `ALLOWED_HOSTS`                  | The proxy already answers only for its own address                           |
| `AMQP_URL`                       | `prepare.sh` writes what fits the services on this server                    |
| `ANALYTICS_BASE_API`             | ProjectZero has no use for it                                                |
| `ANALYTICS_SECRET_KEY`           | ProjectZero has no use for it                                                |
| `API_BASE_URL`                   | How the API and the realtime server find each other                          |
| `APP_BASE_PATH`                  | Everything answers at `WEB_URL`, so the parts need no address of their own   |
| `APP_BASE_URL`                   | Everything answers at `WEB_URL`, so the parts need no address of their own   |
| `APP_VERSION`                    | Written by the release itself                                                |
| `CERT_ACME_DNS`                  | ProjectZero has no use for it                                                |
| `COOKIE_DOMAIN`                  | Nothing is gained by another name, and everybody would have to sign in again |
| `DATABASE_READ_REPLICA_URL`      | For a second database that only reads. This server has one                   |
| `DATABASE_URL`                   | `prepare.sh` writes what fits the services on this server                    |
| `DEBUG`                          | Shows visitors what goes on inside. Only for developers                      |
| `DISABLE_WORKSPACE_CREATION`     | ProjectZero has no use for it                                                |
| `DJANGO_SETTINGS_MODULE`         | The Docker Compose file sets it                                              |
| `DOCKERIZED`                     | ProjectZero has no use for it                                                |
| `EMAIL_BACKEND`                  | ProjectZero has no use for it                                                |
| `ENABLE_DRF_SPECTACULAR`         | Shows visitors what goes on inside. Only for developers                      |
| `ENABLE_READ_REPLICA`            | For a second database that only reads. This server has one                   |
| `ENABLE_SMTP`                    | ProjectZero has no use for it                                                |
| `GITHUB_ACCESS_TOKEN`            | ProjectZero has no use for it                                                |
| `GITHUB_APP_NAME`                | ProjectZero has no use for it                                                |
| `GPT_ENGINE`                     | ProjectZero has no use for it                                                |
| `HOSTNAME`                       | How the API and the realtime server find each other                          |
| `IS_TEST`                        | For the tests of the developers                                              |
| `LIVE_BASE_PATH`                 | Everything answers at `WEB_URL`, so the parts need no address of their own   |
| `LIVE_BASE_URL`                  | How the API and the realtime server find each other                          |
| `LLM_API_KEY`                    | The page about AI in the app decides                                         |
| `LLM_MODEL`                      | The page about AI in the app decides                                         |
| `LLM_PROVIDER`                   | ProjectZero has no use for it                                                |
| `MINIO_ENDPOINT_URL`             | An older name of `AWS_S3_ENDPOINT_URL`                                       |
| `NUM_PROXIES`                    | ProjectZero reads `TRUSTED_PROXIES` instead                                  |
| `OPENAI_API_BASE`                | ProjectZero has no use for it                                                |
| `OPENAI_API_KEY`                 | ProjectZero has no use for it                                                |
| `PGDATA`                         | `prepare.sh` writes what fits the services on this server                    |
| `PORT`                           | How the API and the realtime server find each other                          |
| `POSTGRES_DB`                    | `prepare.sh` writes what fits the services on this server                    |
| `POSTGRES_HOST`                  | `prepare.sh` writes what fits the services on this server                    |
| `POSTGRES_PORT`                  | `prepare.sh` writes what fits the services on this server                    |
| `POSTGRES_READ_REPLICA_DB`       | For a second database that only reads. This server has one                   |
| `POSTGRES_READ_REPLICA_HOST`     | For a second database that only reads. This server has one                   |
| `POSTGRES_READ_REPLICA_PASSWORD` | For a second database that only reads. This server has one                   |
| `POSTGRES_READ_REPLICA_PORT`     | For a second database that only reads. This server has one                   |
| `POSTGRES_READ_REPLICA_USER`     | For a second database that only reads. This server has one                   |
| `POSTGRES_USER`                  | `prepare.sh` writes what fits the services on this server                    |
| `PYTEST_XDIST_WORKER`            | For the tests of the developers                                              |
| `PZ_BACKUP_ENCRYPTED`            | The Docker Compose file sets it                                              |
| `PZ_E2E`                         | For the tests of the developers                                              |
| `PZ_IMAGE_API`                   | For the tests of the developers                                              |
| `PZ_IMAGE_BACKUP`                | For the tests of the developers                                              |
| `PZ_SYNTHETIC_LOAD`              | For the tests of the developers                                              |
| `RABBITMQ_HOST`                  | `prepare.sh` writes what fits the services on this server                    |
| `RABBITMQ_PORT`                  | `prepare.sh` writes what fits the services on this server                    |
| `RABBITMQ_USER`                  | `prepare.sh` writes what fits the services on this server                    |
| `RABBITMQ_VHOST`                 | `prepare.sh` writes what fits the services on this server                    |
| `REDIS_HOST`                     | `prepare.sh` writes what fits the services on this server                    |
| `REDIS_PORT`                     | `prepare.sh` writes what fits the services on this server                    |
| `REDIS_SSL_CA_CERTS`             | For a cache outside this server, reached with TLS                            |
| `REDIS_SSL_CERT_REQS`            | For a cache outside this server, reached with TLS                            |
| `SESSION_COOKIE_NAME`            | Nothing is gained by another name, and everybody would have to sign in again |
| `SITE_ADDRESS`                   | The Docker Compose file sets it                                              |
| `SLACK_CLIENT_ID`                | ProjectZero has no use for it                                                |
| `SPACE_BASE_PATH`                | Everything answers at `WEB_URL`, so the parts need no address of their own   |
| `SPACE_BASE_URL`                 | Everything answers at `WEB_URL`, so the parts need no address of their own   |
| `WEB_BASE_URL`                   | Everything answers at `WEB_URL`, so the parts need no address of their own   |
