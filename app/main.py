from fastapi import FastAPI

from app import models
from app.database import engine

models.Base.metadata.create_all(engine)

app = FastAPI(title="CampusFlow")


@app.get("/health")
def health():
    return {"status": "ok"}