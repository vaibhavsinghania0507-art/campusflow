from fastapi import FastAPI

from app.auth import router as auth_router
from app.events import router as events_router
from app.registrations import router as registrations_router
app = FastAPI(
    title="CampusFlow",
    description="Find, publish and register for campus events. All event times are Indian time.",
)
app.include_router(auth_router)
app.include_router(events_router)
app.include_router(registrations_router)

@app.get("/health")
def health():
    return {"status": "ok"}