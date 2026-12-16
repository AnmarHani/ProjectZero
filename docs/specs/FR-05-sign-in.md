---
name: fr-05-sign-in
description: "Sign-in, one account per person"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-02]
---

# FR-05: Sign-in, one account per person

**Story:** As an employee, I want to sign in with my work account, so that I need no extra password and always reach the same account.

## Acceptance criteria

- **FR-05.1** The system shall support Google sign-in in M1, and OpenID Connect and SAML 2.0 in M7.
- **FR-05.2** WHERE a Google Workspace domain is set, the system shall check the domain Google reports and refuse every other account.
- **FR-05.3** WHEN a person signs in with any method, the system shall match the provider's permanent user ID first, and otherwise a verified email on a domain approved for that provider.
- **FR-05.4** IF an email is unverified or its domain is not approved for that provider, THEN the system shall refuse to link it to an account.
- **FR-05.5** Open sign-up shall be off; only invited people can enter.
- **FR-05.6** The system shall let org admins turn each method on or off and test it before turning it on.
- **FR-05.7** The system shall keep one emergency admin sign-in that works when single sign-on is down, protected by a second factor.

## Edge cases

- A person's email changes at the provider: the permanent user ID still finds the account.
- An address is reused for a new employee: the old account is not opened, and an org admin is told.
- The last working sign-in method cannot be turned off.
