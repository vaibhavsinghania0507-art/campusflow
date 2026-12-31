import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.clock import now
from app.database import get_db
from app.events import count_registered, get_own_event
from app.models import Event, Registration, SavedEvent, User
from app.schemas import EventOut, Participant

router = APIRouter(tags=["registrations"])


def get_open_event(db: Session, event_id: int) -> Event:
    """Finds a published event that has not started."""
    event = db.get(Event, event_id)
    if event is None or event.status == "draft":
        raise HTTPException(status_code=404, detail="Event not found")
    if event.status == "cancelled":
        raise HTTPException(status_code=409, detail="This event was cancelled")
    if event.starts_at <= now():
        raise HTTPException(status_code=409, detail="This event has already started")
    return event


# ---------- Registering ----------


@router.post("/events/{event_id}/register", status_code=201)
def register(event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user_id = user.id
    # Lock this event until we commit, so that two students cannot both
    # count 49 people and both take seat 50. The update changes nothing.
    db.execute(update(Event).where(Event.id == event_id).values(capacity=Event.capacity))
    event = get_open_event(db, event_id)

    old = db.scalar(
        select(Registration).where(Registration.user_id == user_id, Registration.event_id == event_id)
    )
    if old is not None and old.status == "registered":
        raise HTTPException(status_code=409, detail="You are already registered")

    if count_registered(db, event_id) >= event.capacity:
        raise HTTPException(status_code=409, detail="This event is full")

    clash = db.scalar(
        select(Event)
        .join(Registration, Registration.event_id == Event.id)
        .where(
            Registration.user_id == user_id,
            Registration.status == "registered",
            Event.status == "published",
            # CONDITION 1: the other event starts before this one ends
            Event.starts_at < event.ends_at,
            # CONDITION 2: the other event ends after this one starts
            Event.ends_at > event.starts_at,
        )
    )
    # If clash is not None, raise a 409 and name the clashing event
    if clash is not None:
        raise HTTPException(
            status_code=409,
            detail=f"You are already registered for {clash.title}, which overlaps with this event",
        )
    

    if old is not None:  # they cancelled before and are coming back
        old.status = "registered"
        old.registered_at = now()
    else:
        db.add(Registration(user_id=user_id, event_id=event_id))
    db.commit()
    return {"message": "You are registered"}


@router.delete("/events/{event_id}/register", status_code=204)
def cancel_registration(
    event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    get_open_event(db, event_id)
    registration = db.scalar(
        select(Registration).where(
            Registration.user_id == user.id,
            Registration.event_id == event_id,
            Registration.status == "registered",
        )
    )
    if registration is None:
        raise HTTPException(status_code=404, detail="You are not registered for this event")
    registration.status = "cancelled"
    db.commit()


@router.get("/me/registrations", response_model=list[EventOut])
def my_registrations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = (
        select(Event)
        .join(Registration, Registration.event_id == Event.id)
        .where(Registration.user_id == user.id, Registration.status == "registered")
        .order_by(Event.starts_at)
    )
    return db.scalars(query).all()


# ---------- Saving ----------


@router.put("/events/{event_id}/save", status_code=204)
def save_event(event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    event = db.get(Event, event_id)
    if event is None or event.status != "published":
        raise HTTPException(status_code=404, detail="Event not found")
    if db.get(SavedEvent, (user.id, event_id)) is None:
        db.add(SavedEvent(user_id=user.id, event_id=event_id))
        db.commit()


@router.delete("/events/{event_id}/save", status_code=204)
def unsave_event(event_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    saved = db.get(SavedEvent, (user.id, event_id))
    if saved is not None:
        db.delete(saved)
        db.commit()


@router.get("/me/saved", response_model=list[EventOut])
def my_saved_events(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = (
        select(Event)
        .join(SavedEvent, SavedEvent.event_id == Event.id)
        .where(SavedEvent.user_id == user.id)
        .order_by(Event.starts_at)
    )
    return db.scalars(query).all()


# ---------- For organizers ----------


def find_participants(db: Session, event_id: int) -> list[dict]:
    rows = db.execute(
        select(User.name, User.email, Registration.registered_at)
        .join(Registration, Registration.user_id == User.id)
        .where(Registration.event_id == event_id, Registration.status == "registered")
        .order_by(Registration.registered_at, Registration.id)
    )
    return [dict(row._mapping) for row in rows]


@router.get("/events/{event_id}/participants", response_model=list[Participant])
def participants(event: Event = Depends(get_own_event), db: Session = Depends(get_db)):
    return find_participants(db, event.id)


def safe_cell(text: str) -> str:
    """Stops a name such as =1+1 from running as a formula in Excel."""
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@router.get("/events/{event_id}/participants.csv")
def participants_csv(event: Event = Depends(get_own_event), db: Session = Depends(get_db)):
    file = io.StringIO()
    writer = csv.writer(file)
    writer.writerow(["Name", "Email", "Registered at"])
    for person in find_participants(db, event.id):
        when = person["registered_at"].strftime("%Y-%m-%d %H:%M")
        writer.writerow([safe_cell(person["name"]), safe_cell(person["email"]), when])
    return Response(
        file.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="event-{event.id}.csv"'},
    )