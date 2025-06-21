# Textbook Exchange

A place for students in Nepal to sell each other used textbooks. Search for the book you need, put it
on hold for 48 hours, and message the seller.

It started as a student project I worked on in 2024, a forum with a marketplace bolted on. Reading
that code again, I found that any logged-in user could delete anyone's post, and that the chat
believed whatever username the browser sent. So I kept the book-selling part and started over.

## The hard part: one book, many buyers

If two students press Reserve at the same moment, one of them has to lose. Three things make sure of
that:

1. `reserve()` locks the listing row, then checks that the book is still free. The second request waits
   for the first, sees the book is gone, and gets a 409.
2. Postgres has a partial unique index that allows one active hold per listing. If the locking code is
   ever wrong, the database still says no.
3. A Celery task clears expired holds every minute. If it runs late, the book takes longer
   to show up in search again, but an expired hold still can't be turned into a sale.

`backend/listings/tests/test_concurrency.py` sends 20 buyers after one book at once and checks that
exactly one gets it.

## Also in here

Search is typo-tolerant (try "physcis"), using Postgres trigrams. You can keep a list of books you
want and get a notification when one is listed. Buyers and sellers chat over WebSockets, and the
server works out who sent each message from their login.

There are no payments. Students meet and sort that out themselves.

## Running it

You need Docker, [uv](https://docs.astral.sh/uv/) and Node.

```sh
docker compose up -d --wait
cd backend
uv sync
uv run python manage.py migrate
uv run python manage.py seed_demo   # prints a login you can use
uv run python manage.py runserver
```

The worker and the frontend each need their own terminal:

```sh
cd backend && uv run celery -A config worker -B
```

```sh
cd frontend && npm install && npm run dev
```

Then open http://localhost:5173.

Tests: `uv run pytest` in `backend`, `npm test` in `frontend`.

## Finding your way around

Start with `backend/listings/services.py`. Every change to a listing or reservation goes through it.
The endpoints, and the rules they have to keep, are in [docs/api.md](docs/api.md).

Built with Django, DRF, Channels, Celery, PostgreSQL, Redis, React and TypeScript.
