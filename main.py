"""
main.py — FastAPI application entry point.

Registers all routers, initialises the database, and mounts static files.
"""
import logging
import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from database import engine, Base
import models  # noqa: F401 — ensure models are registered before create_all
from routes.webhook import router as webhook_router
from routes.api import router as api_router
from routes.dashboard import router as dashboard_router

load_dotenv()

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# DB initialisation
# ---------------------------------------------------------------------------
Base.metadata.create_all(bind=engine)
logger.info("Database tables verified/created.")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Instagram Comment-to-DM Automation",
    description=(
        "ManyChat-style tool that replies to Instagram comments "
        "and sends DMs based on keyword triggers — using only the official Instagram Graph API."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Allow requests from the same origin (needed for fetch() calls from the dashboard)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Static files + routers
# ---------------------------------------------------------------------------
app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(dashboard_router)           # / and /dashboard
app.include_router(webhook_router)             # /webhook/instagram
app.include_router(api_router)                 # /api/...


# ---------------------------------------------------------------------------
# Health check (required by Railway / Render)
# ---------------------------------------------------------------------------
@app.get("/health", tags=["Meta"])
def health():
    """Returns {"status": "ok"} — used by deployment platforms for health checks."""
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000)),
        reload=True,
        log_level="info",
    )
