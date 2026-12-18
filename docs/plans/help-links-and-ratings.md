# Help links and ratings: tickets TK-457 to TK-462

**Numbers.** The highest ticket number on `main` was TK-456, so these are TK-457 to TK-462. If the ticket vault already uses them, renumber them.

FR-18 is a "should" of M3. Nothing of it was built: the portal answers `help_links: []` (`orgdesk/req/portal.py`), and there is no rating anywhere. The design gives the tables (`docs/design.md` 9.4: `od_req_help_link`, `od_req_rating`), the address (`POST /api/od/requests/{id}/rating`, `409 rating_closed`) and the screens (`docs/design-ui.md`: a "Help links" tab in the builder with rows of title EN, AR and an https address; the links above the questions in the New request window; on the request page, for the requester of a resolved request, "Is it fixed?" and then the rating, five stars as a radio group from "1 of 5" to "5 of 5", with an optional comment).

| Ticket | What | FR | Needs | State |
|---|---|---|---|---|
| TK-457 | The server: help links on a request type, saved with the type and given with its form | FR-18.1, FR-18.2 | FR-09 | open |
| TK-458 | Tab "Help links" in the request type builder | FR-18.1 | TK-457 | open |
| TK-459 | The help links above the questions in the New request window | FR-18.2 | TK-457 | open |
| TK-460 | The server: a requester rates a resolved request, changes it for 7 days, and the department's managers read the ratings | FR-18.3, FR-18.4 | FR-13 | open |
| TK-461 | The rating on the request page, after "Is it fixed?" | FR-18.3 | TK-460 | open |
| TK-462 | Ratings on the department's home page, for its managers | FR-18.4 | TK-460, TK-437 | open |

Left for later: the "Average rating" card of dashboards (FR-18.4 "available to dashboards"), which needs the widget results of M4. The ratings are stored so that a dashboard source can read them through `Rating.objects.visible_to`.

## Rules for all of them

- **Help links.** Whoever manages the request types of a department (`dept.types.manage`) writes them, up to 8 per type, each with a title in English, in Arabic or in both, and an address that starts with `https://`. They apply at once, like the people of a type, and are not part of a version: a link that moved is fixed for everybody. Whoever may send the type sees them above its form, in their language, or in the other one when theirs is empty.
- **Who rates.** The requester, or whoever sent the request for them (`is_theirs`), once the request is resolved or closed. A closed request can still get its first rating for 7 days after it closed.
- **One rating, changed for 7 days.** The first rating sets `editable_until` to 7 days later. Until then the requester can change the score and the comment; after it the server answers `409 rating_closed`. A request that is reopened keeps its rating.
- **Score and comment.** A score from 1 to 5, and a comment of up to 1,000 characters that may be empty.
- **Who reads a rating.** The requester, and those who manage the requests of its department (`dept.requests.assign`, as `lifecycle.manages`). Resolvers do not see ratings of their own work unless they manage the department. The rating table has the `ScopedManager`, so nothing reads it without saying who reads.
- **Audit.** Changing help links is a part of `request_type.changed`. A rating is not in the audit log: it is the requester's opinion, not a change to the request.

## TK-457: help links on a request type, the server

- Table `od_req_help_link`: `type`, `title_en`, `title_ar`, `url`, `sort_order`, with checks that a title is there and the address starts with `https://`. Deleted with the type.
- `types.set_help_links(ch, type, links)` replaces them in order, and records `help_links` in the parts of `request_type.changed` when they changed.
- `PATCH /api/od/request-types/{id}/` takes `help_links: [{title_en, title_ar, url}]`, checked by the `LinkSerializer` of branding; the answer has them.
- `GET /api/od/portal/types/{id}/` gives `help_links: [{title: {en, ar, label}, url}]`.

## TK-458: tab "Help links" in the builder

- A fifth tab, after Settings, with the `LinkListEditor` of branding: up to 8 rows, ordered.
- It saves with "Save" in the tab, at once, like the Settings tab, and says what was wrong with a row before it is sent.

## TK-459: the help links above the request form

- In the New request window, when a type is chosen, a short list "Before you ask" with the links, each opening in a new tab. Nothing is shown when the type has none.

## TK-460: rating a request, the server

- Table `od_req_rating`: `request` (key, deleted with it), `score`, `comment`, `rated_at`, `changed_at`, `editable_until`, with `score` between 1 and 5. Its manager has `visible_to(user_id)`.
- `service.rating.rate(user, request_id, score, comment)`; `POST /api/od/requests/{id}/rating/` answers with the row of the request, `409 not_resolved` before it is resolved and `409 rating_closed` after the 7 days.
- The page of a request gets `rating: {score, comment, rated_at, editable_until} | null` for whoever may read it, and the action `rate` while the requester may still rate or change it.
- `GET /api/od/departments/{id}/ratings/` for those who manage its requests: the count, the average and the count of each score, and the ratings newest first, each with its request's number, title, type and requester. Paged like the other lists.

## TK-461: the rating on the request page

- Under "Is it fixed?" for the requester of a resolved request, and for 7 days on a closed one: five stars as a radio group ("1 of 5" … "5 of 5", arrow keys move), an optional comment, and "Send rating". After it: the stars as given, the comment, "You can change this until {date}." and "Change".
- Managers of the department see the rating, read only, in the same place.

## TK-462: ratings on the department's home page

- For those who manage the department's requests, a panel "Ratings" with the average, the count, and the five latest with their comments, each linking to its request. The home page's `can` gets `ratings` for them.
