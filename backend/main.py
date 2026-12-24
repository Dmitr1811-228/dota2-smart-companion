from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from config import GEMINI_API_KEY, GEMINI_MODEL, PORT
from db import get_all_settings, init_db, set_setting


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Dota 2 Smart Companion",
    version="0.1.0",
    description="Draft advisor (OpenDota + Gemini Vision) and live Dota 2 GSI timers.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SettingsUpdate(BaseModel):
    account_id: str | None = Field(default=None, max_length=32)
    preferred_role: Literal["any", "pos1", "pos2", "pos3", "pos4", "pos5"] | None = None
    days_window: int | None = Field(default=None, ge=7, le=365)
    sound_enabled: bool | None = None
    alert_lead_seconds: int | None = Field(default=None, ge=0, le=60)


@app.get("/api/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "version": app.version,
        "gemini_configured": bool(GEMINI_API_KEY),
        "gemini_model": GEMINI_MODEL,
        "port": PORT,
    }


@app.get("/api/settings")
def read_settings() -> dict:
    return get_all_settings()


@app.put("/api/settings")
def update_settings(payload: SettingsUpdate) -> dict:
    if payload.account_id is not None:
        set_setting("account_id", payload.account_id.strip())
    if payload.preferred_role is not None:
        set_setting("preferred_role", payload.preferred_role)
    if payload.days_window is not None:
        set_setting("days_window", str(payload.days_window))
    if payload.sound_enabled is not None:
        set_setting("sound_enabled", "true" if payload.sound_enabled else "false")
    if payload.alert_lead_seconds is not None:
        set_setting("alert_lead_seconds", str(payload.alert_lead_seconds))
    return get_all_settings()
