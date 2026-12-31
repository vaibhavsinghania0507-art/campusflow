from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, NaiveDatetime, model_validator


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str


class InviteCode(BaseModel):
    code: str


class EventCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    venue: str = Field(min_length=1, max_length=200)
    starts_at: NaiveDatetime
    ends_at: NaiveDatetime
    capacity: int = Field(ge=1, le=10000)

    @model_validator(mode="after")
    def check_times(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("The event must end after it starts")
        return self


class EventOut(EventCreate):
    id: int
    status: str
    organizer_id: int


class EventDetail(EventOut):
    seats_left: int


class Participant(BaseModel):
    name: str
    email: EmailStr
    registered_at: datetime