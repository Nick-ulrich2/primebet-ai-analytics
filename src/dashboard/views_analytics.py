"""Écrans analytiques 0 à 3 du Dashboard Primebet AI Analytics."""

from __future__ import annotations

import html

import altair as alt
import pandas as pd
import streamlit as st

from src.config import (
    CURRENCY,
    LOCAL_PAYMENTS,
    LOGO_PATH,
    MARKET_DOMAIN,
    MARKET_NAME,
    PERSONA_LABELS_EN,
    RISK_LABELS_EN,
)
from src.dashboard.data_loader import (
    build_executive_overview_summary,
    is_feed_stale,
    list_archived_briefs,
    load_churn_report,
    load_cluster_profiles,
    load_live_context,
    load_players_df,
    prepare_crm_export_df,
    resolve_user_display_name,
    verify_workspace_credentials,
)
from src.dashboard.styles import render_kpi_card, render_page_header


def render_sign_in() -> None:
    """Écran 0 — Connexion Workspace + marché Primebet Zimbabwe (USD)."""
    _, center_col, _ = st.columns([1, 1.35, 1])
    with center_col:
        st.markdown("<div style='height: 1.5rem;'></div>", unsafe_allow_html=True)
        if LOGO_PATH.exists():
            _, img_col, _ = st.columns([1.2, 1, 1.2])
            with img_col:
                st.image(str(LOGO_PATH), width=130)

        st.markdown(
            f"""
            <div style="text-align:center; margin-bottom: 0.9rem;">
              <h2 style="margin:0; font-weight:800; color:#18181b;">Primebet AI Analytics</h2>
              <div style="font-size:0.85rem; color:#71717a;">DME Systems · Decision Intelligence Suite</div>
            </div>
            <div class="pb-market-chip">ZW · {html.escape(MARKET_NAME)}</div>
            """,
            unsafe_allow_html=True,
        )

        with st.form("workspace_sign_in"):
            email = st.text_input("Work Email", value="", placeholder="name@example.com")
            passcode = st.text_input(
                "Access Passcode",
                type="password",
                placeholder="Enter workspace passcode",
            )
            submitted = st.form_submit_button(
                "Sign In to Executive Workspace →",
                type="primary",
                width="stretch",
            )

        if submitted:
            ok, msg = verify_workspace_credentials(email, passcode)
            if ok:
                clean_email = email.strip()
                st.session_state["authenticated"] = True
                st.session_state["user_email"] = clean_email
                st.session_state["user_name"] = resolve_user_display_name(clean_email)
                st.rerun()
            else:
                st.error(msg)


