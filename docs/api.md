# API

JSON over HTTP, snake_case. Lists are paginated: `{count, next, previous, results}`.
You log in with a Django session cookie and send the `X-CSRFToken` header on writes. Errors keep
DRF's default shapes.

## Shapes

- User (public): `{id, display_name, college}`. Email appears only in `/api/auth/me/`.
- College: `{id, name, city}`. Course: `{id, program, semester, name}`
- Book: `{id, title, authors, edition, isbn13, courses: [Course]}`
- Listing: `{id, seller: User, book: Book, condition, price_npr, description, photo, status, created_at}`.
  `photo` is a URL path or null.
- Reservation: `{id, listing: Listing, buyer: User, status, expires_at, created_at}`
- Wanted: `{id, book: Book, max_price_npr, created_at}`
- Conversation: `{id, listing: Listing, buyer: User, last_message: Message|null}`
- Message: `{id, sender: User, body, created_at}`
- Notification: `{id, kind, listing: Listing, read_at, created_at}`

Nested objects are read-only. Writes use `book_id`, `college_id`, `listing_id`.

## Endpoints

| Method and path | Notes |
|---|---|
| GET `/api/auth/csrf/` | 204, sets the CSRF cookie |
| POST `/api/auth/register/` | `{email, password, display_name, college_id?}`; logs in; 201 me |
| POST `/api/auth/login/`, `/api/auth/logout/` | `{email, password}` gives 200 me, or 400; logout 204 |
| GET, PATCH `/api/auth/me/` | me = User + email; PATCH never touches the password; 403 if logged out |
| POST `/api/auth/password/` | `{current_password, new_password}`; 204; keeps this session |
| GET `/api/colleges/`, `/api/courses/` | public, unpaginated arrays |
| GET `/api/books/?search=&course=&semester=&program=` | public; typo-tolerant title search, exact ISBN |
| POST `/api/books/` | logged in; ISBN-13 checksum validated; `course_ids` optional |
| GET `/api/listings/?search=&book=&course=&semester=&program=&college=&min_price=&max_price=&condition=&sort=&mine=` | public; active only, except `mine=true`; `sort=price` is cheapest first |
| POST `/api/listings/`, GET, PATCH `/api/listings/{id}/` | PATCH seller only, price, description, condition and photo only, active only |
| POST `/api/listings/{id}/withdraw/` | seller only, active only |
| POST `/api/listings/{id}/reserve/` | 201 Reservation; 409 if not available; 400 for own listing or more than 5 holds |
| GET `/api/reservations/?role=buyer\|seller` | own only |
| POST `/api/reservations/{id}/cancel/` | buyer or seller; listing becomes active |
| POST `/api/reservations/{id}/complete/` | seller only; listing becomes sold |
| GET, POST `/api/wanted/`, DELETE `/api/wanted/{id}/` | own only |
| GET, POST `/api/conversations/` | POST `{listing_id}` as buyer; returns the existing one if present |
| GET `/api/conversations/{id}/messages/` | participants only; newest first |
| GET `/api/notifications/`, POST `/api/notifications/read/` | own only; read marks all, 204 |
| WS `/ws/conversations/{id}/` | send `{body}`; receive Message, or `{error}` |

To send a listing's `photo`, use `multipart/form-data`. It is optional: JPEG, PNG or WebP, up to
10 MB, 60 an hour. The production web server must serve `/media/` from `MEDIA_ROOT` and should refuse
bodies over 11 MB, since Django reads the whole upload before checking its size. PATCH `{"photo": null}` removes it.

## Rules that must hold

1. A listing never has two held reservations, even under simultaneous requests.
2. Reservation and listing status change in one transaction. Lock the listing row first, always.
3. Expired holds cannot be completed, even if the expiry task has not run yet.
4. Someone else's private object returns 404. A public object you may not change returns 403.
   One exception: reserving a taken listing returns 409, so a buyer who was a moment late learns why.
5. The server decides who sent a message, from the session. Client-supplied identity is ignored.
6. Only the buyer and the listing's seller can read or join a conversation.
7. Notifications go out after commit, through `notifications.services.notify`.
8. The frontend renders user text as text, never as HTML.
9. An uploaded photo is re-encoded before it is stored, which drops its location and other metadata.
