"""Tests unitaires hors-ligne de la Phase 4 (Agent IA Stratège)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import ValidationError

from src.ai_strategist import client, strategist
from src.ai_strategist.context_builder import build_strategy_context
from src.ai_strategist.pdf_exporter import brief_to_pdf_bytes
from src.ai_strategist.schemas import CampaignKPIs, MarketingBrief, MatchRecommendation


def _sample_brief() -> MarketingBrief:
    return MarketingBrief(
        brief_title="Test Retention Brief",
        target_segment="Parieurs Sportifs Volatils (À Fidéliser)",
        eligible_critical_players=441,
        responsible_gambling_excluded_count=63,
        recommended_lever="Free Bets",
        campaign_objective="Prioritize critical tier reactivation.",
        featured_matches=[
            MatchRecommendation(
                match_label="Chelsea FC vs Crystal Palace",
                competition="Premier League",
                kickoff_time_utc="2026-12-02T19:30:00+00:00",
                suggested_odds_angle="1: 1.59, X: 4.5, 2: 5",
                promo_hook="Back Chelsea with a qualifying Free Bet.",
            )
        ],
        free_bet_mechanics=["Min stake 1 USD"],
        local_payment_integration=["EcoCash", "OneMoney", "InnBucks", "Omari"],
        operational_instructions=["Export eligible list manually for CRM."],
        compliance_guardrails=["Exclude all 63 Responsible Gambling accounts."],
        kpis=CampaignKPIs(
            primary_metric="7-day reactivation rate",
            target_horizon_days=7,
            success_criteria=["Zero RG-flagged contacts"],
        ),
    )


class TestPhase4Strategist(unittest.TestCase):
    def test_schema_rejects_empty_matches(self) -> None:
        data = _sample_brief().model_dump()
        data["featured_matches"] = []
        with self.assertRaises(ValidationError):
            MarketingBrief.model_validate(data)

    def test_context_builder_compact_and_no_pii(self) -> None:
        ctx = build_strategy_context()
        self.assertLess(ctx["estimated_tokens"], 1500)
        self.assertEqual(ctx["eligible_critical_players"], 441)
        self.assertEqual(ctx["responsible_gambling_excluded_count"], 63)
        self.assertNotIn("SUB-", ctx["context_text"])
        self.assertIn("<live_market_data>", ctx["context_text"])

    def test_cache_and_archive_avoid_second_api_call(self) -> None:
        sample = _sample_brief()
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_briefs = Path(tmpdir)
            with (
                patch.object(strategist, "BRIEFS_DIR", tmp_briefs),
                patch.object(
                    strategist,
                    "generate_structured_output",
                    return_value=(sample, "gemini-3.5-flash-lite"),
                ) as mock_gen,
            ):
                brief1, meta1 = strategist.generate_marketing_brief()
                self.assertEqual(mock_gen.call_count, 1)
                self.assertFalse(meta1["from_cache"])
                self.assertTrue(Path(meta1["json_path"]).exists())
                self.assertTrue(Path(meta1["md_path"]).exists())
                self.assertTrue(Path(meta1["pdf_path"]).exists())
                self.assertTrue(Path(meta1["pdf_path"]).read_bytes().startswith(b"%PDF-"))

                brief2, meta2 = strategist.generate_marketing_brief()
                self.assertEqual(mock_gen.call_count, 1)
                self.assertTrue(meta2["from_cache"])
                self.assertEqual(brief2.brief_title, brief1.brief_title)

                _, meta3 = strategist.generate_marketing_brief(force_refresh=True)
                self.assertEqual(mock_gen.call_count, 2)
                self.assertFalse(meta3["from_cache"])

    def test_pdf_exporter_escapes_xml_and_renders_valid_pdf(self) -> None:
        sample = _sample_brief().model_copy(
            update={
                "featured_matches": [
                    MatchRecommendation(
                        match_label="AFC Bournemouth vs Brighton & Hove Albion",
                        competition="Premier League",
                        kickoff_time_utc="2026-12-02T20:15:00+00:00",
                        suggested_odds_angle="1: 2.21, X: 3.55, 2: 3.15",
                        promo_hook="Use Free Bet < 5 USD > on matchday.",
                    )
                ]
            }
        )
        pdf_bytes = brief_to_pdf_bytes(
            sample,
            meta={"model_used": "gemini-3.5-flash-lite", "generated_at_utc": "2026-12-01T12:00:00+00:00"},
        )
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 2000)

    def test_client_prod_fallback_recovers_from_network_error(self) -> None:
        class MiniSchema(MatchRecommendation):
            pass

        valid_json = _sample_brief().featured_matches[0].model_dump_json()

        class FakeModels:
            def __init__(self) -> None:
                self.calls: list[str] = []

            def generate_content(self, model: str, contents: str, config: object):
                self.calls.append(model)
                if model == "gemini-4-hydrogen":
                    raise RuntimeError("Simulated ConnectError")
                return SimpleNamespace(text=valid_json)

        fake_client = SimpleNamespace(models=FakeModels())
        with (
            patch.object(
                client,
                "get_gemini_settings",
                return_value=(
                    "fake-key",
                    "gemini-3.5-flash-lite",
                    ["gemini-4-hydrogen", "gemini-3.8-flash"],
                ),
            ),
            patch.object(client.genai, "Client", return_value=fake_client),
            patch.object(client.time, "sleep"),
        ):
            parsed, used_model = client.generate_structured_output(
                user_prompt="ping",
                system_prompt="sys",
                response_schema=MiniSchema,
                use_prod_fallback=True,
            )

        self.assertEqual(used_model, "gemini-3.8-flash")
        self.assertEqual(parsed.competition, "Premier League")
        self.assertEqual(fake_client.models.calls, ["gemini-4-hydrogen", "gemini-3.8-flash"])


if __name__ == "__main__":
    unittest.main()
