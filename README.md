# CampusFlow

A backend API for campus events. Students find, save and register for events. Organizers create, publish and manage them, and see who is coming.

## Built with

FastAPI, SQLAlchemy, Alembic, SQLite, pytest

Python is the language I know best. FastAPI checks incoming data and creates the API documentation by itself. SQLite needs no separate server, so anyone can run the project in a few minutes.

## Set it up

You need Python 3.11 or newer.

```powershell
git clone https://github.com/vaibhavsinghania0507-art/campusflow.git
cd campusflow
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

On Mac or Linux, use `source .venv/bin/activate` and `cp .env.example .env`.

Fill in `.env`:

| Name | What it is |
|---|---|
| `SECRET_KEY` | Signs login tokens. Make one with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `ORGANIZER_CODE` | The invite code that turns a student into an organizer |
| `DATABASE_URL` | Optional. Without it, the app uses a local SQLite file |

Create the tables and start the server:

```powershell
alembic upgrade head
fastapi dev app/main.py
```

Open http://127.0.0.1:8000/docs to see and try every endpoint.

## Try it

1. Sign up with `POST /auth/signup`, then log in with the **Authorize** button. Type your email as the username.
2. Send your `ORGANIZER_CODE` to `POST /auth/become-organizer`.
3. Create an event with `POST /events`, then publish it.
4. Sign up as someone else, log in and register for it.
5. Log in as the organizer again and open `GET /events/{event_id}/participants`.

## Tests

```powershell
python -m pytest
```

Each test gets its own empty database, so your data is never touched.

## More

- [DESIGN.md](DESIGN.md): the design and the reasons for it
- [AI_USE.md](AI_USE.md): how AI was used
