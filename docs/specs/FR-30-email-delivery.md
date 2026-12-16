---
name: fr-30-email-delivery
description: "Email delivery through an SMTP relay"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-02]
---

# FR-30: Email delivery through an SMTP relay

**Story:** As an org admin, I want to set our SMTP relay in the admin page, so that I can change it without touching the server.

## Acceptance criteria

- **FR-30.1** The system shall let org admins set the relay's server, port, security (TLS, SSL or none), optional username and password, and the sender's name and address.
- **FR-30.2** WHEN the settings are saved, the system shall use them without a restart.
- **FR-30.3** The system shall send a test email on request and show the relay's reply in plain words if it fails.
- **FR-30.4** The system shall store the password encrypted and shall never show it again or send it back to a browser.
- **FR-30.5** The system shall list recent emails that could not be delivered and let org admins retry them.

## Edge cases

- A relay that needs no login: username and password stay empty.
- No relay is set up yet: invitation links can be copied and sent by hand.
- Changing the server's secret key makes the stored password unreadable; the admin is told to enter it again.
