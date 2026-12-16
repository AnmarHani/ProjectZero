---
name: fr-01-branding
description: "Branding controlled by admins"
project: ClickUp
type: spec
status: validated
priority: must
requires: []
---

# FR-01: Branding controlled by admins

**Story:** As an org admin, I want the tool to carry our name and look, so that employees recognize it as ours.

## Acceptance criteria

- **FR-01.1** The system shall let org admins set the product name, light and dark logos, favicon, main colour and support contact on one page.
- **FR-01.2** WHEN branding is saved, the system shall use it on sign-in, navigation, browser tab, emails and PDFs without a restart.
- **FR-01.3** The system shall show a preview before saving.
- **FR-01.4** IF a chosen colour makes text hard to read, THEN the system shall warn the admin and suggest the nearest readable shade.
- **FR-01.5** The About page shall show the licence and a link to the source code, and branding shall not remove them.
- **FR-01.6** The system shall not show Plane's own promotions: "Star us on GitHub", upgrade and paid-plan offers, "What's new", and links to Plane's website, sales, forum or social accounts. FR-01.5 is the only exception.
- **FR-01.7** The system shall let org admins set or hide the links in the help menu and the shortcuts on the home page.
- **FR-01.8** IF a Plane update brings a new promotion or outside link, THEN an automated check shall fail before that update is released.

## Edge cases

- No logo uploaded: the product name is shown as text.
- Uploaded SVG files are cleaned of scripts, or refused.
