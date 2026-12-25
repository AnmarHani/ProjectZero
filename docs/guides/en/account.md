# Your account and teams

## Change the display language

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/language-en-dark.webp">
  <img src="../../../apps/web/public/help/language-en-light.webp" alt="Change the display language">
</picture>

1. Open your profile menu and choose **Preferences**, then **Language**.
2. Choose **English** or **العربية**. Your choice changes the menus and labels you see.

## Change the theme

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/theme-en-dark.webp">
  <img src="../../../apps/web/public/help/theme-en-light.webp" alt="Change the theme">
</picture>

1. Open your profile menu and choose **Preferences**, then **Theme**.
2. Choose the light or dark theme. Choose the system theme to use your device's appearance.

## Choose which emails you get

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/notices-en-dark.webp">
  <img src="../../../apps/web/public/help/notices-en-light.webp" alt="Choose which emails you get">
</picture>

You choose what the app tells you, and whether it also comes by email.

1. Open your profile menu and choose **Settings**, then **Notifications**.
2. Switch off **Email** for what you do not want in your mailbox. It still arrives in your **Inbox** here.
3. Switch off **In the app** for what you do not want to hear about at all.

Some lines cannot be switched off. Your organization requires them, or something waits for your decision.

## Find keyboard shortcuts

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/keyboard-shortcuts-en-dark.webp">
  <img src="../../../apps/web/public/help/keyboard-shortcuts-en-light.webp" alt="Find keyboard shortcuts">
</picture>

1. Open **Help** with the question mark at the top and choose **Keyboard shortcuts** to see the available keys.
2. To open the assistant, press O, then A, when your cursor is outside a text field.

## Ask to join a team

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/ask-to-join-a-team-en-dark.webp">
  <img src="../../../apps/web/public/help/ask-to-join-a-team-en-light.webp" alt="Ask to join a team">
</picture>

1. Open **Teams** from your profile menu.
2. Find the team under **Teams you can ask to join** and choose **Ask to join**. If you received an invite link, open it and sign in with an eligible organization email instead.
3. A team lead handles your request. You can check its status under **Waiting for a lead**.

## Review requests to join a team

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/review-team-join-requests-en-dark.webp">
  <img src="../../../apps/web/public/help/review-team-join-requests-en-light.webp" alt="Review requests to join a team">
</picture>

1. Open the team under **Teams**. If you manage membership, turn on **People may ask to join** to let people find it in their teams directory.
2. Under **Asked to join**, choose **Approve** or **Decline** for each person. Approving someone without an account sends them an invitation to the organization with the team included.

## Create a team invite link

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/invite-link-for-a-team-en-dark.webp">
  <img src="../../../apps/web/public/help/invite-link-for-a-team-en-light.webp" alt="Create a team invite link">
</picture>

1. Open your team under **Teams** and find **Invite link** if you can manage membership.
2. The link works for the email domains shown. Choose **Create a link**, then copy it while it is visible.
3. To replace an existing link, choose **Make a new link**. The old link stops working. Review requests these links bring in under **Asked to join**.

## Connect Calendly and other apps

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/connected-apps-en-dark.webp">
  <img src="../../../apps/web/public/help/connected-apps-en-light.webp" alt="Connect Calendly and other apps">
</picture>

Open your own settings, then **Connected apps**, and choose **Connect** beside Calendly. Enter a personal access token from your Calendly account. Your bookings then show on your **Meetings** page.

The organization's own Calendly account is separate. Whoever may manage it finds it in **Settings**, under **Connected apps**. There, bookings become meetings in the projects they choose.

## Make an access token for a program

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/make-an-access-token-en-dark.webp">
  <img src="../../../apps/web/public/help/make-an-access-token-en-light.webp" alt="Make an access token for a program">
</picture>

With an access token, a script or another app reads and changes what you may read and change.

1. Open your own settings, then **Access tokens**, and choose **New token**.
2. Give it a name, a last day, the places and the areas. Give no more than the program needs, and begin with reading.
3. Copy the secret at once and put it into the program. It is not shown again.

In the menu of the token, **New secret** replaces the secret and **Revoke** ends the token for good. What was set up with it goes on, such as automations. When there is no **New token**, your organization has switched tokens off.

## Connect Claude or another AI agent

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/connect-an-ai-agent-en-dark.webp">
  <img src="../../../apps/web/public/help/connect-an-ai-agent-en-light.webp" alt="Connect Claude or another AI agent">
</picture>

You ask in your own words, and the agent finds, writes and changes work here. It can never do more than you.

1. In the agent, add a connector or an MCP server. Its address is the address of this app and then **/api/mcp**.
2. Sign in on the page that opens, choose what the agent may do, and choose **Allow**. Reading is enough to begin with.
3. An agent that cannot open this page takes the secret of an access token.

**Access tokens** in your own settings shows the connected agents, and ends them. An agent sends what it reads to its own AI provider, so connect only one that your organization agrees with.

## Write a program with the API

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/write-a-program-en-dark.webp">
  <img src="../../../apps/web/public/help/write-a-program-en-light.webp" alt="Write a program with the API">
</picture>

Almost everything in the app can also be done by a program with an access token.

1. Open your own settings, then **Access tokens**, and follow the link to the **API reference**.
2. Search for a call. The page shows what it takes, what it answers, and the same call as curl, Python and JavaScript.
3. **Try it** sends the call from the page. It works with real data.

To let an AI agent write the program for you, download **Text for AI agents** there and give it to the agent. **OpenAPI** is for tools such as Postman.

[All guides](README.md)
