# CodeRecall

A spaced-repetition trainer for coding interview prep. You log the problems you
solve, grade every cold rep, and a scheduling algorithm decides when each one
comes back, so review time goes to the problems your memory is actually losing.

**Live demo:** https://coderecall-7qpk.onrender.com
**Demo login:** `demo@coderecall.app` / `try-coderecall`

> The demo runs on a free Render instance that sleeps when idle, so the first
> load can take up to a minute while it wakes. After that it is snappy.

## Why this exists

Grinding NeetCode builds recognition; being able to produce a solution cold
under pressure takes retrieval practice at the right moments. I was scheduling
my cold re-reps by hand on paper. CodeRecall replaces the paper: it is the tool
I run my own daily interview prep on.

## How the scheduling works

Every problem carries two pieces of state: an **ease factor** (how fast its
interval grows, starting at 2.5) and an **interval** (days until the next cold
rep). After each rep you grade yourself, and the grade updates both. The
algorithm is a simplified SM-2, the same family Anki uses:

| Grade | Meaning | Effect |
|---|---|---|
| Failed | could not produce it | interval resets to 1 day, ease drops |
| Hard | produced it with real struggle | interval barely grows, ease drops slightly |
| Good | produced it cleanly | 1 day, then 3 days, then interval x ease |
| Easy | instant, no effort | interval grows extra, ease rises |

Ease is floored at 1.3, so a problem you keep failing settles into a short,
frequent cycle instead of collapsing. The scheduler is a pure function
(`app/scheduler.py`) with its own unit tests, independent of the database and
the API.

## Architecture

FastAPI backend, SQLAlchemy ORM, JWT auth with bcrypt-hashed passwords, and a
deliberately thin vanilla-JS frontend served as a single static page. SQLite in
development, PostgreSQL in production, selected by the `DATABASE_URL`
environment variable with no code changes.

```
app/
  main.py            app entry point, serves the frontend and mounts routes
  database.py        engine + session setup (SQLite dev / Postgres prod)
  models.py          User -> Problem -> Rep tables
  schemas.py         request/response validation (Pydantic)
  auth.py            bcrypt password hashing, JWT issue/verify
  scheduler.py       the SM-2-style scheduling algorithm (pure function)
  routers/
    auth.py          POST /auth/register, POST /auth/login
    problems.py      problems CRUD, /queue, rep logging, /stats
static/index.html    the single-page frontend
tests/               pytest suite: scheduler unit tests + API tests
seed.py              creates the demo account with sample data
```

Design decisions worth noting:

- **Scheduling state lives on the Problem row**, so the due queue is one
  indexed query (`next_due <= today`). The `Rep` table is append-only history,
  which is what stats are computed from.
- **The scheduler is a pure function**, tested directly with no I/O. The route
  that logs a rep is a thin wrapper around it.
- **Every data route resolves the user from the JWT**, and ownership is checked
  on every problem access, so users cannot read or grade each other's problems
  (covered by a test).

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest                          # should be all green
python3 seed.py                 # optional: demo account with sample data
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000. Interactive API docs are at `/docs`.

## Deploy (Render + Neon)

The app needs no code changes to run in production: `DATABASE_URL` switches it
to Postgres (any `postgres://` / `postgresql://` URL is normalized to the
psycopg 3 driver), and the start command binds to the `PORT` Render assigns.

1. Create a [Neon](https://neon.tech) project and copy its connection string.
2. On [Render](https://render.com), create a **Web Service** from this repo:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Environment variables:**
     - `DATABASE_URL` — the Neon connection string
     - `SECRET_KEY` — a long random string, e.g. from
       `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`
       (required: on Postgres the app refuses to start without it)
     - `PYTHON_VERSION` — `3.12.4`
3. Tables are created on first boot. To seed the demo account, run seed.py
   once locally against the remote database — single-quote the URL so the
   shell does not interpret the `?` and `&` in it:

   ```bash
   DATABASE_URL='postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require' python3 seed.py
   ```

## Tests

`pytest` runs two suites against a throwaway database: unit tests for the
scheduler (interval progression, fail resets, the ease floor) and API tests
covering the auth flow, the due queue, rep logging, per-user data isolation,
and stats.

## Roadmap

- [x] Stats by pattern (which NeetCode sections are weakest)
- [x] Edit / retire problems
- [x] Deploy: Render + Neon Postgres, seeded demo account
- [x] CI: GitHub Actions running the test suite on every push

## License

[MIT](LICENSE)
