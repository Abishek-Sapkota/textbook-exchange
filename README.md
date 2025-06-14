# Textbook Exchange

A marketplace where college students in Nepal sell, reserve and find used textbooks.

It is a from-scratch rebuild of [forum](https://github.com/Abishek-Sapkota/forum), a college project.
The original let anyone delete anyone's posts and trusted the browser to say who was sending a chat
message. This version keeps the idea and fixes the engineering.

## What it does

- **Reserve a book for 48 hours.** Two students can never hold the same copy, and unclaimed holds expire.
- **Search that forgives typos.** "physcis" finds Engineering Physics.
- **Wanted list.** Get notified when someone lists a book you need.
- **Live chat** between a buyer and the seller of a listing.

## How reservations stay correct

1. Every state change locks the listing row first, then checks its status again.
2. A partial unique index in PostgreSQL allows only one held reservation per listing, whatever the code does.
3. A Celery task expires old holds. A late task is harmless, because an expired hold cannot be completed
   and the next buyer can take the book straight away.

One test starts 20 buyers at the same moment and checks that exactly one succeeds.

## Stack

Django, Django REST Framework, Channels, Celery, PostgreSQL, Redis, React, TypeScript.

## Run it

Needs Docker, [uv](https://docs.astral.sh/uv/) and Node.

```sh
docker compose up -d --wait
cd backend
uv sync
uv run python manage.py migrate
uv run python manage.py seed_demo   # prints a demo login
uv run python manage.py runserver
```

In two more terminals:

```sh
cd backend && uv run celery -A config worker -B
```

```sh
cd frontend && npm install && npm run dev
```

Open http://localhost:5173. The API docs are at http://localhost:5173/api/docs/.

## Tests

```sh
cd backend && uv run pytest
cd frontend && npm test
```

## Design notes

The API and the eight rules it keeps are in [docs/contract.md](docs/contract.md).
