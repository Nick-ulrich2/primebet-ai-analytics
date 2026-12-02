"""Écrans opérationnels 4 à 7 du Dashboard Primebet AI Analytics."""

from __future__ import annotations

import html
import re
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
from src.dashboard.i18n import get_lang, persona_label, t
from src.dashboard.styles import render_kpi_card, render_page_header


def _format_promo_summary(raw_text: str) -> str:
    """Met en forme les clauses collées des promotions pour une lecture claire."""
    text = str(raw_text or "").strip()
    if not text:
        return ""
    for heading in ("Description:", "Description", "Attribution Criteria:", "Usage Criteria:"):
        text = text.replace(heading, f"\n\n**{heading.rstrip(':')}:**\n")
    text = re.sub(r"(?<!\d)(\d+\.)(?=[A-Za-z])", r"\n- **\1** ", text)
    return text.strip()


@st.dialog("Promotion Details", width="large")
def _show_promo_dialog(promo: dict, lang: str) -> None:
    """Affiche le détail complet d'une promotion dans une fenêtre dédiée."""
    title = str(promo.get("title") or "Promotion")
    cat = str(promo.get("category") or "-")
    tag = "FREE BET" if promo.get("is_free_bet") else "PROMO"
    st.subheader(title)
    st.caption(f"{tag} · {t('promo_cat_lbl', lang=lang)} : {cat}")
    st.markdown(_format_promo_summary(str(promo.get("summary", ""))))
    if promo.get("url"):
        st.link_button(t("promo_source_link", lang=lang), str(promo["url"]))


