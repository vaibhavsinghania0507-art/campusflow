from fastapi import FastAPI

app = FastAPI(title="CampusFlow")


@app.get("/health")
def health():
    return {"status": "ok"}