def render_executive_overview() -> None:
    """Écran 1 — Santé Globale, lift calculé dynamiquement et résumé marché/briefs."""
    profiles = load_cluster_profiles()
    churn_report = load_churn_report()
    live_ctx = load_live_context()
    archived_briefs = list_archived_briefs()

    meta_seg = profiles.get("_metadata", {})
    dataset_info = churn_report.get("dataset", {})
    metrics = churn_report.get("metrics_holdout_unseen", {})

    total_players = int(meta_seg.get("total_players", 0))
    unique_train = int(dataset_info.get("unique_profiles_for_training", 0))
    roc_auc = metrics.get("test_roc_auc", 0.0)

    summary = build_executive_overview_summary(
        profiles=profiles,
        churn_report=churn_report,
        live_ctx=live_ctx,
        archived_briefs=archived_briefs,
    )

    live_meta = live_ctx.get("metadata", {})
    live_status = live_meta.get("status", "unknown")
    scraped_at = live_meta.get("scraped_at_utc")
    stale = is_feed_stale(scraped_at)

    h_col, b_col = st.columns([3.2, 1])
    with h_col:
        render_page_header(
            "",
            "Executive Overview",
            f"{total_players:,} active players scored · {unique_train:,} unique profiles in Churn training · Holdout ROC-AUC {roc_auc:.4f}",
        )
    with b_col:
        is_fresh_live = live_status == "live" and not stale
        tone = "live-pulse" if is_fresh_live else ("live" if live_status == "live" else "amber")
        label = "LIVE" if live_status == "live" else str(live_status).upper()
        if stale and live_status == "live":
            label = "LIVE (STALE >24H)"
        dot_html = "<span class='pb-live-dot'></span>" if live_status == "live" else ""
        st.markdown(
            f"<div style='text-align:right; padding-top:0.8rem;'><span class='pb-pill {tone}'>{dot_html}Market Feed: {html.escape(label)}</span></div>",
            unsafe_allow_html=True,
        )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Scored Player Base", f"{total_players:,}", f"{unique_train:,} train profiles", "ink")
    with c2:
        render_kpi_card(
            "Total Critical Risk",
            f"{int(summary['total_critical']):,}",
            str(summary["lift_badge"]),
            "red",
            "red",
            "#b91c1c",
        )
    with c3:
        top_title = str(summary["top_seg_label"]).split(" ")[0]
        render_kpi_card(
            f"{top_title} Critical (#1)",
            f"{int(summary['top_critical']):,}",
            f"Lever: {summary['active_lever']}",
            "amber",
            "amber",
            "#b45309",
        )
    with c4:
        render_kpi_card(
            "VIP Critical (Protect)",
            f"{int(summary['vip_critical']):,}",
            f"{summary['vip_crit_pct']}% of {int(summary['vip_total']):,} VIPs",
            "ink",
            "amber",
        )

    st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
    left_col, right_col = st.columns([1.42, 1])

    with left_col:
        st.subheader("Calibrated Churn Risk Tiers — Observed Churn Rate")
        tier_rows = [
            {"Tier": "Low Risk", "Observed Churn (%)": summary["low_rate"], "Color": "#16a34a"},
            {"Tier": "Moderate Risk", "Observed Churn (%)": summary["mod_rate"], "Color": "#ffa400"},
            {"Tier": "Critical Risk", "Observed Churn (%)": summary["crit_rate"], "Color": "#e73f38"},
        ]
        tier_df = pd.DataFrame(tier_rows)
        y_max = max(52.0, float(summary["crit_rate"]) + 10.0)
        chart = (
            alt.Chart(tier_df)
            .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=56)
            .encode(
                x=alt.X("Tier:N", sort=["Low Risk", "Moderate Risk", "Critical Risk"], axis=alt.Axis(labelAngle=0, title=None)),
                y=alt.Y("Observed Churn (%):Q", scale=alt.Scale(domain=[0, y_max]), title="Actual Holdout Churn (%)"),
                color=alt.Color("Color:N", scale=None, legend=None),
                tooltip=["Tier", "Observed Churn (%)"],
            )
            .properties(height=250)
        )
        text_labels = chart.mark_text(dy=-8, fontWeight="bold", fontSize=12).encode(
            text=alt.Text("Observed Churn (%):Q", format=".1f")
        )
        st.altair_chart(chart + text_labels, width="stretch")
        lift_caption = (
            f"Scores represent priority rankings ({summary['lift_x']:.1f}x lift between Low and Critical)."
            if float(summary["lift_x"]) > 0
            else "Scores represent calibrated churn priority rankings."
        )
        st.caption(f"HistGradientBoostingClassifier (balanced) · Holdout ROC-AUC: {roc_auc:.4f} · {lift_caption}")

    with right_col:
        st.subheader("Live Market Collector")
        primary_comp = summary["primary_comp"]
        secondary_comp = summary["secondary_comp"]
        st.caption(f"Live Data · {MARKET_DOMAIN} · {(scraped_at or 'N/A')[:19].replace('T', ' ')} UTC")
        st.markdown(
            f"""
            <div class="pb-card"><strong>{html.escape(str(primary_comp['name']))}</strong> <span class="pb-pill red" style="float:right;">{int(primary_comp['count'])} Matches</span><br/><small style="color:#b45309;">{html.escape(str(primary_comp['subtitle']))}</small></div>
            <div class="pb-card"><strong>{html.escape(str(secondary_comp['name']))}</strong> <span class="pb-pill" style="float:right;">{int(secondary_comp['count'])} Matches</span><br/><small style="color:#71717a;">{html.escape(str(secondary_comp['subtitle']))}</small></div>
            <div class="pb-card"><strong>Active Promotions</strong> <span class="pb-pill" style="float:right;">{int(summary['promotions_count'])} Offers</span><br/><small style="color:#71717a;">{html.escape(str(summary['promotions_subtitle']))}</small></div>
            <div class="pb-card"><strong>Crash Games ({CURRENCY})</strong> <span class="pb-pill amber" style="float:right;">{int(summary['casino_count'])} Titles</span><br/><small style="color:#71717a;">{html.escape(str(summary['casino_subtitle']))}</small></div>
            """,
            unsafe_allow_html=True,
        )

    st.warning(str(summary["priority_message"]), icon=":material/flag:")


