# Connect an AI agent

Ask Claude, Cursor or another agent about your work in your own words, and let it do the writing: “What is overdue in Website?”, “Make a work item for each point of this email”, “Send the request for a new laptop”. The agent works with your rights and never sees or changes more than you can.

Your server has an MCP address for this. MCP is what most agents speak. The address is that of your app and then `/api/mcp`, such as `https://desk.example.com/api/mcp`.

## Claude Code

```sh
claude mcp add --transport http projectzero https://desk.example.com/api/mcp
```

Then enter `/mcp` in Claude Code, choose **projectzero** and sign in. Without a browser, give it the secret of an [access token](../en/account.md) instead:

```sh
claude mcp add --transport http projectzero https://desk.example.com/api/mcp --header "Authorization: Bearer $PROJECTZERO_TOKEN"
```

For everybody in a code repository, commit this as `.mcp.json`. It holds no secret: each person signs in.

```json
{ "mcpServers": { "projectzero": { "type": "http", "url": "https://desk.example.com/api/mcp" } } }
```

## Claude on the web and on the phone

Add a custom connector in the settings of Claude and enter the address. Agents on the web call your server from the internet, so it needs an address with HTTPS that can be reached from there. For a server that only your office network reaches, use an agent on your computer.

## Cursor

Put this into `~/.cursor/mcp.json`, or into `.cursor/mcp.json` of one project:

```json
{ "mcpServers": { "projectzero": { "url": "https://desk.example.com/api/mcp" } } }
```

## VS Code

Put this into `.vscode/mcp.json`:

```json
{ "servers": { "projectzero": { "type": "http", "url": "https://desk.example.com/api/mcp" } } }
```

## Give it little to begin with

- On the sign-in page, choose reading only and the few areas you need. You can allow more later, under **Access tokens** in your settings.
- An agent reads what other people wrote, and a text can try to give it orders. Let it ask you before it changes something, above all while it also reads websites or email.
- What the agent reads goes to its AI provider. Ask your organization which ones it agrees with.
- For an agent that works for a team and not for you, an admin makes a [service account](../en/security.md).

## What it can do

| Tool                      | What it is for                                                                                    |
| ------------------------- | ------------------------------------------------------------------------------------------------- |
| `find`, `read`            | Work items, requests, docs, forms, dashboards, meetings and people, by words, person, status, day |
| `create`, `change`        | The same things, with their custom fields                                                         |
| `comment`                 | A comment, which can mention people                                                               |
| `report`                  | The state of a project, workload, time, or the answers of a form                                  |
| `look_up_api`, `call_api` | Everything else in the [API](../../../apps/api/projectzero/api/reference/reference.md)            |

An agent with reading only does not get the tools that write.

## For the admin

**Settings**, then **API and service accounts**, switches the sign-in for agents off or on and shows every connected agent. A load balancer in front has to pass `/api/` and `/.well-known/` on to ProjectZero, as it does when it passes everything on.

![The settings page "API and service accounts", with a program account that has one token](../../images/screens/programs-en-light.webp)

## Write your own program

The same rights work for programs that you write. **Settings**, then **API reference**, lists every call with an example, lets you try it with your own token, and gives the whole reference as one text that an AI agent can read to write the program for you.

![The API reference in the app](../../images/screens/api-reference-en-light.webp)
