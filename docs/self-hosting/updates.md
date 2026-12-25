# Updates

A version is written as 1.2.3. The last number grows with repairs, the middle one with new features, and the first one when something changes that you have to read about first. [CHANGELOG.md](../../CHANGELOG.md) tells what is new.

## Look for a newer version

```sh
./projectzero check
```

In the app, an admin finds the same under **Settings**, **Server**: a button to check now, and a switch to do it every day. The switch is off at first, because the app calls nobody by itself. The question goes to the releases of ProjectZero at GitHub, and says nothing about your server. `PZ_RELEASES_URL` names another place.

## Update

```sh
./projectzero update
```

It installs the newest version, `./projectzero update 1.2.3` that one. The app is closed for a few minutes, so choose an hour when few people work. This happens:

1. **Check.** Is the version newer, can this server go to it directly, does the file have the checksum of the release, and is there enough room on the disk?
2. **Get the images.** The app keeps running. Each image must have the checksum that the release names.
3. **Close the app** and wait until the jobs in the queue are done, two minutes at most. What is left goes on afterwards.
4. **Back up** the database and the files, and read the backup once to be sure that it is whole.
5. **Change the database** for the new version.
6. **Start** the new version and look whether every part of it answers.

If something goes wrong up to step 4, the old version simply goes on. If something goes wrong after it, the server starts the old version again and restores the backup from step 4. In both cases nobody's work is lost, and the command says what happened. The details are in `state/update.log`.

You can close the terminal while it works.

Some versions cannot be skipped. If the new version is too far away, the command names the one to install first.

The backup from step 4 stays on this server. The next daily backup is copied to your other place as always.

## Go back

```sh
./projectzero rollback
```

It goes back to the version before the last update. If the new version had changed the database, the backup from before the update is put back, so what people did since then is gone from the app. The command says so and asks first. The newer database is not deleted. It stays beside the other one, and `./projectzero status` shows its name. [Go back to an earlier backup](../backup-and-restore.md#go-back-to-an-earlier-backup-on-the-same-server) shows how to delete it.

## When an update was broken off

If the server lost its power in the middle of an update, the app can stay closed. `./projectzero status` says at which step it stopped. Then:

```sh
./projectzero rollback
```

starts the old version, with the backup if the database was being changed. After that you can try the update again. With the updater switched on, this happens by itself when the server is back.

## Update with a button in the app

```sh
./projectzero updater on
```

Admins can then start an update under **Settings**, **Server**, and see how it goes. It is off at first, because the small service that does it has the rights of Docker on this server, and those are the rights of root. That is why the app itself has none of them. All it can do is leave a note that says "install this version" or "make a backup". The service reads nothing else, and installs only a newer version that is really among the releases and has the right checksum.

`./projectzero updater off` takes the service away again. Without it, the page shows the command to run on the server.

## A server without the internet

1. On a computer with the internet and Docker, unpack a release and let it write everything into one file. With an ARM processor on the server, put `DOCKER_DEFAULT_PLATFORM=linux/arm64` in front of the command, and `linux/amd64` for the other way round.

   ```sh
   projectzero-1.2.3/projectzero pack 1.2.3 projectzero-1.2.3-offline.tar
   ```

2. Bring the file to the server and install it there:

   ```sh
   ./projectzero update --from projectzero-1.2.3-offline.tar
   ```

A new server is installed from such a file as well: `projectzero-1.2.3/projectzero install --from projectzero-1.2.3-offline.tar`.

## Make sure where a release comes from

The checksum shows that a file arrived whole. That GitHub made it from this source code, and nobody else, is what its [program](https://cli.github.com) can check:

```sh
gh attestation verify projectzero-1.2.3.tar.gz --repo AnmarHani/ProjectZero
gh attestation verify oci://ghcr.io/anmarhani/projectzero-api:1.2.3 --repo AnmarHani/ProjectZero
```

## A server that runs from the source code

`./projectzero update` works there too. It puts the release beside the source code and lets the server run from it from then on, with the same settings and data. `./projectzero rollback` goes back to what you had built.

To keep building it yourself, make a backup, get the new source code, and build and start it. The service `migrator` changes the database at each start:

```sh
./projectzero backup
git pull
docker compose build
docker compose up -d
```

This way nothing goes back by itself when something is wrong.

- If your `.env` is older than `prepare.sh`, add `COMPOSE_FILE=deployments/projectzero/docker-compose.yml` to it.
- If your `.env` has no `VALKEY_PASSWORD`, make up two passwords of letters and digits before you update, and write each of them in two places:
  - `VALKEY_PASSWORD` in `.env`, and `REDIS_URL="redis://:<password>@plane-redis:6379/"` in `apps/api/.env`
  - `VALKEY_LIVE_PASSWORD` in `.env`, and `REDIS_URL="redis://live:<password>@plane-redis:6379/"` in `apps/live/.env`

### From a version before 1.0.0: RabbitMQ 4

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