def render_player_personas() -> None:
    """Écran 2 — Comparatif des 4 Personas K-Means."""
    profiles = load_cluster_profiles()
    meta = profiles.get("_metadata", {})
    segments = profiles.get("segments", {})
    total_players = int(meta.get("total_players", 0))
    silhouette = meta.get("silhouette_score", 0.0)
    total_critical = sum(int(s.get("joueurs_risque_critique", 0)) for s in segments.values())

    render_page_header(
        "",
        "Player Personas",
        f"{total_players:,} players segmented · Silhouette Score: {silhouette:.4f} · Total Critical: {total_critical:,}",
    )

    comp_rows = [
        {
            "Segment": PERSONA_LABELS_EN.get(k, k),
            "Share (%)": v.get("part_base_pct", 0.0),
            "Order": idx,
        }
        for idx, (k, v) in enumerate(segments.items())
    ]
    if comp_rows:
        comp_df = pd.DataFrame(comp_rows)
        comp_chart = (
            alt.Chart(comp_df)
            .mark_bar(size=24, cornerRadius=4)
            .encode(
                x=alt.X("sum(Share (%)):Q", stack="normalize", axis=alt.Axis(format="%", title=None)),
                color=alt.Color(
                    "Segment:N",
                    scale=alt.Scale(
                        domain=["Loyal Sports Bettors", "Volatile Sports Bettors", "Casino & Crash Passionates", "VIP / High-Rollers"],
                        range=["#18181b", "#ffa400", "#71717a", "#e73f38"],
                    ),
                ),
                tooltip=["Segment", "Share (%)"],
            )
            .properties(height=75)
        )
        st.altair_chart(comp_chart, width="stretch")

    ordered_keys = [
        "Parieurs Sportifs Fidèles",
        "Parieurs Sportifs Volatils (À Fidéliser)",
        "Passionnés Casino & Crash Games",
        "VIP / High-Rollers à Sécuriser",
    ]
    cols = st.columns(2)
    for idx, key in enumerate(ordered_keys):
        seg = segments.get(key, {})
        en_name = PERSONA_LABELS_EN.get(key, key)
        is_volatile = "Volatils" in key
        is_vip = "VIP" in key
        card_cls = "pb-card highlight" if is_volatile else ("pb-card vip" if is_vip else "pb-card")
        badge = "PRIORITY #1" if is_volatile else ("PROTECT" if is_vip else "CORE")
        badge_cls = "amber" if is_volatile else ("red" if is_vip else "")

        with cols[idx % 2]:
            st.markdown(
                f"""
                <div class="{card_cls}">
                  <div style="display:flex; justify-content:space-between; align-items:center;">
                    <strong>{idx + 1}. {html.escape(en_name)}</strong>
                    <span class="pb-pill {badge_cls}">{badge} · {seg.get('part_base_pct', 0)}%</span>
                  </div>
                  <div style="display:flex; justify-content:space-between; align-items:baseline; margin:0.55rem 0;">
                    <span style="font-size:1.4rem; font-weight:800;">{int(seg.get('nb_joueurs', 0)):,} <small style="font-weight:500; color:#71717a;">players</small></span>
                    <span class="pb-pill red">{int(seg.get('joueurs_risque_critique', 0)):,} Critical ({seg.get('part_risque_critique_pct', 0)}%)</span>
                  </div>
                  <div style="font-size:0.84rem; color:#52525b;">
                    Avg Stake: <strong>{seg.get('mise_moyenne', 0)} {CURRENCY} ref</strong> · Avg GGR: <strong>{seg.get('ggr_moyen', 0)}</strong><br/>
                    Top Vertical: <strong>{html.escape(str(seg.get('produit_principal', '')))}</strong>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if is_volatile:
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("Target 504 in Churn →", key="btn_go_churn", type="primary", width="stretch"):
                        st.session_state["churn_preset"] = "volatile_critical"
                        st.session_state["nav_page"] = ":material/warning: Churn Alert Center"
                        st.rerun()
                with b2:
                    if st.button("Generate Free Bet Brief", key="btn_go_brief", width="stretch"):
                        st.session_state["nav_page"] = ":material/psychology: AI Strategist"
                        st.rerun()


def render_churn_alert_center() -> None:
    """Écran 3 — Filtres Segment × Risque, Jeu Responsable & Export CSV sécurisé."""
    df = load_players_df()
    churn_report = load_churn_report()
    if df.empty:
        st.error("Segmented player dataset not found.")
        return

    roc_auc = churn_report.get("metrics_holdout_unseen", {}).get("test_roc_auc", 0.0)
    top_drivers = list(churn_report.get("top_churn_drivers_auc_drop", {}).keys())[:3]
    render_page_header(
        f"HistGradientBoostingClassifier (balanced) · ROC-AUC {roc_auc:.4f}",
        "Churn Alert Center",
        f"Prioritized churn alerts across {len(df):,} scored players · Priority index (not raw individual probability) · Export in {CURRENCY}",
    )

    # Presets 1-clic
    st.markdown("**1-Click CRM Presets**")
    p1, p2, p3 = st.columns(3)
    if p1.button(":material/bolt: 504 Volatile Critical", type="primary", width="stretch"):
        st.session_state["churn_preset"] = "volatile_critical"
    if p2.button(":material/workspace_premium: 77 VIP Critical (Protect)", width="stretch"):
        st.session_state["churn_preset"] = "vip_critical"
    if p3.button("All 1,178 Critical", width="stretch"):
        st.session_state["churn_preset"] = "all_critical"

    preset = st.session_state.get("churn_preset", "volatile_critical")
    persona_options = ["All"] + list(PERSONA_LABELS_EN.values())
    risk_options = ["All", "Critical", "Moderate", "Low"]

    default_persona = "Volatile Sports Bettors" if preset == "volatile_critical" else ("VIP / High-Rollers" if preset == "vip_critical" else "All")
    default_risk = "Critical"

    f1, f2, f3 = st.columns(3)
    selected_persona = f1.selectbox("Persona Segment", persona_options, index=persona_options.index(default_persona))
    selected_risk = f2.selectbox("Risk Tier", risk_options, index=risk_options.index(default_risk))
    payment_options = ["All"] + sorted(df["payment_method"].dropna().unique().tolist())
    selected_payment = f3.selectbox("Payment Rail", payment_options)

    exclude_rg = st.checkbox(
        "Exclude Responsible Gambling flagged players (`responsible_gambling_flag == 'Yes'`) — Mandatory iGaming Compliance",
        value=True,
    )

    filtered = df.copy()
    if selected_persona != "All":
        filtered = filtered[filtered["persona_en"] == selected_persona]
    if selected_risk != "All":
        filtered = filtered[filtered["risk_tier_en"] == selected_risk]
    if selected_payment != "All":
        filtered = filtered[filtered["payment_method"] == selected_payment]

    rg_flagged_count = int((filtered["responsible_gambling_flag"] == "Yes").sum()) if "responsible_gambling_flag" in filtered.columns else 0
    if exclude_rg and "responsible_gambling_flag" in filtered.columns:
        filtered = filtered[filtered["responsible_gambling_flag"] != "Yes"]

    if rg_flagged_count > 0:
        if exclude_rg:
            st.info(
                f"**Responsible Gambling Safeguard:** **{rg_flagged_count}** players flagged under Responsible Gambling were excluded from this CRM targeting view (**{len(filtered):,}** eligible remaining).",
                icon=":material/shield:",
            )
        else:
            st.warning(
                f"**Compliance Warning:** **{rg_flagged_count}** Responsible Gambling flagged players are currently visible. Do not include them in Free Bet promotions.",
                icon=":material/warning:",
            )

    # Top 3 Drivers
    d_cols = st.columns(3)
    driver_notes = ["Top Model Predictor", "Inactivity Decay", "Payment Friction"]
    for idx, driver in enumerate(top_drivers):
        with d_cols[idx]:
            render_kpi_card(f"Churn Driver #{idx + 1}", driver, driver_notes[idx], "red" if idx == 0 else ("amber" if idx == 1 else "ink"))

    export_df = prepare_crm_export_df(filtered.sort_values("churn_risk_score_pct", ascending=False))
    st.markdown(f"**Filtered Cohort:** `{len(export_df):,}` players · Sorted by Priority Risk Index")
    st.dataframe(export_df.head(250), width="stretch", hide_index=True)

    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=f":material/download: Download CRM List (CSV · {len(export_df):,} eligible players)",
        data=csv_bytes,
        file_name=f"primebet_crm_{selected_persona.lower().replace(' ', '_')}_{selected_risk.lower()}.csv",
        mime="text/csv",
        type="primary",
    )
