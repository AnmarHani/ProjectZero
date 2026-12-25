# Working on ProjectZero

ProjectZero builds on Plane Community Edition. Our own code stands beside it, so that new versions of Plane can be taken over.

| Folder                    | What is in it                                                    |
| ------------------------- | ---------------------------------------------------------------- |
| `apps/api/projectzero`    | Our server code (Django). Its tables start with `pz_`            |
| `apps/web/projectzero`    | Our screens (React), with their texts in `i18n/en` and `i18n/ar` |
| `apps/live`               | Editing docs together, and drawing PDF files                     |
| `apps/admin`              | The admin console                                                |
| `deployments/projectzero` | How it runs on a server                                          |
| `scripts/projectzero`     | Checks that run with every change                                |

A change in one of Plane's own files is marked with `PROJECTZERO-PATCH` and listed in [PATCHES.md](../../scripts/projectzero/PATCHES.md).

## Test a change

```sh
deployments/projectzero/test-api.sh ours                        # our server tests, in Docker
pnpm --filter web run check:types                           # types of the web app
python3 scripts/projectzero/check_patches.py                    # changes in Plane's files are listed
python3 scripts/projectzero/make_guides.py                      # guides after a change in a help article
python3 scripts/projectzero/make_settings.py                    # page about the settings of a server
```

The same checks run on GitHub for every change. The [browser tests](../../packages/projectzero-e2e/README.md) start a small installation of their own.

## The made-up company

`python manage.py pz_sample_organization --language en --password <password>` fills an empty installation with the eight weeks of work of a coffee company. The pictures and clips in the README, the guides and Help are taken there, see [pictures](../../packages/projectzero-e2e/pictures/README.md).

## More

- [Linting and formatting](linting.md)
- [Background workers on a small computer](local-workers.md)
- [Load test](load-test.md)
- [How to release a version](releases.md)
