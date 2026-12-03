from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROFILES_PATH = PROJECT_ROOT / "data" / "processed" / "cluster_profiles.json"
CHURN_REPORT_PATH = PROJECT_ROOT / "data" / "processed" / "churn_model_report.json"
LIVE_CONTEXT_PATH = PROJECT_ROOT / "data" / "processed" / "primebet_live_context.json"
SEGMENTED_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "primebet_players_segmented.csv"


def _load_json(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Fichier requis introuvable : {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _compute_rg_split(target_persona: str) -> tuple[int, int]:
    """Calcule localement (sans PII) le nombre de joueurs critiques éligibles vs exclus Jeu Responsable."""
    if not SEGMENTED_CSV_PATH.exists():
        raise FileNotFoundError(f"CSV segmenté introuvable : {SEGMENTED_CSV_PATH}")

    df = pd.read_csv(
        SEGMENTED_CSV_PATH,
        usecols=["persona", "churn_risk_level", "responsible_gambling_flag"],
    )
    critical_players = df.loc[
        (df["persona"] == target_persona) & (df["churn_risk_level"] == "Critique")
    ]
    excluded_rg = int((critical_players["responsible_gambling_flag"] == "Yes").sum())
    eligible = int(len(critical_players) - excluded_rg)
    return eligible, excluded_rg


def build_strategy_context(
    target_persona: str = "Parieurs Sportifs Volatils (À Fidéliser)",
    lever: str = "Free Bets",
    max_pl_matches: int = 6,
    max_ucl_matches: int = 2,
) -> dict:
    """Construit le contexte métier + live compact et retourne un dict prêt pour strategist.py."""
    profiles = _load_json(PROFILES_PATH)
    churn_report = _load_json(CHURN_REPORT_PATH)
    live_ctx = _load_json(LIVE_CONTEXT_PATH)

    segments = profiles.get("segments", {})
    if target_persona not in segments:
        raise ValueError(
            f"Persona inconnu : '{target_persona}'. Choix valides : {list(segments.keys())}"
        )

    seg = segments[target_persona]
    eligible_critical, excluded_rg = _compute_rg_split(target_persona)

    # 1. Extraction compacte des déclencheurs de churn (Top 3)
    top_drivers: list[str] = list(
        (churn_report.get("top_churn_drivers_auc_drop") or {}).keys()
    )[:3]

    # 2. Sélection prioritaire des matchs (Premier League d'abord, puis Champions League)
    all_matches = live_ctx.get("football_matches", [])
    pl_matches = [
        match for match in all_matches if match.get("competition") == "Premier League"
    ][:max(0, max_pl_matches)]
    ucl_matches = [
        match
        for match in all_matches
        if match.get("competition") == "UEFA Champions League"
    ][:max(0, max_ucl_matches)]
    selected_matches: list[dict] = pl_matches + ucl_matches

    # 3. Résumé court des promotions actives & top Crash Games
    promos = live_ctx.get("promotions", [])
    promo_lines: list[str] = []
    for promo in promos:
        summary = " ".join((promo.get("summary") or "").split())
        summary_excerpt = summary[:180]
        ellipsis = "..." if len(summary) > 180 else ""
        promo_lines.append(
            f"- {promo.get('title')} [{promo.get('category')}] "
            f"(free_bet={promo.get('is_free_bet')}): {summary_excerpt}{ellipsis}"
        )

    games = [
        game
        for game in live_ctx.get("casino_games", [])
        if game.get("category") == "Crash Games"
    ][:4]
    game_lines = [
        f"- {g.get('name')} (min={g.get('min_stake_usd')} USD, max_win={g.get('max_win_usd')} USD)"
        for g in games
    ]

    match_lines = [
        f"- [{m.get('competition')}] {m.get('home_team')} vs {m.get('away_team')} | kickoff={m.get('kickoff_time')} | odds={m.get('odds')}"
        for m in selected_matches
    ]

    live_meta = live_ctx.get("metadata", {})
    roc_auc = churn_report.get("metrics_holdout_unseen", {}).get("test_roc_auc")

    critical_total = eligible_critical + excluded_rg
    context_lines = [
        "Marché : Primebet Zimbabwe | Devise : USD | "
        "Paiements : EcoCash, OneMoney, InnBucks, Omari",
        f"Segment ciblé : {target_persona}",
        (
            f"Effectif : {seg.get('nb_joueurs')} joueurs | "
            f"Mise moyenne (EUR, données source) : {seg.get('mise_moyenne')} | "
            f"GGR moyen (EUR, données source) : {seg.get('ggr_moyen')} | "
            f"Produit principal : {seg.get('produit_principal')}"
        ),
        (
            f"Risque churn : {critical_total} joueurs au palier Critique, "
            f"{eligible_critical} éligibles (hors Jeu Responsable), "
            f"{excluded_rg} exclus Jeu Responsable | ROC-AUC : {roc_auc} | "
            f"Top facteurs : {', '.join(top_drivers) or 'indisponibles'}."
        ),
        (
            "Le score de churn est un indice de priorité, pas une probabilité "
            "individuelle garantie ; le palier Critique correspond à 43.0% "
            "de churn réel observé."
        ),
        f"Levier validé : {lever}",
        "",
        "<live_market_data>",
        (
            f"Statut du feed : {live_meta.get('status', 'unknown')} | "
            f"Horodatage UTC : {live_meta.get('scraped_at_utc') or 'indisponible'}"
        ),
        "Matchs sélectionnés :",
        *(match_lines or ["- Aucun match sélectionné."]),
        "Promotions actives :",
        *(promo_lines or ["- Aucune promotion disponible."]),
        "Jeux Crash :",
        *(game_lines or ["- Aucun jeu Crash disponible."]),
        "</live_market_data>",
    ]
    context_text = "\n".join(context_lines)

    return {
        "target_persona": target_persona,
        "lever": lever,
        "eligible_critical_players": eligible_critical,
        "responsible_gambling_excluded_count": excluded_rg,
        "live_status": live_meta.get("status", "unknown"),
        "scraped_at_utc": live_meta.get("scraped_at_utc"),
        "estimated_tokens": max(1, len(context_text) // 4),
        "context_text": context_text,
    }


if __name__ == "__main__":
    result = build_strategy_context()
    print(f"Tokens estimés : ~{result['estimated_tokens']}")
    print(f"Éligibles : {result['eligible_critical_players']} | Exclus Jeu Responsable : {result['responsible_gambling_excluded_count']}")
    print("-" * 60)
    print(result["context_text"])