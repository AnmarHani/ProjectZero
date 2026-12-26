<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img src="docs/images/logo.svg" alt="ProjectZero" width="320">
  </picture>
</p>

<p align="center"><b>People ask. The right person agrees. It gets done.</b><br>Projects, requests and dashboards for one organization, on your own server. In English and Arabic.</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/screens/dashboard-en-dark.webp">
  <img src="docs/images/screens/dashboard-en-light.webp" alt="A dashboard of a coffee company: what is late, how the projects are doing and what waits for a decision">
</picture>

<table>
  <tr>
    <td width="33%"><img src="docs/images/screens/requests-en-light.webp" alt="The requests of a department"><br><b>Take in requests</b><br>Each department has its own form, and the person who asked sees who has it.</td>
    <td width="33%"><img src="docs/images/screens/decision-en-light.webp" alt="A request that waits for a decision, with its steps"><br><b>Decide in one place</b><br>See what waits for you, since when, and answer with a note.</td>
    <td width="33%"><img src="docs/images/screens/timeline-en-light.webp" alt="The timeline of a project"><br><b>Plan the work</b><br>Lists, boards, calendars, tables and a timeline that moves along.</td>
  </tr>
  <tr>
    <td><img src="docs/images/screens/automation-en-light.webp" alt="An automation on its canvas"><br><b>Let routine run</b><br>Draw what should happen on a canvas, test it, publish it.</td>
    <td><img src="docs/images/screens/form-en-light.webp" alt="A form and its answers"><br><b>Ask everybody</b><br>Forms for your people or the public, with the answers as charts.</td>
    <td><img src="docs/images/screens/report-en-light.webp" alt="A report for a client"><br><b>Show your clients</b><br>A plan or a progress report as a PDF, with both logos on it.</td>
  </tr>
</table>

<table>
  <tr>
    <td width="50%"><img src="docs/images/clips/approve-a-request-en.gif" alt="Somebody opens a request, reads it and approves it"><br><b>From asked to agreed</b></td>
    <td width="50%"><img src="docs/images/clips/automations-en.gif" alt="Somebody chooses an example, and its steps appear on the canvas"><br><b>From an example to an automation</b></td>
  </tr>
</table>

There is more: [all features](https://anmarhani.github.io/ProjectZero/) and [the idea in 14 slides](https://anmarhani.github.io/ProjectZero/presentation/).

## Yours alone

The data stays on your server, and the app sends no usage data to anybody. Private requests stay private, also for admins: emergency access needs a reason, ends by itself, and the department is told. AI is optional, and can run on a server of your own.

## Before you use it

> [!IMPORTANT]
> **Use this software with your own caution, and review it first.** ProjectZero is developed with AI tools and extends [Plane](https://github.com/makeplane/plane), which other people make. It comes without any warranty.
>
> Before you host it or use it at work, check for yourself that it meets the policies, security requirements and laws that apply to your organization. [SECURITY.md](SECURITY.md) says what the owner of a server should do.

## Try it

You need [Docker](https://docs.docker.com/get-docker/) and about 8 GB of memory.

```sh
git clone https://github.com/AnmarHani/ProjectZero.git && cd ProjectZero
deployments/projectzero/prepare.sh
docker compose up -d --build
```

Open http://localhost:8080 and enter the setup code that `docker compose logs api` shows. A guide leads through the rest.

For a real server, no source code is needed: [install a release](docs/self-hosting/install.md) with one command. It asks for your address and can get the certificate for HTTPS by itself. Then read about:

- [HTTPS and your domain](docs/self-hosting/https-and-domain.md)
- [Updates](docs/self-hosting/updates.md), which make a backup first and go back by themselves when something is wrong
- [Backups and restoring](docs/backup-and-restore.md)
- [All settings](docs/self-hosting/configuration.md)

## Guides

[For everyone and for admins](docs/guides/en/README.md), also [in Arabic](docs/guides/ar/README.md). The same texts are in the app under Help. To build a program that works with ProjectZero, read [the API reference](apps/api/projectzero/api/reference/reference.md), or give it to an AI agent. To ask Claude, Cursor or another agent about your work, [connect it](docs/guides/more/ai-agents.md). To change the code, start with [the notes for developers](docs/development/README.md).

## Security

Report a problem with security privately, as [SECURITY.md](SECURITY.md) describes, and not in a public issue.

## License

ProjectZero is free software under the [GNU Affero General Public License v3.0](LICENSE.txt). It is a modified version of [Plane Community Edition](https://github.com/makeplane/plane) 1.5.2, copyright Plane Software, Inc. and contributors, changed since December 2026. If you run a modified version for other people, the license asks you to offer them its source code.

The canvas of the automations is drawn with [React Flow](https://github.com/xyflow/xyflow), copyright webkid GmbH, under the MIT License. The public pages use [IBM Plex](https://github.com/IBM/plex), copyright IBM Corp., under the SIL Open Font License.
