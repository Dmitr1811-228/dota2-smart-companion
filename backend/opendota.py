from typing import Any

import httpx

from config import OPENDOTA_API_KEY, OPENDOTA_BASE_URL
from db import get_cache, set_cache

HEROES_TTL_SECONDS = 60 * 60 * 24  # 24 hours
MATCHUPS_TTL_SECONDS = 60 * 60 * 6  # 6 hours
PLAYER_HEROES_TTL_SECONDS = 60 * 15  # 15 minutes
REQUEST_TIMEOUT = 15.0


def _build_params(extra: dict[str, Any] | None = None) -> dict[str, Any]:
    params: dict[str, Any] = dict(extra or {})
    if OPENDOTA_API_KEY:
        params["api_key"] = OPENDOTA_API_KEY
    return params


async def _fetch_json(path: str, params: dict[str, Any] | None = None) -> Any:
    url = f"{OPENDOTA_BASE_URL.rstrip('/')}/{path.lstrip('/')}"
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(url, params=_build_params(params))
        response.raise_for_status()
        return response.json()


def _normalize_hero(raw: dict[str, Any]) -> dict[str, Any]:
    internal_name = raw.get("name", "")
    short_name = internal_name.removeprefix("npc_dota_hero_")
    return {
        "id": int(raw["id"]),
        "name": internal_name,
        "short_name": short_name,
        "localized_name": raw.get("localized_name", short_name),
        "primary_attr": raw.get("primary_attr", ""),
        "attack_type": raw.get("attack_type", ""),
        "roles": list(raw.get("roles") or []),
        "image_url": (
            f"https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/{short_name}.png"
            if short_name
            else ""
        ),
    }


async def get_heroes(force_refresh: bool = False) -> list[dict[str, Any]]:
    cache_key = "opendota:heroes"
    if not force_refresh:
        cached = get_cache(cache_key)
        if cached is not None:
            return cached

    raw_heroes = await _fetch_json("/heroes")
    heroes = sorted((_normalize_hero(item) for item in raw_heroes), key=lambda h: h["localized_name"])
    set_cache(cache_key, heroes, HEROES_TTL_SECONDS)
    return heroes


async def get_player_heroes(
    account_id: str | int,
    days: int = 180,
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    clean_id = str(account_id).strip()
    if not clean_id.isdigit():
        raise ValueError("account_id must be a numeric Steam32 ID")

    cache_key = f"opendota:player_heroes:{clean_id}:{days}"
    if not force_refresh:
        cached = get_cache(cache_key)
        if cached is not None:
            return cached

    raw_stats = await _fetch_json(f"/players/{clean_id}/heroes", params={"date": days})
    stats = [
        {
            "hero_id": int(item["hero_id"]),
            "games": int(item.get("games", 0)),
            "win": int(item.get("win", 0)),
            "last_played": int(item.get("last_played", 0)),
        }
        for item in raw_stats
        if int(item.get("games", 0)) > 0
    ]
    set_cache(cache_key, stats, PLAYER_HEROES_TTL_SECONDS)
    return stats


async def get_hero_matchups(hero_id: int, force_refresh: bool = False) -> list[dict[str, Any]]:
    cache_key = f"opendota:matchups:{hero_id}"
    if not force_refresh:
        cached = get_cache(cache_key)
        if cached is not None:
            return cached

    raw_matchups = await _fetch_json(f"/heroes/{hero_id}/matchups")
    matchups = [
        {
            "hero_id": int(item["hero_id"]),
            "games_played": int(item.get("games_played", 0)),
            "wins": int(item.get("wins", 0)),
        }
        for item in raw_matchups
        if int(item.get("games_played", 0)) > 0
    ]
    set_cache(cache_key, matchups, MATCHUPS_TTL_SECONDS)
    return matchups
