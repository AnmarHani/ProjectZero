# The canary sweep

Proves that nobody sees content, a count or a hint of something they may not open. Two private projects are filled with texts that appear nowhere else, the markers. Every kind of person then makes every call that can return content, and no marker may come back to someone who is not on its list.

Run it with `deployments/orgdesk/test-api.sh ours orgdesk/tests/canary` (about a minute and a half).

| Test | Finds |
|---|---|
| `test_sweep.py` | A text shown to the wrong person, a refusal that says a project exists, an address nobody calls |
| `test_totals.py` | Anything in an answer that depends on a project the person cannot open, such as a count |

**Add content.** Create the row in `_project()` in `fixture.py`. Fill each text with `text("what it is")`, or with `private("…")` when only its author may see it. Add its ID to `ids`. `test_the_sweep_would_notice` fails until some call returns it to a person who may see it.

**Add a kind of person.** Write a function in `personas.py` with `@persona` that returns a signed-in client. It may see nothing until you add its name to `ALLOW` in `allow.py`.

**Add an address.** Nothing to do when its parameters are known. Otherwise the run stops and says which one to describe in `calls.py`: `PARAMETERS`, `PK` or `SPECIAL`. Add query strings to `QUERIES` and bodies to `BODIES`.

**Add a relation between projects.** Create it in `build_canary()`, after both projects. A person on one side must not see the item on the other side.

**When a leak stays for now.** Add a line to `KNOWN` in `allow.py` with the ticket that closes it. The test fails when the leak is gone, so the line cannot be forgotten. An answer that is meant to depend on closed projects, such as a count for admins, goes into `COUNT_ROUTES` in `calls.py` with the reason. If a requirement lets it show a field of them, such as the name, that field goes into `NAMED_THERE` in `allow.py` as well.
