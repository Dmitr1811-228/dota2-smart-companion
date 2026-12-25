from typing import Any

# Rough mapping from Dota 2 positions to OpenDota role tags.
POSITION_ROLE_HINTS: dict[str, set[str]] = {
    "pos1": {"Carry"},
    "pos2": {"Carry", "Nuker", "Escape"},
    "pos3": {"Durable", "Initiator"},
    "pos4": {"Support", "Disabler", "Initiator", "Nuker"},
    "pos5": {"Support", "Disabler"},
}

PRIOR_WINRATE = 0.50
PLAYER_PRIOR_GAMES = 8.0
MATCHUP_PRIOR_GAMES = 40.0
MIN_PLAYER_GAMES_DEFAULT = 3


def smoothed_winrate(wins: int, games: int, prior: float = PRIOR_WINRATE, strength: float = 8.0) -> float:
    """Bayesian-smoothed winrate to avoid overrating tiny sample sizes."""
    if games <= 0:
        return prior
    return (wins + prior * strength) / (games + strength)


def _role_matches(hero_roles: list[str], preferred_role: str) -> bool:
    if preferred_role == "any":
        return True
    hints = POSITION_ROLE_HINTS.get(preferred_role)
    if not hints:
        return True
    return bool(hints.intersection(hero_roles))


def recommend_heroes(
    heroes: list[dict[str, Any]],
    enemy_ids: list[int],
    ally_ids: list[int],
    matchups_by_enemy: dict[int, list[dict[str, Any]]],
    player_stats: list[dict[str, Any]] | None = None,
    preferred_role: str = "any",
    limit: int = 5,
    min_player_games: int = MIN_PLAYER_GAMES_DEFAULT,
) -> list[dict[str, Any]]:
    """Rank candidate heroes using enemy matchups and optional personal pool stats."""
    excluded = set(enemy_ids) | set(ally_ids)
    player_map = {int(row["hero_id"]): row for row in (player_stats or [])}

    # OpenDota /heroes/{enemy_id}/matchups returns enemy wins against candidate hero_id.
    enemy_wr_vs_candidate: dict[int, list[tuple[float, int]]] = {}
    for enemy_id in enemy_ids:
        for row in matchups_by_enemy.get(enemy_id, []):
            cand_id = int(row["hero_id"])
            games = int(row.get("games_played", 0))
            enemy_wins = int(row.get("wins", 0))
            if games <= 0:
                continue
            cand_wr = smoothed_winrate(games - enemy_wins, games, strength=MATCHUP_PRIOR_GAMES)
            enemy_wr_vs_candidate.setdefault(cand_id, []).append((cand_wr, enemy_id))

    hero_by_id = {int(h["id"]): h for h in heroes}
    has_player_pool = bool(player_map)
    results: list[dict[str, Any]] = []

    for hero in heroes:
        hero_id = int(hero["id"])
        if hero_id in excluded:
            continue
        if not _role_matches(hero.get("roles") or [], preferred_role):
            continue

        p_stat = player_map.get(hero_id)
        p_games = int(p_stat["games"]) if p_stat else 0
        p_wins = int(p_stat["win"]) if p_stat else 0

        if has_player_pool and p_games < min_player_games:
            continue

        matchup_entries = enemy_wr_vs_candidate.get(hero_id, [])
        if matchup_entries:
            avg_matchup_wr = sum(wr for wr, _ in matchup_entries) / len(matchup_entries)
        else:
            avg_matchup_wr = PRIOR_WINRATE

        matchup_delta = avg_matchup_wr - PRIOR_WINRATE
        personal_wr = smoothed_winrate(p_wins, p_games, strength=PLAYER_PRIOR_GAMES) if has_player_pool else None
        personal_delta = (personal_wr - PRIOR_WINRATE) if personal_wr is not None else 0.0

        # Blend matchup advantage with personal comfort.
        score = matchup_delta * 100.0 * (0.55 if has_player_pool else 1.0)
        if has_player_pool:
            score += personal_delta * 100.0 * 0.45
            score += min(p_games, 50) * 0.05  # mild confidence bonus for familiar picks

        good_against = [
            hero_by_id[eid]["localized_name"]
            for wr, eid in sorted(matchup_entries, key=lambda x: x[0], reverse=True)
            if wr >= 0.52 and eid in hero_by_id
        ][:3]

        results.append(
            {
                "hero_id": hero_id,
                "localized_name": hero["localized_name"],
                "short_name": hero["short_name"],
                "image_url": hero.get("image_url", ""),
                "roles": hero.get("roles", []),
                "score": round(score, 2),
                "matchup_winrate": round(avg_matchup_wr * 100.0, 1),
                "personal_games": p_games,
                "personal_winrate": round((p_wins / p_games) * 100.0, 1) if p_games > 0 else None,
                "good_against": good_against,
            }
        )

    results.sort(key=lambda item: item["score"], reverse=True)
    return results[: max(1, limit)]
