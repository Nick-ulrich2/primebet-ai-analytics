"""Tests unitaires de la Phase 5 (config, sécurité CSV, RG, auth et smoke test app)."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

import pandas as pd

from src import config
from src.dashboard import data_loader


class TestPhase5Dashboard(unittest.TestCase):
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

        for option in at.sidebar.radio[0].options:
            at.sidebar.radio[0].set_value(option).run()
            self.assertFalse(at.exception, f"Erreur sur l'écran {option}: {at.exception}")


if __name__ == "__main__":
    unittest.main()
