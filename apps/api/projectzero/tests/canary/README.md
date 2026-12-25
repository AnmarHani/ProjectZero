# The canary sweep

Proves that nobody sees content, a count or a hint of something they may not open. Two private projects, each in a folder of a department, the queue of a third department, two request types and four requests, one still a draft, one waiting for approval and one sent by a resolver, are filled with texts that appear nowhere else, the markers. Every kind of person then makes every call that can return content, and no marker may come back to someone who is not on its list.

Run it with `deployments/projectzero/test-api.sh ours projectzero/tests/canary` (two to five minutes). Up to six processes share the people among themselves, each with its own copy of the database, and fewer while memory is short.

| Test                          | Finds                                                                                           |
| ----------------------------- | ----------------------------------------------------------------------------------------------- |
| `test_sweep.py`               | A text shown to the wrong person, a refusal that says a project exists, an address nobody calls |
| `test_totals.py`              | Anything in an answer that depends on a project the person cannot open, such as a count         |
| `test_approvals.py`           | Anybody but the next approver who learns something when a step is decided                       |
| `test_automation_access.py`   | Automations seen by someone who cannot manage them, and runs by anybody but their author        |
| `test_assistant_sweep.py`     | Private content in a prompt or answer, including a local answer that makes no model call        |
| `test_assistant_totals.py`    | A hidden project or queue changing an answer or count                                           |
| `test_assistant_execution.py` | A signed action that no longer belongs to the caller or that the caller can no longer perform   |
| `test_tokens.py`              | A program that is shown more than its token allows, asked at the public addresses               |
| `test_tokens.py`, again       | An answer to a program that the API reference does not describe                                  |
| `test_service_accounts.py`    | A service account of one project that learns of another one, or of a person's own things        |
| `test_mcp.py`                | A tool for agents that shows more than its person may see, or that changes something unasked    |

The assistant checks exercise 90 cases for each of 26 personas. The fake provider in `assistant.py` records the outgoing JSON without contacting a live service. `assistant_checks.py` checks the request and response separately. The suite injects two deliberate leaks to verify that the checks would catch them. Add a case to `SENTENCES` for each new handler. The registry check catches missing handlers and the persona check includes new roles automatically.

Removing the private request queue also removes the resolver’s own assignment. The assigned calendar check verifies that one request by ID, number and title marker. It compares the rest of the response with the queue removed, including meetings and pagination. Sharing a calendar never shares assigned requests.

**Add content.** Create the row in `fixture.py` and fill each text with a marker: in `_content()`, with `text("what it is")`, when it belongs to a project, or in `_own()`, with `private("…")`, when only its author may see it. Return its ID. The queue gets everything from `_content()` too, and nobody may see it there. `test_the_sweep_would_notice` fails until some call returns it to a person who may see it.

**Add a kind of person.** Write a function in `personas.py` with `@persona` that returns a signed-in client. It may see nothing until you add its name to `ALLOW` in `allow.py`.

**Add an address.** Nothing to do when its parameters are known. Otherwise the run stops and says which one to describe in `calls.py`: `PARAMETERS`, `PK` or `SPECIAL`. Add query strings to `QUERIES` and bodies to `BODIES`.

**Add a relation between projects.** Call `_relation()` in `build_canary()`, after both projects. It also writes the history of both items. A person on one side must not see the item on the other side.

**When a leak stays for now.** Add a line to `KNOWN` in `allow.py` with the ticket that closes it. The test fails when the leak is gone, so the line cannot be forgotten. An answer that is meant to depend on closed projects, such as a count for admins, goes into `COUNT_ROUTES` in `calls.py` with the reason. If a requirement lets it show a field of them, such as the name, that field goes into `NAMED_THERE` in `allow.py` as well.
