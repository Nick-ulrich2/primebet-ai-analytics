"""Tests unitaires de la Phase 5 (config, sécurité CSV, RG, auth et smoke test app)."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src import config
from src.collector import scheduler
from src.dashboard import data_loader


class TestPhase5Dashboard(unittest.TestCase):
    _prev_disable_auto: str | None = None

    @classmethod
    def setUpClass(cls) -> None:
        cls._prev_disable_auto = os.environ.get("PRIMEBET_DISABLE_AUTO_SCRAPE")
        os.environ["PRIMEBET_DISABLE_AUTO_SCRAPE"] = "1"

    @classmethod
    def tearDownClass(cls) -> None:
        if cls._prev_disable_auto is None:
            os.environ.pop("PRIMEBET_DISABLE_AUTO_SCRAPE", None)
        else:
            os.environ["PRIMEBET_DISABLE_AUTO_SCRAPE"] = cls._prev_disable_auto
    def test_config_market_and_palette(self) -> None:
        self.assertEqual(config.CURRENCY, "USD")
        self.assertEqual(config.RETRAINING_CADENCE, "Monthly")
        self.assertEqual(
            config.LOCAL_PAYMENTS, ["EcoCash", "OneMoney", "InnBucks", "Omari"]
        )
        self.assertTrue(config.LOGO_PATH.exists())
        self.assertEqual(config.BRAND_COLORS["amber"], "#ffa400")
        self.assertEqual(config.BRAND_COLORS["red"], "#e73f38")

    def test_csv_formula_injection_sanitization(self) -> None:
        raw_df = pd.DataFrame(
            [
                {
                    "user_id": "=CMD|'/C calc'!A0",
                    "persona_en": "+Volatile",
                    "risk_tier_en": "-Critical",
                    "churn_risk_score_pct": 81.3,
                    "satisfaction_score": 2.0,
                    "days_since_last_activity": 100,
                    "payment_failures": 1,
                    "payment_method": "@EcoCash",
                    "region": "Harare",
                    "avg_bet_amount_eur": 35.0,
                    "responsible_gambling_flag": "No",
                }
            ]
        )
        exported = data_loader.prepare_crm_export_df(raw_df)
        self.assertIn("priority_risk_index_pct", exported.columns)
        self.assertEqual(exported["player_id"].iloc[0], "'=CMD|'/C calc'!A0")
        self.assertEqual(exported["persona"].iloc[0], "'+Volatile")
        self.assertEqual(exported["risk_tier"].iloc[0], "'-Critical")
        self.assertEqual(exported["payment_rail"].iloc[0], "'@EcoCash")

    def test_is_feed_stale_detects_old_or_missing_timestamp(self) -> None:
        self.assertTrue(data_loader.is_feed_stale(None))
        self.assertTrue(data_loader.is_feed_stale("2020-01-01T00:00:00+00:00"))
        self.assertTrue(data_loader.is_feed_stale("not-a-date"))

    def test_verify_workspace_credentials_with_configured_passcode(self) -> None:
        with patch.dict(
            os.environ,
            {
                "APP_ACCESS_EMAIL": "foster@primebet.co.zw",
                "APP_ACCESS_PASSCODE": "SecretPass#2026",
            },
            clear=False,
        ):
            ok_good, _ = data_loader.verify_workspace_credentials(
                "foster@primebet.co.zw", "SecretPass#2026"
            )
            ok_bad, _ = data_loader.verify_workspace_credentials(
                "foster@primebet.co.zw", "wrong"
            )
            self.assertTrue(ok_good)
            self.assertFalse(ok_bad)

    def test_resolve_user_display_name_from_users_json_and_fallback(self) -> None:
        with patch.dict(
            os.environ,
            {"APP_USERS_JSON": '{"ulrich.nfoto@primebet.co.zw": {"name": "Ulrich Nfoto"}}'},
            clear=False,
        ):
            self.assertEqual(
                data_loader.resolve_user_display_name("Ulrich.Nfoto@primebet.co.zw"),
                "Ulrich Nfoto",
            )
            self.assertEqual(
                data_loader.resolve_user_display_name("jane_doe@example.com"),
                "Jane Doe",
            )

    def test_build_executive_overview_summary_is_data_driven(self) -> None:
        profiles = {
            "segments": {
                "Parieurs Sportifs Volatils (À Fidéliser)": {"joueurs_risque_critique": 300, "nb_joueurs": 1000},
                "VIP / High-Rollers à Sécuriser": {
                    "joueurs_risque_critique": 90,
                    "nb_joueurs": 500,
                    "part_risque_critique_pct": 18.0,
                },
            }
        }
        churn_report = {
            "holdout_risk_calibration": {
                "Faible": {"taux_churn_reel_pct": 5.0},
                "Modéré": {"taux_churn_reel_pct": 20.0},
                "Critique": {"taux_churn_reel_pct": 50.0},
            }
        }
        live_ctx = {
            "metadata": {"counts": {"promotions": 2, "casino_games": 2}},
            "football_matches": [
                {"competition": "Premier League", "odds": {"1": 2.0, "X": 3.2, "2": 3.5}},
                {"competition": "UEFA Champions League", "odds": {"1": 1.8, "X": 3.4, "2": 4.2}},
            ],
            "promotions": [
                {"category": "Cashback", "is_free_bet": False},
                {"category": "Welcome", "is_free_bet": True},
            ],
            "casino_games": [
                {"min_stake_usd": 0.25, "max_win_usd": 5000},
                {"min_stake_usd": 0.50, "max_win_usd": 25000},
            ],
        }
        briefs = [
            {
                "target_segment": "VIP / High-Rollers à Sécuriser",
                "lever": "VIP Cashback",
                "eligible_critical_players": 72,
                "responsible_gambling_excluded_count": 18,
                "anchor_competition": "UEFA Champions League",
            }
        ]
        summary = data_loader.build_executive_overview_summary(
            profiles=profiles,
            churn_report=churn_report,
            live_ctx=live_ctx,
            archived_briefs=briefs,
        )
        self.assertAlmostEqual(float(summary["lift_x"]), 10.0)
        self.assertIn("10.0x lift", str(summary["lift_badge"]))
        self.assertEqual(summary["casino_subtitle"], "$0.25 min · $25,000 max")
        self.assertIn("Cashback", str(summary["promotions_subtitle"]))
        self.assertIn("Free Bet", str(summary["promotions_subtitle"]))
        self.assertIn("VIP Cashback", str(summary["priority_message"]))
        self.assertIn("72 eligible VIP / High-Rollers", str(summary["priority_message"]))
        self.assertIn("UEFA Champions League", str(summary["priority_message"]))

        fallback_summary = data_loader.build_executive_overview_summary(
            profiles=profiles,
            churn_report=churn_report,
            live_ctx=live_ctx,
            archived_briefs=[],
        )
        self.assertIn("300 Volatile Sports Bettors", str(fallback_summary["priority_message"]))
        self.assertIn("90 VIP Critical", str(fallback_summary["priority_message"]))

    def test_app_and_views_import_cleanly(self) -> None:
        import app

        self.assertEqual(len(app.PAGES), 7)

    def test_streamlit_all_screens_render_without_exception(self) -> None:
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=15).run()
        self.assertFalse(at.exception)

        at.session_state["authenticated"] = True
        at.run()
        self.assertFalse(at.exception)

        for lang_code in ("en", "fr"):
            at.session_state["lang"] = lang_code
            at.run()
            self.assertFalse(at.exception, f"Erreur auth/overview ({lang_code}): {at.exception}")
            for option in at.sidebar.radio[0].options:
                at.sidebar.radio[0].set_value(option).run()
                self.assertFalse(at.exception, f"Erreur sur l'écran {option} ({lang_code}): {at.exception}")

    def test_language_switcher_toggles_between_en_and_fr(self) -> None:
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=15).run()
        self.assertEqual(at.session_state["lang"], "en")
        at.button(key="signin_lang_switch").click().run()
        self.assertEqual(at.session_state["lang"], "fr")
        at.session_state["authenticated"] = True
        at.run()
        at.button(key="sidebar_lang_switch").click().run()
        self.assertEqual(at.session_state["lang"], "en")

    def test_persona_card_action_buttons_navigate_and_preselect(self) -> None:
        from streamlit.testing.v1 import AppTest

        expected_personas = [
            "Parieurs Sportifs Fidèles",
            "Parieurs Sportifs Volatils (À Fidéliser)",
            "Passionnés Casino & Crash Games",
            "VIP / High-Rollers à Sécuriser",
        ]
        for idx, expected_key in enumerate(expected_personas):
            at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=15).run()
            at.session_state["authenticated"] = True
            at.run()
            at.sidebar.radio[0].set_value("personas").run()
            at.button(key=f"btn_go_churn_{idx}").click().run()
            self.assertFalse(at.exception, f"Erreur Churn btn_{idx}: {at.exception}")
            self.assertEqual(at.session_state["nav_page"], "churn")
            self.assertEqual(at.session_state["churn_persona_filter"], expected_key)

            at.sidebar.radio[0].set_value("personas").run()
            at.button(key=f"btn_go_brief_{idx}").click().run()
            self.assertFalse(at.exception, f"Erreur Brief btn_{idx}: {at.exception}")
            self.assertEqual(at.session_state["nav_page"], "strategist")
            self.assertEqual(at.session_state["ai_persona_select"], expected_key)

    def test_background_scheduler_runs_only_when_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir) / "live.json"
            self.assertTrue(scheduler.should_auto_scrape(tmp_path, max_age_hours=6.0))

            fresh_payload = {
                "metadata": {"scraped_at_utc": datetime.now(timezone.utc).isoformat()}
            }
            tmp_path.write_text(json.dumps(fresh_payload), encoding="utf-8")
            self.assertFalse(scheduler.should_auto_scrape(tmp_path, max_age_hours=6.0))
            called = []
            res_fresh = scheduler.run_scrape_if_due(
                output_path=tmp_path,
                max_age_hours=6.0,
                scrape_fn=lambda: called.append("ran") or {"ok": True},
            )
            self.assertIsNone(res_fresh)
            self.assertEqual(called, [])

            stale_payload = {"metadata": {"scraped_at_utc": "2020-01-01T00:00:00+00:00"}}
            tmp_path.write_text(json.dumps(stale_payload), encoding="utf-8")
            self.assertTrue(scheduler.should_auto_scrape(tmp_path, max_age_hours=6.0))
            res_stale = scheduler.run_scrape_if_due(
                output_path=tmp_path,
                max_age_hours=6.0,
                scrape_fn=lambda: called.append("ran") or {"ok": True},
            )
            self.assertEqual(res_stale, {"ok": True})
            self.assertEqual(called, ["ran"])
            self.assertFalse(scheduler.ensure_background_scrape_scheduler())

    def test_promo_details_button_opens_without_error(self) -> None:
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=15).run()
        at.session_state["authenticated"] = True
        at.run()
        at.sidebar.radio[0].set_value("live").run()
        at.button(key="btn_promo_details_0").click().run()
        self.assertFalse(at.exception, f"Erreur details promo: {at.exception}")


if __name__ == "__main__":
    unittest.main()
