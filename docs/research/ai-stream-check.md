# Does a long AI answer get through?

Yes. A test answer of one line every seven seconds for three minutes went through Caddy 2.11.7 and Plane's API, with Plane's own middleware switched on. Measured on 17 December 2026 in throwaway containers built from our API and proxy images.

| Question                                  | Answer | What happened                                                                                                                                                                 |
| ----------------------------------------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Do lines arrive one by one?               | Yes    | 26 lines in 182 seconds, 7.0 seconds apart                                                                                                                                    |
| Does the API notice when a person leaves? | Yes    | The answer was cancelled within a second. This also worked in the middle of a silence, when no line was being sent                                                            |
| Does the API need a second process?       | Yes    | Plane restarts its process after a number of requests. The answer on that process broke off 30 seconds after the restart began. The answer on the second process was complete |
| Does compression hold lines back?         | No     | With `Content-Encoding: identity` the lines arrived uncompressed and on time. Without it they were compressed, and still on time                                              |

## What this changes

- **The proxy needs no `flush_interval -1`.** Caddy passes an event stream on at once by itself. Its documentation also says that this setting keeps the API working after a person has left, which is the opposite of what "Stop" needs.
- **Keep `Content-Encoding: identity`.** It costs nothing and does not depend on how Django compresses.
- **Run at least two normal API processes.** With one, new requests failed for half a minute while the process waited for its open answer. Our default is two.

## Not tested

The owner's load balancer in front of Caddy. It must allow an answer that takes ten minutes.
