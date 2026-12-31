# Design

## The problem

Event announcements are scattered over WhatsApp groups, and sign-ups are spread over forms and spreadsheets.

- **Harshil**, a student, misses events because the message is buried in a chat. In CampusFlow he searches one list, saves what interests him and registers in one step.
- **Aiden**, an organizer, has to combine several spreadsheets to know who is coming. In CampusFlow he prepares an event as a draft, publishes it when it is ready, and has one participant list that is always current.

## Architecture

One FastAPI application with a relational database.

| File | Job |
|---|---|
| `app/auth.py` | Accounts, login and roles |
| `app/events.py` | Creating, publishing, editing and finding events |
| `app/registrations.py` | Registering, saving, participant lists |
| `app/models.py` | The database tables |
| `app/schemas.py` | What data is allowed in and out |
| `app/security.py` | Password hashing and login tokens |
| `alembic/` | Database migrations |

It is one application because the parts depend on each other: registering has to check the user, the event and the free seats together, in one database transaction. Splitting them into services would make that harder and would add work with no benefit at this size.

## Database

| Table | One row means | Rule kept by the database |
|---|---|---|
| `users` | A person | An email can be used once |
| `events` | An event: draft, published or cancelled | Belongs to one organizer |
| `registrations` | A student signed up for an event | Once per student and event |
| `saved_events` | A student saved an event | Once per student and event |

## API

| Who | Endpoint | What it does |
|---|---|---|
| Anyone | `POST /auth/signup`, `POST /auth/login` | Make an account, log in |
| Anyone | `GET /events`, `GET /events/{id}` | Search and see published events |
| Logged in | `GET /auth/me`, `POST /auth/become-organizer` | See your account, use an invite code |
| Logged in | `POST` or `DELETE /events/{id}/register` | Register, or give up the seat |
| Logged in | `PUT` or `DELETE /events/{id}/save` | Save or unsave |
| Logged in | `GET /me/registrations`, `GET /me/saved` | Your own lists |
| Organizer | `POST /events`, `PUT /events/{id}`, `GET /events/mine` | Create, edit and list your events |
| Organizer | `POST /events/{id}/publish`, `POST /events/{id}/cancel` | Publish or cancel |
| Organizer | `GET /events/{id}/participants` and `.csv` | See or download who registered |

## Decisions

1. **Organizers need an invite code.** Only organizers can create events, and I didn't want just anyone posting them, because then students can't tell which ones are real. A shared code was the quickest way to do it without building an admin page. If the code leaks, it has to be changed, and anyone who already used it is still an organizer. That's the weak point.
2. **No waitlist when an event is full.** The student just gets told it's full. If someone cancels, that seat opens up straight away, but nobody gets notified, so you'd have to check again yourself. I left the waitlist out to keep the first version simple.
3. **Cancelled events aren't deleted.** Say 30 people registered and the event just disappears. Some of them would still show up. So it stays in their list, marked as cancelled, and the registrations are kept too.
4. **You get a 404 for another club's event, not a 403.** A 403 basically says "this exists, but it's not yours", and that gives away a draft the other club hasn't published yet.
5. **The event is locked while someone registers.** There can be a situation where two or more students can click on the last seat at the same moment. Without the lock, both requests see one free seat and both get in. With it, the second one waits its turn and finds the event full. I have a test where eight students go for one seat. It does mean registrations for the same event go through one at a time.
6. **You can't register for two events that overlap.** A participant can't be in two places at once, and they'd be holding a seat that someone else could use. The error tells the person which event it clashes with. It also blocks someone who only wants to go to half of each, and I'm okay with that for now.
## Assumptions

- Every event is on one campus, so all event times are Indian time.
- One person creates and manages each event.
- Anyone with an account may register. The app does not check that they study at VIT.
- All events are free, so there are no payments.

## Limits and next steps

- Email addresses are not verified.
- There is no limit on how many times someone can try to log in.
- Students are not told when an event changes or is cancelled. Notifications would come first, because a student who does not check the app could travel to a cancelled event.
- After that: a waitlist, several organizers for one club, and check-in at the door.
