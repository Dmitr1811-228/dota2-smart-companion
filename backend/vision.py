import difflib
import json
import re
from typing import Any

COMMON_ALIASES: dict[str, str] = {
    "am": "anti mage",
    "cm": "crystal maiden",
    "es": "earthshaker",
    "lc": "legion commander",
    "mk": "monkey king",
    "np": "natures prophet",
    "od": "outworld destroyer",
    "pa": "phantom assassin",
    "pl": "phantom lancer",
    "qop": "queen of pain",
    "sb": "spirit breaker",
    "sf": "shadow fiend",
    "ta": "templar assassin",
    "wk": "wraith king",
    "wr": "windranger",
}

DRAFT_PROMPT = (
    "You are looking at a screenshot or phone photo of a Dota 2 draft screen. "
    "Identify all picked heroes for both teams (Radiant on the left/top, Dire on the right/bottom). "
    "Ignore banned heroes and empty slots. "
    "Return ONLY valid JSON with this exact shape: "
    '{"radiant": ["Hero Name"], "dire": ["Hero Name"], "notes": "short note or empty string"}. '
    "Use official English Dota 2 hero names."
)


class VisionConfigError(RuntimeError):
    """Raised when Gemini API is not configured."""


def normalize_hero_label(value: str) -> str:
    cleaned = value.lower().replace("'", "").replace("-", " ").replace("_", " ")
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_json_object(raw_text: str) -> dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Empty response from vision model")

    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    elif not text.startswith("{"):
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]

    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Vision response JSON must be an object")
    return data


def match_heroes(
    raw_names: list[str],
    catalog: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    lookup: dict[str, dict[str, Any]] = {}
    for hero in catalog:
        lookup[normalize_hero_label(hero.get("localized_name", ""))] = hero
        short_name = hero.get("short_name", "")
        if short_name:
            lookup[normalize_hero_label(short_name)] = hero

    keys = [k for k in lookup.keys() if k]
    matched: list[dict[str, Any]] = []
    unmatched: list[str] = []
    seen_ids: set[int] = set()

    for raw in raw_names:
        if not isinstance(raw, str) or not raw.strip():
            continue
        norm = normalize_hero_label(raw)
        norm = COMMON_ALIASES.get(norm, norm)
        hero = lookup.get(norm)
        if hero is None:
            close = difflib.get_close_matches(norm, keys, n=1, cutoff=0.72)
            if close:
                hero = lookup[close[0]]

        if hero is None:
            unmatched.append(raw.strip())
            continue

        hero_id = int(hero["id"])
        if hero_id in seen_ids:
            continue
        seen_ids.add(hero_id)
        matched.append(
            {
                "hero_id": hero_id,
                "localized_name": hero["localized_name"],
                "short_name": hero.get("short_name", ""),
                "image_url": hero.get("image_url", ""),
            }
        )

    return matched, unmatched


def recognize_draft_image(
    image_bytes: bytes,
    mime_type: str,
    catalog: list[dict[str, Any]],
) -> dict[str, Any]:
    from config import GEMINI_API_KEY, GEMINI_MODEL

    if not GEMINI_API_KEY:
        raise VisionConfigError("GEMINI_API_KEY is not configured in .env")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=GEMINI_API_KEY)
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            DRAFT_PROMPT,
        ],
    )

    parsed = extract_json_object(getattr(response, "text", "") or "")
    radiant_raw = parsed.get("radiant") if isinstance(parsed.get("radiant"), list) else []
    dire_raw = parsed.get("dire") if isinstance(parsed.get("dire"), list) else []
    notes = str(parsed.get("notes", "")).strip()

    radiant, radiant_unmatched = match_heroes(radiant_raw, catalog)
    dire, dire_unmatched = match_heroes(dire_raw, catalog)

    return {
        "model": GEMINI_MODEL,
        "radiant": radiant,
        "dire": dire,
        "unmatched": radiant_unmatched + dire_unmatched,
        "notes": notes,
    }
