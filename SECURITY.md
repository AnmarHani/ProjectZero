# Security

> [!IMPORTANT]
> **Use this software with your own caution, and review it first.** ProjectZero is developed with AI tools and extends [Plane](https://github.com/makeplane/plane), which other people make. It comes without any warranty.
>
> Before you host it or use it at work, check for yourself that it meets the policies, security requirements and laws that apply to your organization.

## Report a problem

Found a way to see, change or stop something you should not be able to? Tell us privately, not in an issue that everybody can read:

1. Open the [Security tab](https://github.com/AnmarHani/ProjectZero/security) of this repository.
2. Choose **Report a vulnerability**.
3. Write which version you used, what you did, and what happened. A short list of steps helps most.

We will try to fix it. There is no promise of an answer, a repair or a date, and no liability, as sections 15 and 16 of the [license](LICENSE.txt) say.

Try it only on a server of your own, never on somebody else's, and never with the data of real people.

## Which version gets repairs

The newest [release](https://github.com/AnmarHani/ProjectZero/releases), and the state of `main`. There are no repairs for older versions, so [update your server](docs/self-hosting/updates.md) to get them.

ProjectZero builds on Plane. If the problem is in Plane as well, [tell its makers](https://github.com/makeplane/plane/security) too.

## What you do as the owner of a server

- [Install it](docs/self-hosting/install.md) with the commands that are there for it. They write fresh passwords and keys. The server refuses to start with those of the example files.
- Use [HTTPS](docs/self-hosting/https-and-domain.md). With a load balancer in front, let nobody else reach the port of the app.
- Keep the `.env` files in a secret store, away from the backups.
- Update when there is a new version. Under **Server** in the settings an admin can let the app look for one every day. Every push and every Monday, GitHub checks for secrets that were committed by mistake and for libraries with known faults.
- Under **API and service accounts** in the settings, revoke the access tokens that nobody has used for 90 days, and set a longest lifetime for all of them.
- Look through the audit log in the settings from time to time. It shows who changed roles and access, and who opened something with emergency access.

## The service that installs updates

It is off until the owner of the server switches it on, because it can use Docker, and whoever can do that is root on the server. The app has no such right, and cannot reach the service over the network. It can only leave a note with one of two wishes, a backup or a version by its number. The service installs only a version that is newer than the running one, is among the releases, and has the checksums of that release. So somebody who has broken into the app cannot make it run anything else, also no older version with a known fault.

## What ProjectZero sends out

Nothing by itself: no statistics and no error reports. It looks for a newer version only when an admin presses the button for it or switches the daily check on. Then it asks the releases of this repository at GitHub, or another place that you name, and says nothing about your server. Apart from that it reaches only the places an admin has set up, such as the email relay, the AI server or a connected calendar. With `PZ_TLS=auto` the proxy asks Let's Encrypt for a certificate.
