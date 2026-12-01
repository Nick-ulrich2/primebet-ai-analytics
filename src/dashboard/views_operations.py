"""Écrans opérationnels 4 à 7 du Dashboard Primebet AI Analytics."""

from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import streamlit as st

from src.ai_strategist.pdf_exporter import brief_to_pdf_bytes
from src.ai_strategist.strategist import brief_to_markdown, generate_marketing_brief
from src.collector.run_scraper import run_live_scrape
from src.config import (
    BONUS_COMPETITION,
    CURRENCY,
    LOCAL_PAYMENTS,
    MARKET_DOMAIN,
    PERSONA_LABELS_EN,
    PRIORITY_COMPETITION,
    RETRAINING_CADENCE,
)
from src.dashboard.data_loader import (
    clear_all_caches,
    is_feed_stale,
    list_archived_briefs,
    load_churn_report,
    load_cluster_profiles,
    load_live_context,
)
from src.dashboard.styles import render_kpi_card, render_page_header


def render_live_market_feed() -> None:
    """Écran 4 — Veille marché en direct (Scrapy) avec Refresh isolé et fallback."""
    live_ctx = load_live_context()
    meta = live_ctx.get("metadata", {})
    status = meta.get("status", "missing")
    scraped_at = meta.get("scraped_at_utc")
    counts = meta.get("counts", {})
    stale = is_feed_stale(scraped_at)

    h_col, btn_col = st.columns([3, 1])
    with h_col:
        render_page_header(
            f"Live Market Intelligence · {MARKET_DOMAIN}",
            "Live Market Feed",
            f"Last Sync: {(scraped_at or 'Never')[:19].replace('T', ' ')} UTC · Status: {status.upper()}",
        )
    with btn_col:
        st.markdown("<div style='height:1.1rem;'></div>", unsafe_allow_html=True)
        if st.button(":material/refresh: Refresh Live Feed", type="primary", width="stretch"):
            with st.spinner("Refreshing live market data..."):
                res = run_live_scrape()
            clear_all_caches()
            if res.get("is_live"):
                st.success(f"Live refresh succeeded: {res.get('counts')}")
                st.rerun()
            elif res.get("ok"):
                st.warning("Network issue during refresh — displaying CACHED FALLBACK.")
                st.rerun()
            else:
                st.error(f"Refresh failed: {res.get('error') or 'Unknown error'}")

    is_fresh_live = status == "live" and not stale
    tone = "live-pulse" if is_fresh_live else ("live" if status == "live" else "amber")
    badge_text = "LIVE" if status == "live" else status.upper()
    if stale and status == "live":
        badge_text = "LIVE (STALE >24H)"
    dot_html = "<span class='pb-live-dot'></span>" if status == "live" else ""
    st.markdown(f"<span class='pb-pill {tone}'>{dot_html}Market Feed: {html.escape(badge_text)}</span>", unsafe_allow_html=True)

    matches = live_ctx.get("football_matches", [])
    promos = live_ctx.get("promotions", [])
    games = live_ctx.get("casino_games", [])

    pl_count = sum(1 for m in matches if m.get("competition") == PRIORITY_COMPETITION)
    ucl_count = sum(1 for m in matches if m.get("competition") == BONUS_COMPETITION)

    tab_odds, tab_promos, tab_crash = st.tabs(
        [
            f":material/sports_soccer: Football Odds: PL ({pl_count}) & UCL ({ucl_count})",
            f":material/redeem: Promotions ({counts.get('promotions', len(promos))})",
            f":material/rocket_launch: Crash Games ({counts.get('casino_games', len(games))} · {CURRENCY})",
        ]
    )

    with tab_odds:
        comp_filter = st.radio(
            "Competition",
            ["All", PRIORITY_COMPETITION, BONUS_COMPETITION],
            horizontal=True,
        )
        rows = []
        for m in matches:
            comp = m.get("competition", "")
            if comp_filter != "All" and comp != comp_filter:
                continue
            odds = m.get("odds") or {}
            rows.append(
                {
                    "Competition": comp,
                    "Fixture": f"{m.get('home_team')} vs {m.get('away_team')}",
                    "Kickoff (UTC)": str(m.get("kickoff_time", ""))[:16].replace("T", " "),
                    "1 (Home)": odds.get("1"),
                    "X (Draw)": odds.get("X"),
                    "2 (Away)": odds.get("2"),
                }
            )
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    with tab_promos:
        cols = st.columns(3)
        for idx, p in enumerate(promos):
            with cols[idx % 3]:
                fb_tag = "<span class='pb-pill amber'>FREE BET</span>" if p.get("is_free_bet") else "<span class='pb-pill'>PROMO</span>"
                summary = str(p.get("summary", ""))[:220]
                st.markdown(
                    f"""
                    <div class="pb-card">
                      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.4rem;">
                        <strong>{html.escape(str(p.get('title', '')))}</strong>
                        {fb_tag}
                      </div>
                      <div style="font-size:0.82rem; color:#52525b;">{html.escape(summary)}...</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with tab_crash:
        if games:
            crash_df = pd.DataFrame(games)[["name", "category", "min_stake_usd", "max_win_usd", "priority"]]
            st.dataframe(crash_df, width="stretch", hide_index=True)
        else:
            st.info("No Crash Games available in current feed.")


def render_ai_strategist() -> None:
    """Écran 5 — Générateur de cahiers des charges IA, cache & export PDF/Markdown."""
    render_page_header(
        "Decision-Support Co-Pilot · Zero Auto-Dispatch",
        "AI Marketing Strategist",
        "Structured Marketing Briefs grounded in Churn priority rankings & Live Market feed",
    )

    st.warning(
        "**Strict Advisory Mode:** This AI agent **never sends campaigns automatically**. It outputs structured Marketing Briefs while leaving **100% creative & operational control** to Mr. Foster's team.",
        icon=":material/shield:",
    )

    persona_keys = list(PERSONA_LABELS_EN.keys())
    c1, c2 = st.columns(2)
    selected_persona = c1.selectbox(
        "Target Segment",
        persona_keys,
        index=persona_keys.index("Parieurs Sportifs Volatils (À Fidéliser)"),
        format_func=lambda k: f"{PERSONA_LABELS_EN.get(k, k)} ({k})",
    )
    selected_lever = c2.selectbox(
        "Retention Lever",
        ["Free Bets", "Cashback Freebet", "VIP High-Touch Retention"],
    )

    o1, o2, o3 = st.columns([1.4, 1.2, 1.4])
    use_prod_chain = o1.checkbox(
        "Production Model Chain (Gemini 4 Hydrogen → 3.8 Flash → 3.5 Flash Lite)",
        value=True,
    )
    force_refresh = o2.checkbox("Bypass Brief Cache (New API Call)", value=False)
    generate_clicked = o3.button(":material/auto_awesome: Generate Marketing Brief", type="primary", width="stretch")

    if generate_clicked:
        with st.spinner("Building anonymized context and generating Marketing Brief..."):
            try:
                brief, meta = generate_marketing_brief(
                    target_persona=selected_persona,
                    lever=selected_lever,
                    use_prod_fallback=use_prod_chain,
                    force_refresh=force_refresh,
                )
                st.session_state["active_brief"] = brief
                st.session_state["active_brief_meta"] = meta
                clear_all_caches()
            except Exception as exc:
                st.error(f"Brief generation failed: {type(exc).__name__} — check your GEMINI_API_KEY and network.")

    brief = st.session_state.get("active_brief")
    meta = st.session_state.get("active_brief_meta", {})

    if brief is not None:
        source_label = "CACHED ARCHIVE" if meta.get("from_cache") else f"GENERATED ({meta.get('model_used', 'gemini')})"
        st.success(f"Active Brief: **{brief.brief_title}** · Source: `{source_label}`")

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_kpi_card("Eligible Critical", str(brief.eligible_critical_players), "Out of RG filter", "amber")
        with m2:
            render_kpi_card("Excluded (RG)", str(brief.responsible_gambling_excluded_count), "Compliance protected", "red")
        with m3:
            render_kpi_card("KPI Horizon", f"{brief.kpis.target_horizon_days} days", "Post-campaign window", "ink")
        with m4:
            render_kpi_card("Featured Matches", str(len(brief.featured_matches)), "Live Market feed", "ink")

        md_text = brief_to_markdown(brief, meta)
        pdf_bytes = brief_to_pdf_bytes(brief=brief, meta=meta)

        dl1, dl2 = st.columns(2)
        dl1.download_button(
            ":material/picture_as_pdf: Download Executive Brief (.pdf · Formatted)",
            data=pdf_bytes,
            file_name="primebet_marketing_brief.pdf",
            mime="application/pdf",
            type="primary",
            width="stretch",
        )
        dl2.download_button(
            ":material/download: Export Marketing Brief (.md)",
            data=md_text.encode("utf-8"),
            file_name="primebet_marketing_brief.md",
            mime="text/markdown",
            width="stretch",
        )

        with st.container(border=True):
            st.markdown(md_text)

    with st.expander(":material/history: Archived Briefs History"):
        archived = list_archived_briefs()
        if not archived:
            st.caption("No archived briefs yet in `data/processed/briefs/`.")
        for item in archived[:10]:
            row_a, row_b, row_c = st.columns([3, 1, 1])
            row_a.markdown(
                f"**{item['title']}**  \n<small>{item['target_segment']} · {item['lever']} · Model: `{item['model_used']}`</small>",
                unsafe_allow_html=True,
            )
            md_path: Path = item["md_path"]
            pdf_path: Path = item["pdf_path"]
            if md_path.exists():
                row_b.download_button(
                    ".md",
                    data=md_path.read_bytes(),
                    file_name=md_path.name,
                    mime="text/markdown",
                    key=f"dl_md_{item['stem']}",
                    width="stretch",
                )
            if pdf_path.exists():
                row_c.download_button(
                    ".pdf",
                    data=pdf_path.read_bytes(),
                    file_name=pdf_path.name,
                    mime="application/pdf",
                    key=f"dl_pdf_{item['stem']}",
                    width="stretch",
                )


def render_mlops_loop() -> None:
    """Écran 6 — Santé des modèles, verrou anti-simulation & cadence mensuelle."""
    profiles = load_cluster_profiles()
    churn_report = load_churn_report()

    roc_auc = churn_report.get("metrics_holdout_unseen", {}).get("test_roc_auc", 0.0)
    silhouette = profiles.get("_metadata", {}).get("silhouette_score", 0.0)
    dataset = churn_report.get("dataset", {})
    unique_train = int(dataset.get("unique_profiles_for_training", 0))
    total_scored = int(dataset.get("total_scored_players", 0))
    top_drivers = list(churn_report.get("top_churn_drivers_auc_drop", {}).keys())[:3]
    calibration = churn_report.get("holdout_risk_calibration", {})

    render_page_header(
        "Model Governance · Production Gate",
        "MLOps & Continuous Loop",
        f"Strict anti-simulation retraining policy · Locked {RETRAINING_CADENCE} schedule",
    )

    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card("Churn Holdout ROC-AUC", f"{roc_auc:.4f}", "HistGradientBoosting (balanced)", "red", "red")
    with k2:
        render_kpi_card("K-Means Silhouette", f"{silhouette:.4f}", "4 Behavioral Personas", "amber", "amber")
    with k3:
        render_kpi_card("Train / Scored Cohort", f"{unique_train:,} / {total_scored:,}", "Unique / Active Players", "ink", "live")

    st.markdown("<div style='height:0.4rem;'></div>", unsafe_allow_html=True)
    st.error(
        "**DATA INTEGRITY LOCK ACTIVE — SIMULATED DATA REJECTED:** Continuous retraining is strictly restricted to **verified post-campaign field data** from Primebet Zimbabwe (D+7 / D+30 real outcomes). Synthetic or simulated datasets are never accepted.",
        icon=":material/lock:",
    )

    left_col, right_col = st.columns(2)
    with left_col:
        st.subheader("Schedule & Model Guardrails")
        st.selectbox(
            "Retraining Cadence (Locked Policy)",
            [RETRAINING_CADENCE, "Weekly"],
            index=0,
            disabled=True,
        )
        st.markdown(
            f"""
            - **Tier Calibration:** Low {calibration.get('Faible', {}).get('taux_churn_reel_pct', 5.4)}% · Moderate {calibration.get('Modéré', {}).get('taux_churn_reel_pct', 19.1)}% · Critical {calibration.get('Critique', {}).get('taux_churn_reel_pct', 43.0)}%
            - **Monitored Drivers:** `{', '.join(top_drivers)}`
            - **Champion vs Challenger Gate:** Holdout ROC-AUC must stay `>= {roc_auc:.4f}`
            """
        )

    with right_col:
        st.subheader("Verified Field Feedback Upload")
        uploaded = st.file_uploader(
            "Upload Real Post-Campaign CSV (Schema Check Only — Never loads external .pkl)",
            type=["csv"],
        )
        if uploaded is not None:
            try:
                preview_df = pd.read_csv(uploaded, nrows=5)
                st.info(f"Preview loaded ({len(preview_df.columns)} columns). Ready for Phase 6 ETL adapter validation.")
            except Exception as exc:
                st.error(f"Invalid CSV file: {exc}")

        st.button(
            "Run Monthly Retrain (Awaiting Phase 6 Real Field Pipeline)",
            disabled=True,
            width="stretch",
        )


def render_conversion_optimization() -> None:
    """Écran 7 — Aperçu Phase 6 (entonnoir Registration -> FTD -> First Bet)."""
    render_page_header(
        "Roadmap Phase 6 · Funnel Readiness",
        "Conversion Optimization (Coming Soon)",
        "Acquisition-to-Bet funnel architecture ready to connect once internal logs arrive",
    )

    st.info(
        f"**Zero Synthetic Funnel Numbers:** This module activates automatically once Primebet Zimbabwe connects internal Registration, SmilePay FTD ({', '.join(LOCAL_PAYMENTS)}), and First Bet event logs.",
        icon=":material/power:",
    )

    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(
            f"""
            <div class="pb-card" style="background:#18181b; color:#fff; text-align:center;">
              <small style="color:#ffa400; font-weight:700;">STAGE 01</small>
              <h3 style="margin:0.3rem 0; color:#fff;">Registration</h3>
              <small style="color:#d4d4d8;">{MARKET_DOMAIN} account sign-up</small>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f"""
            <div class="pb-card" style="background:linear-gradient(135deg,#ffa400 0%,#e73f38 100%); color:#fff; text-align:center;">
              <small style="font-weight:700;">STAGE 02</small>
              <h3 style="margin:0.3rem 0; color:#fff;">First Time Deposit (FTD)</h3>
              <small style="color:#fffbeb;">{' · '.join(LOCAL_PAYMENTS)} ({CURRENCY})</small>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            f"""
            <div class="pb-card" style="background:#fffbeb; border:2px dashed #e73f38; text-align:center;">
              <small style="color:#e73f38; font-weight:700;">STAGE 03</small>
              <h3 style="margin:0.3rem 0; color:#18181b;">First Bet</h3>
              <small style="color:#52525b;">{PRIORITY_COMPETITION} · {BONUS_COMPETITION} · Crash ($0.10+)</small>
            </div>
            """,
            unsafe_allow_html=True,
        )

    schema_df = pd.DataFrame(
        [
            {"Stage": "Registration", "Required Stream": "player_id, reg_ts_utc, channel", "Context": f"{MARKET_DOMAIN} attribution", "Status": "Awaiting Logs"},
            {"Stage": f"FTD ({CURRENCY})", "Required Stream": "ftd_usd, smilepay_rail, status", "Context": " · ".join(LOCAL_PAYMENTS), "Status": "Awaiting Logs"},
            {"Stage": "First Bet", "Required Stream": "first_bet_ts, vertical, stake_usd", "Context": f"Sportsbook / Crash ($0.10+ {CURRENCY})", "Status": "Awaiting Logs"},
        ]
    )
    st.dataframe(schema_df, width="stretch", hide_index=True)
