"""Planificateur léger en arrière-plan pour la collecte marché Primebet."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from src.collector.run_scraper import OUTPUT_PATH, run_live_scrape

logger = logging.getLogger(__name__)

_scheduler_lock = threading.Lock()
_scrape_lock = threading.Lock()
_scheduler_started = False


def get_auto_scrape_hours(default: float = 6.0) -> float:
    """Lit la fréquence cible de rafraîchissement (en heures) depuis l'environnement."""
    raw = os.getenv("PRIMEBET_AUTO_SCRAPE_HOURS", "").strip()
    if not raw:
        return default
    try:
        hours = float(raw)
        return hours if hours > 0 else default
    except ValueError:
        return default


def should_auto_scrape(
    output_path: Path = OUTPUT_PATH,
    max_age_hours: float | None = None,
) -> bool:
    """Retourne True si le fichier marché est absent, invalide ou plus vieux que `max_age_hours`."""
    threshold_hours = max_age_hours if max_age_hours is not None else get_auto_scrape_hours()
    if not output_path.exists():
        return True
    try:
        payload = json.loads(output_path.read_text(encoding="utf-8"))
        scraped_at = (payload.get("metadata") or {}).get("scraped_at_utc")
        if not scraped_at:
            return True
        ts = datetime.fromisoformat(str(scraped_at))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
        return age_hours >= threshold_hours
    except (OSError, json.JSONDecodeError, ValueError, TypeError):
        return True


def run_scrape_if_due(
    output_path: Path = OUTPUT_PATH,
    max_age_hours: float | None = None,
    scrape_fn=run_live_scrape,
) -> dict | None:
    """Exécute la collecte de façon thread-safe uniquement si les données sont expirées."""
    if not should_auto_scrape(output_path=output_path, max_age_hours=max_age_hours):
        return None
    if not _scrape_lock.acquire(blocking=False):
        return None
    try:
        if not should_auto_scrape(output_path=output_path, max_age_hours=max_age_hours):
            return None
        logger.info("Collecte automatique en arrière-plan déclenchée.")
        return scrape_fn()
    except Exception:
        logger.exception("Erreur lors de la collecte automatique en arrière-plan.")
        return None
    finally:
        _scrape_lock.release()


def ensure_background_scrape_scheduler(
    check_interval_seconds: int = 300,
    max_age_hours: float | None = None,
) -> bool:
    """Démarre au plus un thread daemon pour rafraîchir le flux marché en continu."""
    global _scheduler_started
    if os.getenv("PRIMEBET_DISABLE_AUTO_SCRAPE", "").strip() == "1":
        return False

    with _scheduler_lock:
        if _scheduler_started:
            return False
        _scheduler_started = True

        def _worker() -> None:
            while True:
                run_scrape_if_due(max_age_hours=max_age_hours)
                time.sleep(max(30, check_interval_seconds))

        thread = threading.Thread(
            target=_worker,
            name="primebet-live-scraper-scheduler",
            daemon=True,
        )
        thread.start()
        return True
