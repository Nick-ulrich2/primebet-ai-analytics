import json
import html
from datetime import datetime, timezone

import scrapy
from w3lib.html import remove_tags

from primebet_crawler.items import(
    PromotionItem, 
    FootballMatchItem, 
    CasinoGameItem
)


BASE_HEADERS={
    "Referer": "https://primebet.co.zw/",
    "Accept": "application/json",
    "X-Partner-Slug": "primebet",
    "Content-Type": "application/json; charset=UTF-8"
}

OUTCOME_MAP = {"1": "1", "2": "X", "3": "2"}


class PrimebetSpider(scrapy.Spider):
    name = "primebet"

    # 2. POINT D'ENTRÉE ASYNCHRONE 
    async def start(self):
        endpoints = [
            ("https://svc2.primezim.flexbet-software.com/v2/site_info/all?status=true&type=promotion&channel_id=7&lang=en", "sportcash:lVGRgTqiEprtO0JH0WfUkDKABmMMBBkCJ+cI295dehk=", self.parse_promotions),
            ("https://svc2.primezim.flexbet-software.com/v2/sport/sr:tournament:17/0/matches?channel_id=3&lang=en", "sportcash:HEUz7UMcxl5ZZrMxiG+qmdnHfARUp/7yErbTqbrPZXE=", self.parse_matches),
            ("https://svc2.primezim.flexbet-software.com/v2/sport/sr:tournament:7/0/matches?marketId=&channel_id=7&lang=en", "sportcash:FyHTqniD8KD/vPCZ2BpEoKTdWfJZdj84Q+6c7Okwhy8=", self.parse_matches),
            ("https://svc2.primezim.flexbet-software.com/eurovirtual/games?status=1&page=1&per_page=160&category=Crash%20Games&lang=en", None, self.parse_casino),
        ]
        
        for url, signature, callback in endpoints:
            req_headers = dict(BASE_HEADERS) 
            if signature:
                req_headers["Content-Signature"] = signature
            yield scrapy.Request(
                url=url,
                headers=req_headers,
                callback=callback,
                errback=self.handle_error,
            )

    # 3. PARSERS MÉTIER 
    def parse_promotions(self, response):
        data = response.json()

        for promo in data.get("data", []):
            raw_html = promo.get("description", "") or ""
            clean_text = " ".join(remove_tags(html.unescape(raw_html)).split())
            title = (promo.get("name") or "").strip()
            promo_text = f"{title} {clean_text}".lower()
            is_free_bet = "free bet" in promo_text or "freebet" in promo_text
            yield PromotionItem(
                title=title,
                category=self._classify_promo(title, clean_text),
                summary=clean_text,
                url="https://primebet.co.zw/promotions",
                is_free_bet=is_free_bet,
            )

    def parse_matches(self, response):
        data = response.json()
        for day in data:
            for match in day.get("matches", []):
                odds = {}
                for outcome in match.get("outcome", []):
                    if outcome.get("is_active", True):
                        label = OUTCOME_MAP.get(str(outcome.get("outcome_id")))
                        if label:
                            odds[label] = outcome.get("odds")

                info = match.get("info", {})
                raw_time = match.get("time")
                iso_date = (
                    datetime.fromtimestamp(raw_time / 1000, tz=timezone.utc).isoformat()
                    if raw_time
                    else None
                )

                yield FootballMatchItem(
                    competition=info.get("tournament", {}).get("name"),
                    home_team=info.get("teamhome", {}).get("name"),
                    away_team=info.get("teamaway", {}).get("name"),
                    kickoff_time=iso_date,
                    odds=odds,
                )

    def parse_casino(self, response):
        data = response.json()
        for game in data.get("data", {}).get("data", []):
            yield CasinoGameItem(
                name=game.get("game_name"),
                category=game.get("category") or "Crash Games",
                min_stake_usd=self._extract_usd(game.get("minimum_stake")),
                max_win_usd=self._extract_usd(game.get("maximum_win")),
                priority=game.get("priority")
            )

    # 4. UTILITAIRES DÉFENSIFS 
    def _extract_usd(self, raw_value):
        if not isinstance(raw_value, str):
            return None
        try:
            return json.loads(raw_value).get("USD")
        except (json.JSONDecodeError, TypeError, AttributeError):
            return None

    def handle_error(self, failure):
        self.logger.error(
            "Échec requête sur %s : %r",
            failure.request.url,
            failure.value,
        )

    def _classify_promo(self, title: str, summary: str) -> str:
        text = f"{title} {summary}".lower()
        if "free bet" in text or "freebet" in text:
            return "Free Bet"
        if "welcome" in text:
            return "Welcome"
        if "cashback" in text:
            return "Cashback"
        return "Other"