# The files that run a server

To set up a server, read [Install ProjectZero on a server](../../docs/self-hosting/install.md). It also explains the passwords that the server asks you to change. More for whoever runs one:

- [HTTPS and your domain](../../docs/self-hosting/https-and-domain.md)
- [Updates](../../docs/self-hosting/updates.md)
- [All settings](../../docs/self-hosting/configuration.md)
- [Backups and restoring](../../docs/backup-and-restore.md)

This folder builds on the `docker-compose.yml` in the root of the repository, so do not copy services out of that file.

| What                 | What it is for                                                                                                                                            |
| -------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `prepare.sh`         | Writes the settings files of a new server                                                                                                                 |
| `projectzero`, `lib` | The command that installs, updates, saves and checks a server                                                                                             |
| `docker-compose.yml` | The services of a server                                                                                                                                  |
| `https`              | The proxy for each value of `PZ_TLS`                                                                                                                      |
| `updater`            | The service that installs an update when an admin asks for it in the app. It has the rights of root, so read the top of `updater.sh` before you change it |
| `backup`             | The daily backup, the restore, and `test.sh`, which tries both on a small server of its own                                                               |
| `settings.json`      | The catalogue of all settings. `scripts/projectzero/make_settings.py` makes the page about them, and finds what is missing in it                          |
| `release`            | Makes the files of a release. [How to release](../../docs/development/releases.md)                                                                        |
| `test`               | Tries installing, updating, going back and HTTPS on small servers of their own                                                                            |
| `test-api.sh`        | Runs the tests of the API                                                                                                                                 |
| `compose.load.yaml`  | For the [load test](../../docs/development/load-test.md)                                                                                                  |

After a change here, run the test of that part. They need the images of the app, built with `docker compose --profile updater build`.
