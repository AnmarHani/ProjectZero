# Security

## Report a problem

Found a way to see, change or stop something you should not be able to? Tell us privately, not in an issue that everybody can read:

1. Open the [Security tab](https://github.com/AnmarHani/ProjectZero/security) of this repository.
2. Choose **Report a vulnerability**.
3. Write which version you used (the commit), what you did, and what happened. A short list of steps helps most.

You get an answer within a week. Once it is repaired, the notes of the change say what was wrong and thank you by name, if you like.

Try it only on a server of your own, never on somebody else's, and never with the data of real people.

## Which version gets repairs

The newest state of `main`. There are no repairs for older ones, so update your server to get them. [Make a backup](docs/backup-and-restore.md#make-a-backup-now) first.

ProjectZero builds on Plane. If the problem is in Plane as well, [tell its makers](https://github.com/makeplane/plane/security) too.

## What you do as the owner of a server

- Set it up with [`prepare.sh`](deployments/projectzero/README.md#before-the-first-start). It writes fresh passwords and keys. The server refuses to start with those of the example files.
- Put a load balancer with HTTPS in front, and let nobody else reach the port.
- Keep the `.env` files in a secret store, away from the backups.
- Update when this page or the notes of a change say so. Every push and every Monday, GitHub checks for secrets that were committed by mistake and for libraries with known faults.
- Under **API and service accounts** in the settings, revoke the access tokens that nobody has used for 90 days, and set a longest lifetime for all of them.
- Look through the audit log in the settings from time to time. It shows who changed roles and access, and who opened something with emergency access.

## What ProjectZero sends out

Nothing by itself: no statistics, no error reports, no search for updates. It reaches only the places an admin has set up, such as the email relay, the AI server or a connected calendar.
