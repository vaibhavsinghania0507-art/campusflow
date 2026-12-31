from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.clock import now
from app.database import get_db
from app.models import Event, Registration, User
from app.schemas import EventCreate, EventDetail, EventOut

router = APIRouter(prefix="/events", tags=["events"])


def require_organizer(user: User = Depends(get_current_user)) -> User:
    if user.role != "organizer":
        raise HTTPException(status_code=403, detail="You must be an organizer to do this")
    return user


def get_own_event(
    event_id: int,
    user: User = Depends(require_organizer),
    db: Session = Depends(get_db),
) -> Event:
    """Finds an event, but only if this organizer created it."""
    event = db.get(Event, event_id)
    if event is None or event.organizer_id != user.id:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


def count_registered(db: Session, event_id: int) -> int:
    return db.scalar(
        select(func.count())
        .select_from(Registration)
        .where(Registration.event_id == event_id, Registration.status == "registered")
    )


# ---------- For everyone ----------


@router.get("", response_model=list[EventOut])
def list_events(
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = select(Event).where(Event.status == "published", Event.ends_at > now())
    if search:
        query = query.where(
            or_(
                Event.title.icontains(search, autoescape=True),
                Event.description.icontains(search, autoescape=True),
            )
        )
    return db.scalars(query.order_by(Event.starts_at, Event.id).limit(limit).offset(offset)).all()


@router.get("/mine", response_model=list[EventOut])
def my_created_events(user: User = Depends(require_organizer), db: Session = Depends(get_db)):
    query = select(Event).where(Event.organizer_id == user.id).order_by(Event.starts_at)
    return db.scalars(query).all()


@router.get("/{event_id}", response_model=EventDetail)
def get_event(event_id: int, db: Session = Depends(get_db)):
    event = db.get(Event, event_id)
    if event is None or event.status == "draft":
        raise HTTPException(status_code=404, detail="Event not found")
    out = EventOut.model_validate(event, from_attributes=True)
    return {**out.model_dump(), "seats_left": event.capacity - count_registered(db, event.id)}


# ---------- For organizers ----------


@router.post("", response_model=EventOut, status_code=201)
def create_event(
    data: EventCreate,
    user: User = Depends(require_organizer),
    db: Session = Depends(get_db),
):
    event = Event(**data.model_dump(), organizer_id=user.id)
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.put("/{event_id}", response_model=EventOut)
def edit_event(
    data: EventCreate,
    event: Event = Depends(get_own_event),
    db: Session = Depends(get_db),
):
    if event.status == "cancelled":
        raise HTTPException(status_code=409, detail="A cancelled event cannot be edited")
    if data.capacity < count_registered(db, event.id):
        raise HTTPException(status_code=409, detail="More students than that have already registered")
    for field, value in data.model_dump().items():
        setattr(event, field, value)
    db.commit()
    db.refresh(event)
    return event


@router.post("/{event_id}/publish", response_model=EventOut)
def publish_event(event: Event = Depends(get_own_event), db: Session = Depends(get_db)):
    if event.status != "draft":
        raise HTTPException(status_code=409, detail="Only draft events can be published")
    if event.starts_at <= now():
        raise HTTPException(status_code=409, detail="This event has already started")
    event.status = "published"
    db.commit()
    db.refresh(event)
    return event


@router.post("/{event_id}/cancel", response_model=EventOut)
def cancel_event(event: Event = Depends(get_own_event), db: Session = Depends(get_db)):
    if event.status == "cancelled":
        raise HTTPException(status_code=409, detail="This event is already cancelled")
    event.status = "cancelled"
    db.commit()
    db.refresh(event)
    return event