import asyncio
from contextlib import asynccontextmanager
from typing import Literal

import httpx
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from advisor import recommend_heroes
from config import GEMINI_API_KEY, GEMINI_MODEL, PORT
from db import get_all_settings, init_db, set_setting
from opendota import get_hero_matchups, get_heroes, get_player_heroes
from vision import VisionConfigError, recognize_draft_image

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Dota 2 Smart Companion",
    version="0.3.0",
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


class DraftRecommendRequest(BaseModel):
    enemy_ids: list[int] = Field(default_factory=list, max_length=5)
    ally_ids: list[int] = Field(default_factory=list, max_length=5)
    account_id: str | None = Field(default=None, max_length=32)
    preferred_role: Literal["any", "pos1", "pos2", "pos3", "pos4", "pos5"] | None = None
    days_window: int | None = Field(default=None, ge=7, le=365)
    limit: int = Field(default=5, ge=1, le=20)
    min_player_games: int = Field(default=3, ge=0, le=100)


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


@app.get("/api/heroes")
async def list_heroes(refresh: bool = Query(default=False)) -> dict:
    try:
        heroes = await get_heroes(force_refresh=refresh)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"OpenDota error: {exc}") from exc
    return {"count": len(heroes), "heroes": heroes}


@app.get("/api/player/{account_id}/heroes")
async def read_player_heroes(
    account_id: str,
    days: int = Query(default=180, ge=7, le=365),
    refresh: bool = Query(default=False),
) -> dict:
    try:
        stats = await get_player_heroes(account_id, days=days, force_refresh=refresh)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"OpenDota error: {exc}") from exc
    return {"account_id": account_id, "days": days, "count": len(stats), "heroes": stats}


@app.post("/api/draft/recommend")
async def recommend_draft_picks(payload: DraftRecommendRequest) -> dict:
    settings = get_all_settings()
    account_id = (payload.account_id if payload.account_id is not None else settings["account_id"]).strip()
    preferred_role = payload.preferred_role or settings["preferred_role"]
    days_window = payload.days_window or settings["days_window"]

    try:
        heroes = await get_heroes()
        matchup_tasks = [get_hero_matchups(eid) for eid in payload.enemy_ids]
        matchups_list = await asyncio.gather(*matchup_tasks) if matchup_tasks else []
        matchups_by_enemy = dict(zip(payload.enemy_ids, matchups_list))

        player_stats = None
        if account_id:
            player_stats = await get_player_heroes(account_id, days=days_window)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"OpenDota error: {exc}") from exc

    recommendations = recommend_heroes(
        heroes=heroes,
        enemy_ids=payload.enemy_ids,
        ally_ids=payload.ally_ids,
        matchups_by_enemy=matchups_by_enemy,
        player_stats=player_stats,
        preferred_role=preferred_role,
        limit=payload.limit,
        min_player_games=payload.min_player_games,
    )

    return {
        "used_player_pool": bool(player_stats),
        "preferred_role": preferred_role,
        "enemy_ids": payload.enemy_ids,
        "ally_ids": payload.ally_ids,
        "recommendations": recommendations,
    }


@app.post("/api/draft/recognize")
async def recognize_draft_photo(file: UploadFile = File(...)) -> dict:
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image type: {content_type or 'unknown'}",
        )

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 10 MB limit")

    try:
        catalog = await get_heroes()
        result = await asyncio.to_thread(recognize_draft_image, image_bytes, content_type, catalog)
    except VisionConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=f"Invalid vision response: {exc}") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"OpenDota error: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Vision API error: {exc}") from exc

    return result