def render_live_market_feed() -> None:
    """Écran 4 — Veille marché en direct avec Refresh isolé et fallback."""
    lang = get_lang()
    live_ctx = load_live_context()
    meta = live_ctx.get("metadata", {})
    status = meta.get("status", "missing")
    scraped_at = meta.get("scraped_at_utc")
    counts = meta.get("counts", {})
    stale = is_feed_stale(scraped_at)

    h_col, btn_col = st.columns([3, 1])
    with h_col:
        ts_clean = (scraped_at or t("never", lang=lang))[:19].replace("T", " ")
        render_page_header(
            "",
            t("live_title", lang=lang),
            t("live_caption", lang=lang, ts=ts_clean, status=status.upper()),
        )
    with btn_col:
        st.markdown("<div style='height:1.1rem;'></div>", unsafe_allow_html=True)
        if st.button(t("btn_refresh_live", lang=lang), type="primary", width="stretch"):
            with st.spinner(t("spinner_refresh", lang=lang)):
                res = run_live_scrape()
            clear_all_caches()
            if res.get("is_live"):
                st.success(t("refresh_ok", lang=lang, counts=res.get("counts")))
                st.rerun()
            elif res.get("ok"):
                st.warning(t("refresh_fallback", lang=lang))
                st.rerun()
            else:
                st.error(t("refresh_fail", lang=lang, err=res.get("error") or t("unknown_err", lang=lang)))

    is_fresh_live = status == "live" and not stale
    tone = "live-pulse" if is_fresh_live else ("live" if status == "live" else "amber")
    badge_text = t("status_live", lang=lang) if status == "live" else status.upper()
    if stale and status == "live":
        badge_text = t("status_stale", lang=lang)
    dot_html = "<span class='pb-live-dot'></span>" if status == "live" else ""
    prefix = t("market_feed_prefix", lang=lang)
    st.markdown(f"<span class='pb-pill {tone}'>{dot_html}{html.escape(prefix)}: {html.escape(badge_text)}</span>", unsafe_allow_html=True)

    matches = live_ctx.get("football_matches", [])
    promos = live_ctx.get("promotions", [])
    games = live_ctx.get("casino_games", [])

    pl_count = sum(1 for m in matches if m.get("competition") == PRIORITY_COMPETITION)
    ucl_count = sum(1 for m in matches if m.get("competition") == BONUS_COMPETITION)

    tab_odds, tab_promos, tab_crash = st.tabs(
        [
            t("tab_odds", lang=lang, pl=pl_count, ucl=ucl_count),
            t("tab_promos", lang=lang, count=counts.get("promotions", len(promos))),
            t("tab_crash", lang=lang, count=counts.get("casino_games", len(games)), currency=CURRENCY),
        ]
    )

    with tab_odds:
        all_lbl = t("filter_all", lang=lang)
        comp_filter = st.radio(
            t("radio_competition", lang=lang),
            [all_lbl, PRIORITY_COMPETITION, BONUS_COMPETITION],
            horizontal=True,
        )
        rows = []
        for m in matches:
            comp = m.get("competition", "")
            if comp_filter != all_lbl and comp != comp_filter:
                continue
            odds = m.get("odds") or {}
            rows.append(
                {
                    t("col_competition", lang=lang): comp,
                    t("col_fixture", lang=lang): f"{m.get('home_team')} vs {m.get('away_team')}",
                    t("col_kickoff", lang=lang): str(m.get("kickoff_time", ""))[:16].replace("T", " "),
                    t("col_h", lang=lang): odds.get("1"),
                    t("col_x", lang=lang): odds.get("X"),
                    t("col_a", lang=lang): odds.get("2"),
                }
            )
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    with tab_promos:
        cols = st.columns(3)
        for idx, p in enumerate(promos):
            with cols[idx % 3]:
                fb_tag = "<span class='pb-pill amber'>FREE BET</span>" if p.get("is_free_bet") else "<span class='pb-pill'>PROMO</span>"
                raw_summary = str(p.get("summary", ""))
                preview = raw_summary[:220] + ("..." if len(raw_summary) > 220 else "")
                st.markdown(
                    f"""
                    <div class="pb-card">
                      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.4rem;">
                        <strong>{html.escape(str(p.get('title', '')))}</strong>
                        {fb_tag}
                      </div>
                      <div style="font-size:0.82rem; color:#52525b;">{html.escape(preview)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(
                    t("btn_promo_details", lang=lang),
                    key=f"btn_promo_details_{idx}",
                    width="stretch",
                ):
                    _show_promo_dialog(p, lang)

    with tab_crash:
        if games:
            crash_df = pd.DataFrame(games)[["name", "category", "min_stake_usd", "max_win_usd", "priority"]].rename(
                columns={
                    "name": t("crash_col_name", lang=lang),
                    "category": t("crash_col_cat", lang=lang),
                    "min_stake_usd": t("crash_col_min", lang=lang),
                    "max_win_usd": t("crash_col_max", lang=lang),
                    "priority": t("crash_col_prio", lang=lang),
                }
            )
            st.dataframe(crash_df, width="stretch", hide_index=True)
        else:
            st.info(t("no_crash", lang=lang))


def render_ai_strategist() -> None:
    """Écran 5 — Générateur de cahiers des charges IA, cache & export PDF/Markdown."""
    lang = get_lang()
    render_page_header(
        "",
        t("ai_title", lang=lang),
        t("ai_caption", lang=lang),
    )

    persona_keys = list(PERSONA_LABELS_EN.keys())
    lever_options = ["Free Bets", "Cashback Freebet", "VIP High-Touch Retention"]

    if "ai_persona_select" not in st.session_state or st.session_state["ai_persona_select"] not in persona_keys:
        st.session_state["ai_persona_select"] = "Parieurs Sportifs Volatils (À Fidéliser)"
    if "ai_lever_select" not in st.session_state or st.session_state["ai_lever_select"] not in lever_options:
        st.session_state["ai_lever_select"] = lever_options[0]

    pending_ai_persona = st.session_state.pop("pending_ai_persona", None)
    if pending_ai_persona in persona_keys:
        st.session_state["ai_persona_select"] = pending_ai_persona
    pending_ai_lever = st.session_state.pop("pending_ai_lever", None)
    if pending_ai_lever in lever_options:
        st.session_state["ai_lever_select"] = pending_ai_lever

    c1, c2 = st.columns(2)
    selected_persona = c1.selectbox(
        t("ai_target_seg", lang=lang),
        persona_keys,
        key="ai_persona_select",
        format_func=lambda k: persona_label(k, lang=lang),
    )
    selected_lever = c2.selectbox(
        t("ai_lever", lang=lang),
        lever_options,
        key="ai_lever_select",
    )

    o1, o2, o3 = st.columns([1.4, 1.2, 1.4])
    use_prod_chain = o1.checkbox(t("ai_prod_chain", lang=lang), value=True)
    force_refresh = o2.checkbox(t("ai_bypass_cache", lang=lang), value=False)
    generate_clicked = o3.button(t("ai_btn_generate", lang=lang), type="primary", width="stretch")

    if generate_clicked:
        with st.spinner(t("ai_spinner", lang=lang)):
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
                st.error(t("ai_err", lang=lang, err=type(exc).__name__))

    brief = st.session_state.get("active_brief")
    meta = st.session_state.get("active_brief_meta", {})

    if brief is not None:
        source_label = t("ai_source_cache", lang=lang) if meta.get("from_cache") else f"GENERATED ({meta.get('model_used', 'gemini')})"
        st.success(t("ai_active_brief", lang=lang, title=brief.brief_title, source=source_label))

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_kpi_card(t("ai_kpi_eligible", lang=lang), str(brief.eligible_critical_players), t("ai_kpi_eligible_sub", lang=lang), "amber")
        with m2:
            render_kpi_card(t("ai_kpi_excl", lang=lang), str(brief.responsible_gambling_excluded_count), t("ai_kpi_excl_sub", lang=lang), "red")
        with m3:
            render_kpi_card(t("ai_kpi_horizon", lang=lang), t("ai_kpi_horizon_val", lang=lang, days=brief.kpis.target_horizon_days), t("ai_kpi_horizon_sub", lang=lang), "ink")
        with m4:
            render_kpi_card(t("ai_kpi_matches", lang=lang), str(len(brief.featured_matches)), t("ai_kpi_matches_sub", lang=lang), "ink")

        md_text = brief_to_markdown(brief, meta)
        pdf_bytes = brief_to_pdf_bytes(brief=brief, meta=meta)

        dl1, dl2 = st.columns(2)
        dl1.download_button(
            t("ai_dl_pdf", lang=lang),
            data=pdf_bytes,
            file_name="primebet_marketing_brief.pdf",
            mime="application/pdf",
            type="primary",
            width="stretch",
        )
        dl2.download_button(
            t("ai_dl_md", lang=lang),
            data=md_text.encode("utf-8"),
            file_name="primebet_marketing_brief.md",
            mime="text/markdown",
            width="stretch",
        )

        with st.container(border=True):
            st.markdown(md_text)

    with st.expander(t("ai_history", lang=lang)):
        archived = list_archived_briefs()
        if not archived:
            st.caption(t("ai_history_empty", lang=lang))
        for item in archived[:10]:
            row_a, row_b, row_c = st.columns([3, 1, 1])
            row_a.markdown(
                f"**{item['title']}**  \n<small>{persona_label(item['target_segment'], lang=lang)} · {item['lever']} · Model: `{item['model_used']}`</small>",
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
    lang = get_lang()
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
        t("mlops_bc", lang=lang),
        t("mlops_title", lang=lang),
        t("mlops_caption", lang=lang, cadence=RETRAINING_CADENCE),
    )

    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card(t("mlops_k1", lang=lang), f"{roc_auc:.4f}", "HistGradientBoosting (balanced)", "red", "red")
    with k2:
        render_kpi_card(t("mlops_k2", lang=lang), f"{silhouette:.4f}", t("mlops_k2_sub", lang=lang), "amber", "amber")
    with k3:
        render_kpi_card(t("mlops_k3", lang=lang), f"{unique_train:,} / {total_scored:,}", t("mlops_k3_sub", lang=lang), "ink", "live")

    st.markdown("<div style='height:0.4rem;'></div>", unsafe_allow_html=True)
    st.error(t("mlops_lock", lang=lang), icon=":material/lock:")

    left_col, right_col = st.columns(2)
    with left_col:
        st.subheader(t("mlops_left_sub", lang=lang))
        st.selectbox(
            t("mlops_cadence_lbl", lang=lang),
            [RETRAINING_CADENCE, t("mlops_weekly", lang=lang)],
            index=0,
            disabled=True,
        )
        st.markdown(
            t(
                "mlops_bullets",
                lang=lang,
                low=calibration.get("Faible", {}).get("taux_churn_reel_pct", 5.4),
                mod=calibration.get("Modéré", {}).get("taux_churn_reel_pct", 19.1),
                crit=calibration.get("Critique", {}).get("taux_churn_reel_pct", 43.0),
                drivers=", ".join(top_drivers),
                roc_auc=roc_auc,
            )
        )

    with right_col:
        st.subheader(t("mlops_right_sub", lang=lang))
        uploaded = st.file_uploader(t("mlops_upload_lbl", lang=lang), type=["csv"], disabled=True)
        if uploaded is not None:
            try:
                preview_df = pd.read_csv(uploaded, nrows=5)
                st.info(t("mlops_preview_ok", lang=lang, cols=len(preview_df.columns)))
            except Exception as exc:
                st.error(t("mlops_preview_err", lang=lang, err=exc))

        st.button(t("mlops_btn_retrain", lang=lang), disabled=True, width="stretch")


def render_conversion_optimization() -> None:
    """Écran 7 — Aperçu Phase 6 (entonnoir Registration -> FTD -> First Bet)."""
    lang = get_lang()
    render_page_header(
        t("conv_bc", lang=lang),
        t("conv_title", lang=lang),
        t("conv_caption", lang=lang),
    )

    st.info(t("conv_info", lang=lang, payments=", ".join(LOCAL_PAYMENTS)), icon=":material/power:")

    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(
            f"""
            <div class="pb-card" style="background:#18181b; color:#fff; text-align:center;">
              <small style="color:#ffa400; font-weight:700;">STAGE 01</small>
              <h3 style="margin:0.3rem 0; color:#fff;">{html.escape(t('conv_reg', lang=lang))}</h3>
              <small style="color:#d4d4d8;">{html.escape(t('conv_s1_sub', lang=lang, domain=MARKET_DOMAIN))}</small>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f"""
            <div class="pb-card" style="background:linear-gradient(135deg,#ffa400 0%,#e73f38 100%); color:#fff; text-align:center;">
              <small style="font-weight:700;">STAGE 02</small>
              <h3 style="margin:0.3rem 0; color:#fff;">{html.escape(t('conv_s2_title', lang=lang))}</h3>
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
              <h3 style="margin:0.3rem 0; color:#18181b;">{html.escape(t('conv_s3_title', lang=lang))}</h3>
              <small style="color:#52525b;">{PRIORITY_COMPETITION} · {BONUS_COMPETITION} · Crash ($0.10+)</small>
            </div>
            """,
            unsafe_allow_html=True,
        )

    status_wait = t("conv_status_wait", lang=lang)
    schema_df = pd.DataFrame(
        [
            {
                t("conv_col_stage", lang=lang): t("conv_reg", lang=lang),
                t("conv_col_stream", lang=lang): "player_id, reg_ts_utc, channel",
                t("conv_col_context", lang=lang): t("conv_attrib", lang=lang, domain=MARKET_DOMAIN),
                t("conv_col_status", lang=lang): status_wait,
            },
            {
                t("conv_col_stage", lang=lang): f"FTD ({CURRENCY})",
                t("conv_col_stream", lang=lang): "ftd_usd, smilepay_rail, status",
                t("conv_col_context", lang=lang): " · ".join(LOCAL_PAYMENTS),
                t("conv_col_status", lang=lang): status_wait,
            },
            {
                t("conv_col_stage", lang=lang): t("conv_first_bet", lang=lang),
                t("conv_col_stream", lang=lang): "first_bet_ts, vertical, stake_usd",
                t("conv_col_context", lang=lang): t("conv_vert", lang=lang, currency=CURRENCY),
                t("conv_col_status", lang=lang): status_wait,
            },
        ]
    )
    st.dataframe(schema_df, width="stretch", hide_index=True)
