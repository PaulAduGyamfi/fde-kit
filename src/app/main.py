from fastapi import FastAPI

app = FastAPI(title="FDE project")


@app.get("/health")
def health() -> dict:
    return {"ok": True}
