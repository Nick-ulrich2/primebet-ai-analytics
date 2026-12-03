"""Configuration centralisée de Primebet AI Analytics (chemins, marché, charte & secrets)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Chemins données, modèles et ressources
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SEGMENTED_CSV_PATH = DATA_PROCESSED_DIR / "primebet_players_segmented.csv"
CLUSTER_PROFILES_PATH = DATA_PROCESSED_DIR / "cluster_profiles.json"
CHURN_REPORT_PATH = DATA_PROCESSED_DIR / "churn_model_report.json"
LIVE_CONTEXT_PATH = DATA_PROCESSED_DIR / "primebet_live_context.json"
BRIEFS_DIR = DATA_PROCESSED_DIR / "briefs"
LOGO_PATH = PROJECT_ROOT / "assets" / "logo.png"

# Contexte métier Primebet Zimbabwe
MARKET_NAME = "Primebet Zimbabwe"
MARKET_DOMAIN = "primebet.co.zw"
CURRENCY = "USD"
LOCAL_PAYMENTS = ["EcoCash", "OneMoney", "InnBucks", "Omari"]
PRIORITY_COMPETITION = "Premier League"
BONUS_COMPETITION = "UEFA Champions League"
RETRAINING_CADENCE = "Monthly"
DEFAULT_LEVER = "Free Bets"

# Palette officielle extraite du logo FlexBet (#b10036 / #18181b)
BRAND_COLORS = {
    "amber": "#18181b",
    "amber_dark": "#8a002a",
    "amber_soft": "#fdf2f5",
    "red": "#b10036",
    "red_dark": "#8a002a",
    "red_soft": "#fdf2f5",
    "ink": "#18181b",
    "muted": "#52525b",
    "bg": "#fafaf9",
    "surface": "#ffffff",
    "border": "#e4e4e7",
    "risk_low": "#16a34a",
    "risk_moderate": "#71717a",
    "risk_critical": "#b10036",
}

# Correspondances d'affichage anglais pour la direction marketing
PERSONA_LABELS_EN = {
    "Parieurs Sportifs Fidèles": "Loyal Sports Bettors",
    "Parieurs Sportifs Volatils (À Fidéliser)": "Volatile Sports Bettors",
    "Passionnés Casino & Crash Games": "Casino & Crash Passionates",
    "VIP / High-Rollers à Sécuriser": "VIP / High-Rollers",
}

RISK_LABELS_EN = {
    "Faible": "Low",
    "Modéré": "Moderate",
    "Critique": "Critical",
}


def get_secret(key: str, default: str = "") -> str:
    """Lit un secret depuis l'environnement (.env) puis st.secrets si disponible."""
    load_dotenv()
    val = os.getenv(key, "").strip()
    if val:
        return val

    try:
        import streamlit as st

        secret_val = st.secrets.get(key, "")
        if secret_val:
            return str(secret_val).strip()
    except Exception:
        pass

    return default
