from __future__ import annotations

import json
import logging
import subprocess
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CRAWLER_DIR = PROJECT_ROOT / "src" / "collector" / "primebet_crawler"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "primebet_live_context.json"


def _read_context_summary() -> dict:
    """Lit les métadonnées du fichier primebet_live_context.json s'il existe."""
    if not OUTPUT_PATH.exists():
        return {"status": "missing", "counts": {}, "scraped_at_utc": None}

    try:
        with open(OUTPUT_PATH, "r", encoding="utf-8") as f:
            payload = json.load(f)
        if not isinstance(payload, dict):
            return {"status": "invalid", "counts": {}, "scraped_at_utc": None}
        meta = payload.get("metadata", {})
        return {
            "status": meta.get("status", "unknown"),
            "counts": meta.get("counts", {}),
            "scraped_at_utc": meta.get("scraped_at_utc"),
        }
    except (json.JSONDecodeError, OSError):
        return {"status": "corrupted", "counts": {}, "scraped_at_utc": None}


def run_live_scrape(timeout: int = 90) -> dict:
    """Exécute le spider Scrapy dans un sous-processus isolé et retourne le statut."""
    if not (CRAWLER_DIR / "scrapy.cfg").exists():
        raise FileNotFoundError(f"Le fichier scrapy.cfg est introuvable dans {CRAWLER_DIR}")

    cmd = [sys.executable, "-m", "scrapy", "crawl", "primebet"]
    logger.info("Lancement du scraper Primebet...")

    try:
        result = subprocess.run(cmd, cwd=CRAWLER_DIR, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        logger.error("Timeout lors de la collecte (%ss)", timeout)
        summary = _read_context_summary()
        return {
            "ok": False,
            "is_live": False,
            "returncode": None,
            "status": summary["status"],
            "counts": summary["counts"],
            "scraped_at_utc": summary["scraped_at_utc"],
            "error": f"Timeout après {timeout}s",
            "stderr_tail": "",
        }


    summary = _read_context_summary()
    ok = result.returncode == 0 and summary["status"] in {"live", "cached_fallback"}

    if not ok:
        logger.error("Échec collecte (code=%s, status=%s)", result.returncode, summary["status"])
    elif summary["status"] == "cached_fallback":
        logger.warning("Collecte vide : mode cached_fallback activé.")
    else:
        logger.info("Collecte réussie : %s", summary["counts"])

    return {
        "ok": ok,
        "is_live": summary["status"] == "live",
        "returncode": result.returncode,
        "status": summary["status"],
        "counts": summary["counts"],
        "scraped_at_utc": summary["scraped_at_utc"],
        "error": None if ok else f"Collecte échouée (code={result.returncode}, status={summary['status']})",
        "stderr_tail": (result.stderr or "")[-500:],
    }


if __name__ == "__main__":
    outcome = run_live_scrape()
    print(json.dumps(outcome, indent=2, ensure_ascii=False))
    sys.exit(0 if outcome["ok"] else 1)