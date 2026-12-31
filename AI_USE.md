# How I used AI

**Tool:** Claude

**What it did**

- Suggested the tech stack, the tables, the API and most of the design decisions, including the invite code, the seat lock and the clash check
- Wrote most of the code in `security.py`, `events.py`, `registrations.py` and the tests
- Explained errors and reviewed my code
- Drafted the base of this file, the README and DESIGN.md

**What I did**

- Wrote most of the columns in the `events`, `registrations` and `saved_events` tables
- Wrote these checks: duplicate email, wrong login, organizers only, publish only a draft, cancel only once, and event full
- Finished the clash check: one of its two time conditions, and the error that names the other event
- Set up the project, the migrations and the repository
- Ran and tested each part, and fixed the errors that came up
- Edited this file, the README and DESIGN.md

**How I checked it**

- I tried sign-up, login, invite codes and events by hand in the API documentation page
- I ran the 15 automated tests

**Mistakes I found and fixed**

- My `events` table was missing five columns. It had been created before I finished the class, and `create_all` does not change a table that already exists. I rebuilt it, then moved to Alembic migrations.
- Organizers were being refused because I had spelled the role "organiser" in one place and "organizer" in another.
