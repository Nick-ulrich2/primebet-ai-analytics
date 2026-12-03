"""Chargement mis en cache, filtrage sécurisé et préparation des données pour Streamlit."""

from __future__ import annotations

import hmac
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

from src.config import (
    BONUS_COMPETITION,
    BRIEFS_DIR,
    CHURN_REPORT_PATH,
    CLUSTER_PROFILES_PATH,
    CURRENCY,
    DEFAULT_LEVER,
    LIVE_CONTEXT_PATH,
    PERSONA_LABELS_EN,
    PRIORITY_COMPETITION,
    RISK_LABELS_EN,
    SEGMENTED_CSV_PATH,
    get_secret,
)
from src.dashboard.i18n import get_lang, persona_label, t

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _load_json_safe(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


@st.cache_data(ttl=300)
def load_cluster_profiles() -> dict:
    """Charge le contrat JSON de segmentation K-Means."""
    return _load_json_safe(CLUSTER_PROFILES_PATH)


@st.cache_data(ttl=300)
def load_churn_report() -> dict:
    """Charge le rapport de validation sans fuite du modèle Churn."""
    return _load_json_safe(CHURN_REPORT_PATH)


@st.cache_data(ttl=60)
def _load_live_context_by_mtime(file_mtime: float) -> dict:
    """Cache les données marché indexées par timestamp de modification du fichier."""
    _ = file_mtime
    return _load_json_safe(LIVE_CONTEXT_PATH)


def load_live_context() -> dict:
    """Charge les données marché collectées en direct en invalidant dès que le fichier change."""
    try:
        mtime = LIVE_CONTEXT_PATH.stat().st_mtime if LIVE_CONTEXT_PATH.exists() else 0.0
    except OSError:
        mtime = 0.0
    return _load_live_context_by_mtime(mtime)


@st.cache_data(ttl=300)
def load_players_df() -> pd.DataFrame:
    """Charge la base segmentée et ajoute les libellés EN sans altérer les colonnes sources."""
    if not SEGMENTED_CSV_PATH.exists():
        return pd.DataFrame()
    df = pd.read_csv(SEGMENTED_CSV_PATH)
    if "persona" in df.columns:
        df["persona_en"] = df["persona"].map(lambda p: PERSONA_LABELS_EN.get(p, p))
    if "churn_risk_level" in df.columns:
        df["risk_tier_en"] = df["churn_risk_level"].map(lambda r: RISK_LABELS_EN.get(r, r))
    return df


@st.cache_data(ttl=60)
def list_archived_briefs() -> list[dict]:
    """Liste les cahiers des charges archivés du plus récent au plus ancien."""
    if not BRIEFS_DIR.exists():
        return []
    entries: list[dict] = []
    for json_file in sorted(BRIEFS_DIR.glob("*.json"), reverse=True):
        payload = _load_json_safe(json_file)
        brief = payload.get("brief", {})
        meta = payload.get("metadata", {})
        if not brief:
            continue
        featured = brief.get("featured_matches") or []
        anchor_comp = (
            featured[0].get("competition", "")
            if featured and isinstance(featured[0], dict)
            else ""
        )
        entries.append(
            {
                "stem": json_file.stem,
                "title": brief.get("brief_title", json_file.stem),
                "target_segment": brief.get("target_segment", ""),
                "lever": brief.get("recommended_lever", ""),
                "eligible_critical_players": brief.get("eligible_critical_players"),
                "responsible_gambling_excluded_count": brief.get(
                    "responsible_gambling_excluded_count"
                ),
                "anchor_competition": anchor_comp,
                "generated_at_utc": meta.get("generated_at_utc", ""),
                "model_used": meta.get("model_used", ""),
                "json_path": json_file,
                "md_path": json_file.with_suffix(".md"),
                "pdf_path": json_file.with_suffix(".pdf"),
            }
        )
    return entries


def clear_all_caches() -> None:
    """Vide les caches Streamlit après un refresh live ou la génération d'un brief."""
    st.cache_data.clear()


def sanitize_csv_cell(value: object) -> object:
    """Neutralise les formules Excel potentiellement dangereuses (CSV Injection)."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return f"'{value}"
    return value


def prepare_crm_export_df(df: pd.DataFrame) -> pd.DataFrame:
    """Prépare un export CRM propre (indice de priorité explicite, protégé contre CSV Injection)."""
    cols = [
        ("user_id", "player_id"),
        ("persona_en", "persona"),
        ("risk_tier_en", "risk_tier"),
        ("churn_risk_score_pct", "priority_risk_index_pct"),
        ("satisfaction_score", "satisfaction_score"),
        ("days_since_last_activity", "days_since_last_activity"),
        ("payment_failures", "payment_failures"),
        ("payment_method", "payment_rail"),
        ("region", "region"),
        ("avg_bet_amount_eur", "avg_bet_usd_ref"),
        ("responsible_gambling_flag", "responsible_gambling_flag"),
    ]
    available = [(src, dst) for src, dst in cols if src in df.columns]
    export_df = df[[src for src, _ in available]].copy()
    export_df.columns = [dst for _, dst in available]

    for col in export_df.select_dtypes(exclude=["number", "bool"]).columns:
        export_df[col] = export_df[col].map(sanitize_csv_cell)
    return export_df


def is_feed_stale(scraped_at_utc: str | None, max_age_hours: int = 24) -> bool:
    """Indique si le flux marché date de plus de `max_age_hours` heures."""
    if not scraped_at_utc:
        return True
    try:
        ts = datetime.fromisoformat(scraped_at_utc)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
        return age_hours > max_age_hours
    except ValueError:
        return True


def resolve_user_display_name(email: str, lang: str | None = None) -> str:
    """Résout le nom affiché depuis la configuration utilisateur ou l'adresse email."""
    clean_email = email.strip().lower()
    raw_users = get_secret("APP_USERS_JSON")
    if raw_users:
        try:
            users_map = json.loads(raw_users)
            if isinstance(users_map, dict) and clean_email in users_map:
                entry = users_map[clean_email]
                if isinstance(entry, dict) and entry.get("name"):
                    return str(entry["name"]).strip()
                if isinstance(entry, str) and entry.strip():
                    return entry.strip()
        except json.JSONDecodeError:
            pass

    configured_email = get_secret("APP_ACCESS_EMAIL").lower()
    configured_name = get_secret("APP_ACCESS_NAME")
    if configured_name and (not configured_email or clean_email == configured_email):
        return configured_name

    local_part = clean_email.split("@", 1)[0]
    parts = [p for p in local_part.replace(".", " ").replace("_", " ").replace("-", " ").split() if p]
    return " ".join(p.capitalize() for p in parts) or t("default_user_name", lang=lang)


def verify_workspace_credentials(email: str, passcode: str, lang: str | None = None) -> tuple[bool, str]:
    """Vérifie l'accès workspace de façon sécurisée (comparaison en temps constant)."""
    clean_email = email.strip().lower()
    if not clean_email or "@" not in clean_email:
        return False, t("auth_invalid_email", lang=lang)

    configured_email = get_secret("APP_ACCESS_EMAIL").lower()
    configured_passcode = get_secret("APP_ACCESS_PASSCODE")

    if not configured_passcode:
        # Mode démo local uniquement quand aucun passcode n'est configuré en secret
        if len(passcode.strip()) >= 4:
            return True, t("auth_demo_ok", lang=lang)
        return False, t("auth_invalid_creds", lang=lang)

    email_ok = True if not configured_email else hmac.compare_digest(clean_email, configured_email)
    pass_ok = hmac.compare_digest(passcode.strip(), configured_passcode)
    if email_ok and pass_ok:
        return True, t("auth_ok", lang=lang)
    return False, t("auth_bad_pair", lang=lang)


def _summarize_match_competitions(matches: list[dict], lang: str | None = None) -> tuple[dict[str, object], dict[str, object]]:
    """Extrait les deux compétitions principales et leurs marchés de cotes depuis le flux live."""
    comp_counts = Counter(m.get("competition") for m in matches if m.get("competition"))
    ordered = [name for name, _ in comp_counts.most_common()]

    primary_name = PRIORITY_COMPETITION if PRIORITY_COMPETITION in comp_counts else (ordered[0] if ordered else PRIORITY_COMPETITION)
    secondary_candidates = [c for c in ordered if c != primary_name]
    secondary_name = (
        BONUS_COMPETITION
        if BONUS_COMPETITION in comp_counts and BONUS_COMPETITION != primary_name
        else (secondary_candidates[0] if secondary_candidates else BONUS_COMPETITION)
    )

    total_matches = len(matches)

    def _build_comp(name: str, is_primary: bool) -> dict[str, object]:
        comp_matches = [m for m in matches if m.get("competition") == name]
        count = len(comp_matches)
        odds_keys = list((comp_matches[0].get("odds") or {}).keys()) if comp_matches else []
        odds_label = "/".join(odds_keys) if odds_keys else "1/X/2"
        if count == 0:
            subtitle = t("comp_no_matches", lang=lang)
        elif is_primary and total_matches > 0:
            share_pct = round(100.0 * count / total_matches)
            subtitle = t(
                "comp_primary_sub",
                lang=lang,
                share_pct=share_pct,
                total_matches=total_matches,
                odds_label=odds_label,
            )
        else:
            subtitle = t("comp_secondary_sub", lang=lang, odds_label=odds_label)
        return {"name": name, "count": count, "subtitle": subtitle}

    return _build_comp(primary_name, True), _build_comp(secondary_name, False)


def _summarize_promotions_and_casino(live_ctx: dict, lang: str | None = None) -> dict[str, str | int]:
    """Résume dynamiquement les promotions actives et les limites réelles des jeux Crash."""
    counts = live_ctx.get("metadata", {}).get("counts", {})
    promotions = live_ctx.get("promotions", [])
    casino_games = live_ctx.get("casino_games", [])

    categories: list[str] = []
    for promo in promotions:
        cat = str(promo.get("category") or "").strip()
        if cat and cat not in categories:
            categories.append(cat)
    if any(promo.get("is_free_bet") for promo in promotions) and "Free Bet" not in categories:
        categories.append("Free Bet")
    promo_subtitle = ", ".join(categories[:4]) if categories else t("promos_empty_sub", lang=lang)

    min_stakes = [float(g["min_stake_usd"]) for g in casino_games if g.get("min_stake_usd") is not None]
    max_wins = [float(g["max_win_usd"]) for g in casino_games if g.get("max_win_usd") is not None]
    if min_stakes and max_wins:
        casino_subtitle = t("casino_limits_sub", lang=lang, min_stake=min(min_stakes), max_win=max(max_wins))
    else:
        casino_subtitle = t("casino_empty_sub", lang=lang)

    return {
        "promotions_count": int(counts.get("promotions", len(promotions))),
        "promotions_subtitle": promo_subtitle,
        "casino_count": int(counts.get("casino_games", len(casino_games))),
        "casino_subtitle": casino_subtitle,
    }


def build_executive_overview_summary(
    profiles: dict,
    churn_report: dict,
    live_ctx: dict,
    archived_briefs: list[dict] | None = None,
    lang: str | None = None,
) -> dict[str, object]:
    """Calcule l'ensemble des KPI, sous-titres marché et priorités exécutives depuis les données."""
    active_lang = lang or get_lang()
    segments = profiles.get("segments", {})
    calibration = churn_report.get("holdout_risk_calibration", {})

    low_rate = float(calibration.get("Faible", {}).get("taux_churn_reel_pct", 0.0))
    mod_rate = float(calibration.get("Modéré", {}).get("taux_churn_reel_pct", 0.0))
    crit_rate = float(calibration.get("Critique", {}).get("taux_churn_reel_pct", 0.0))
    lift_x = (crit_rate / low_rate) if low_rate > 0 else 0.0
    lift_badge = (
        t("kpi_crit_badge_lift", lang=active_lang, crit_rate=crit_rate, lift_x=lift_x)
        if lift_x > 0
        else t("kpi_crit_badge_nolift", lang=active_lang, crit_rate=crit_rate)
    )

    ranked_segments = sorted(
        segments.items(),
        key=lambda item: int(item[1].get("joueurs_risque_critique", 0)),
        reverse=True,
    )
    top_seg_key, top_seg = ranked_segments[0] if ranked_segments else ("", {})
    top_seg_label = persona_label(top_seg_key, lang=active_lang) if top_seg_key else "Top Cohort"
    top_critical = int(top_seg.get("joueurs_risque_critique", 0))
    total_critical = sum(int(s.get("joueurs_risque_critique", 0)) for s in segments.values())

    vip_seg = segments.get("VIP / High-Rollers à Sécuriser", {})
    vip_critical = int(vip_seg.get("joueurs_risque_critique", 0))
    vip_total = int(vip_seg.get("nb_joueurs", 0))
    vip_crit_pct = float(vip_seg.get("part_risque_critique_pct", 0.0))

    matches = live_ctx.get("football_matches", [])
    primary_comp, secondary_comp = _summarize_match_competitions(matches, lang=active_lang)
    market_extra = _summarize_promotions_and_casino(live_ctx, lang=active_lang)

    latest_brief = (archived_briefs or [None])[0]
    active_lever = (latest_brief or {}).get("lever") or DEFAULT_LEVER

    vip_tail = t("vip_tail", lang=active_lang, vip_critical=vip_critical) if vip_critical > 0 else ""

    if latest_brief:
        brief_seg_key = latest_brief.get("target_segment") or top_seg_key
        brief_seg_label = persona_label(brief_seg_key, lang=active_lang) if brief_seg_key else top_seg_label
        eligible = latest_brief.get("eligible_critical_players")
        rg_excl = latest_brief.get("responsible_gambling_excluded_count")
        anchor_comp = latest_brief.get("anchor_competition") or primary_comp["name"]
        if eligible is not None and rg_excl is not None:
            cohort_phrase = t(
                "cohort_eligible_rg",
                lang=active_lang,
                eligible=int(eligible),
                seg_label=brief_seg_label,
                rg_excl=int(rg_excl),
            )
        elif eligible is not None:
            cohort_phrase = t(
                "cohort_eligible_only",
                lang=active_lang,
                eligible=int(eligible),
                seg_label=brief_seg_label,
            )
        else:
            cohort_phrase = t(
                "cohort_fallback",
                lang=active_lang,
                top_critical=top_critical,
                seg_label=brief_seg_label,
            )
        tail = "" if brief_seg_key == "VIP / High-Rollers à Sécuriser" else vip_tail
        priority_message = t(
            "priority_with_brief",
            lang=active_lang,
            lever=active_lever,
            currency=CURRENCY,
            cohort_phrase=cohort_phrase,
            anchor_comp=anchor_comp,
            tail=tail,
        )
    else:
        tail = "" if top_seg_key == "VIP / High-Rollers à Sécuriser" else vip_tail
        priority_message = t(
            "priority_no_brief",
            lang=active_lang,
            top_critical=top_critical,
            top_seg_label=top_seg_label,
            lever=active_lever,
            currency=CURRENCY,
            comp_name=primary_comp["name"],
            comp_count=primary_comp["count"],
            tail=tail,
        )

    return {
        "total_critical": total_critical,
        "low_rate": low_rate,
        "mod_rate": mod_rate,
        "crit_rate": crit_rate,
        "lift_x": lift_x,
        "lift_badge": lift_badge,
        "top_seg_label": top_seg_label,
        "top_critical": top_critical,
        "active_lever": active_lever,
        "vip_critical": vip_critical,
        "vip_total": vip_total,
        "vip_crit_pct": vip_crit_pct,
        "primary_comp": primary_comp,
        "secondary_comp": secondary_comp,
        **market_extra,
        "priority_message": priority_message,
    }
