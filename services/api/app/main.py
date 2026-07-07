from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import auth, runs
from app.core.config import get_settings
from app.db.session import init_db
from app.services.embedded_worker import embedded_worker

settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(runs.router)


@app.on_event("startup")
async def startup() -> None:
    await init_db()
    await embedded_worker.start()


@app.on_event("shutdown")
async def shutdown() -> None:
    await embedded_worker.stop()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
