---
title: Decide what automations may do
words: allow automations, scripts, javascript, web services, email outside, external email, microsoft app, google app, azure, entra, client id, forbid automations
page: /{workspace}/settings/automations
permission: org.settings.manage
---

Open **Settings** and then **Automations**. Three switches count for the whole organization:

- **Work with other services**: steps can call web services, Slack, Teams, Google and Microsoft 365.
- **Email people outside**: steps can write to addresses that belong to nobody here.
- **Run scripts**: steps can run a short piece of JavaScript. This is off at first.

For Google and Microsoft 365, the organization needs an app of its own there. Below the switches, enter its ID and secret, and add the callback address to the app. After that, people sign in with their own accounts.

Steps with AI use the connection that is chosen for them in the **AI** settings.
