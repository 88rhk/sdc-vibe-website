from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, dashboard, ml, public, surveys
from app.core.config import CORS_ORIGINS
from app.core.database import Base, SessionLocal, engine
from app.models.entities import AdminUser


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    # Seed demo data automatically on first launch if database has no users
    db = SessionLocal()
    try:
        has_user = db.query(AdminUser.id).first() is not None
        if not has_user:
            from scripts.seed_demo_data import seed_database

            seed_database(db, quiet=True)
    except Exception:
        # Keep app start resilient even if auto-seed fails during tests
        pass
    finally:
        db.close()
    yield


app = FastAPI(
    title="SDC Vibe Bootcamp — Feedback & ML Advisory API",
    version="1.0.0",
    description="Admin survey builder, public guest survey intake, live analytics, and ML advisory engine.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(surveys.router)
app.include_router(public.router)
app.include_router(dashboard.router)
app.include_router(ml.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "sdc-vibe-api", "version": "1.0.0"}
