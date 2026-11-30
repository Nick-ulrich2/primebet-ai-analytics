# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html


# useful for handling different item types with a single interface
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from itemadapter import ItemAdapter

from primebet_crawler.items import (
    CasinoGameItem,
    FootballMatchItem,
    PromotionItem,
)

# Chemin absolu vers : primebet-ai-analytics/data/processed/primebet_live_context.json
PROJECT_ROOT = Path(__file__).resolve().parents[4]
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "primebet_live_context.json"


class PrimebetContextPipeline:
    def open_spider(self):
        self.promotions = []
        self.football_matches = []   
        self.casino_games = []

    def process_item(self, item):
        data = ItemAdapter(item).asdict()

        if isinstance(item, PromotionItem):
            self.promotions.append(data)    
        elif isinstance(item, FootballMatchItem):
            self.football_matches.append(data)
        elif isinstance(item, CasinoGameItem):
            self.casino_games.append(data)

        return item

    def close_spider(self):
        now_utc = datetime.now(timezone.utc).isoformat()
        total_items = (
            len(self.promotions) + len(self.football_matches) + len(self.casino_games)
        )

        if total_items > 0:
            self.football_matches.sort(key=lambda m: m.get("kickoff_time") or "")

            payload = {
                "metadata": {
                    "scraped_at_utc": now_utc,
                    "status": "live",
                    "counts": {
                        "promotions": len(self.promotions),
                        "football_matches": len(self.football_matches),
                        "casino_games": len(self.casino_games),
                    },
                },
                "promotions": self.promotions,
                "football_matches": self.football_matches,
                "casino_games": self.casino_games,
            }
            self._atomic_write(payload)
            return

        # Si 0 item collecté : on protège l'ancien fichier s'il existe
        if OUTPUT_PATH.exists():
            try:
                with open(OUTPUT_PATH, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                if isinstance(existing, dict):
                    existing.setdefault("metadata", {}).update({
                        "status": "cached_fallback",
                        "last_failed_attempt_utc": now_utc
                    })
                    self._atomic_write(existing)
                    return
            except (json.JSONDecodeError, OSError):
                pass

        # Sinon (0 item et pas d'ancien fichier valide)
        empty_payload = {
            "metadata": {
                "scraped_at_utc": now_utc,
                "status": "empty_error",
                "counts": {"promotions": 0, "football_matches": 0, "casino_games": 0},
            },
            "promotions": [],
            "football_matches": [],
            "casino_games": [],
        }
        self._atomic_write(empty_payload)

    def _atomic_write(self, payload: dict) -> None:
        OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = OUTPUT_PATH.with_suffix(".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)

        os.replace(tmp_path, OUTPUT_PATH)