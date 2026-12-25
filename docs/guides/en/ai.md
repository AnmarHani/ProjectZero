# AI and automations

<img src="../../images/screens/ai-en-light.webp" alt="AI and automations">

## Set up the AI server

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/ai-server-en-dark.webp">
  <img src="../../../apps/web/public/help/ai-server-en-light.webp" alt="Set up the AI server">
</picture>

1. Open **Settings**, then **AI**. In **Connections**, choose **Add connection**.
2. Choose the provider and enter its address and key if needed. Select a model or choose **Fetch models**. Choose **Save connection**, then **Test** next to the connection.
3. Review the test. It shows the time to the first word and how many words the server writes a second.
4. Open **What uses them** and select the connection for each use you want to switch on.
5. Open **Limits** to set how many requests each person may send in an hour and the whole organization in 24 hours. **Unlimited** switches a limit off. After a test, **Use** fills in the number we recommend. Then choose **Save limits**.

## Decide what automations may do

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/what-automations-may-do-en-dark.webp">
  <img src="../../../apps/web/public/help/what-automations-may-do-en-light.webp" alt="Decide what automations may do">
</picture>

Open **Settings** and then **Automations**. Three switches count for the whole organization:

- **Work with other services**: steps can call web services, Slack, Teams, Google and Microsoft 365.
- **Email people outside**: steps can write to addresses that belong to nobody here.
- **Run scripts**: steps can run a short piece of JavaScript. This is off at first.

For Google and Microsoft 365, the organization needs an app of its own there. Below the switches, enter its ID and secret, and add the callback address to the app. After that, people sign in with their own accounts.

Steps with AI use the connection that is chosen for them in the **AI** settings.

[All guides](README.md)
