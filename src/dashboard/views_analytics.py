"""Écrans analytiques 0 à 3 du Dashboard Primebet AI Analytics."""

from __future__ import annotations

import base64
import html

import altair as alt
import pandas as pd
import streamlit as st

from src.config import (
    CURRENCY,
    LOGO_PATH,
    MARKET_DOMAIN,
    MARKET_NAME,
    PERSONA_LABELS_EN,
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
from src.dashboard.i18n import (
    get_lang,
    persona_label,
    render_language_switcher,
    risk_label,
    t,
)
from src.dashboard.styles import render_kpi_card, render_page_header


def render_sign_in() -> None:
    """Écran 0 — Connexion Workspace + sélecteur de langue FR/EN."""
    lang = get_lang()
    _, center_col, lang_col = st.columns([1, 1.35, 1])
    with lang_col:
        render_language_switcher("signin")
    with center_col:
        st.markdown("<div style='height: 1.2rem;'></div>", unsafe_allow_html=True)
        if LOGO_PATH.exists():
            logo_b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
            st.markdown(
                f"<div style='display:flex; justify-content:center; margin-bottom:0.85rem;'>"
                f"<img src='data:image/png;base64,{logo_b64}' style='width:380px; max-width:95%; height:auto;' alt='FlexBet Logo'/>"
                f"</div>",
                unsafe_allow_html=True,
            )

        st.markdown(
            f"""
            <div style="text-align:center; margin-bottom: 0.9rem;">
              <h2 style="margin:0; font-weight:800; color:#18181b;">Primebet AI Analytics</h2>
            </div>
            <div class="pb-market-chip">ZW · {html.escape(MARKET_NAME)}</div>
            """,
            unsafe_allow_html=True,
        )

        with st.form("workspace_sign_in"):
            email = st.text_input(t("signin_email_label", lang=lang), value="", placeholder="name@example.com")
            passcode = st.text_input(
                t("signin_passcode_label", lang=lang),
                type="password",
                placeholder=t("signin_passcode_placeholder", lang=lang),
            )
            submitted = st.form_submit_button(
                t("signin_submit", lang=lang),
                type="primary",
                width="stretch",
            )

        if submitted:
            ok, msg = verify_workspace_credentials(email, passcode, lang=lang)
            if ok:
                clean_email = email.strip()
                st.session_state["authenticated"] = True
                st.session_state["user_email"] = clean_email
                st.session_state["user_name"] = resolve_user_display_name(clean_email, lang=lang)
                st.rerun()
            else:
                st.error(msg)


def render_executive_overview() -> None:
    """Écran 1 — Santé Globale, lift calculé dynamiquement et résumé marché/briefs."""
    lang = get_lang()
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
        lang=lang,
    )

    live_meta = live_ctx.get("metadata", {})
    live_status = live_meta.get("status", "unknown")
    scraped_at = live_meta.get("scraped_at_utc")
    stale = is_feed_stale(scraped_at)

    h_col, b_col = st.columns([3.2, 1])
    with h_col:
        render_page_header(
            "",
            t("exec_title", lang=lang),
            t(
                "exec_caption",
                lang=lang,
                total_players=total_players,
                unique_train=unique_train,
                roc_auc=roc_auc,
            ),
        )
    with b_col:
        is_fresh_live = live_status == "live" and not stale
        tone = "live-pulse" if is_fresh_live else ("live" if live_status == "live" else "amber")
        label = t("status_live", lang=lang) if live_status == "live" else str(live_status).upper()
        if stale and live_status == "live":
            label = t("status_stale", lang=lang)
        dot_html = "<span class='pb-live-dot'></span>" if live_status == "live" else ""
        prefix = t("market_feed_prefix", lang=lang)
        st.markdown(
            f"<div style='text-align:right; padding-top:0.8rem;'><span class='pb-pill {tone}'>{dot_html}{html.escape(prefix)}: {html.escape(label)}</span></div>",
            unsafe_allow_html=True,
        )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            t("kpi_base_label", lang=lang),
            f"{total_players:,}",
            t("kpi_base_badge", lang=lang, unique_train=unique_train),
            "ink",
        )
    with c2:
        render_kpi_card(
            t("kpi_crit_label", lang=lang),
            f"{int(summary['total_critical']):,}",
            str(summary["lift_badge"]),
            "red",
            "red",
            "#8a002a",
        )
    with c3:
        top_title = str(summary["top_seg_label"]).split(" ")[0]
        render_kpi_card(
            t("kpi_top_label", lang=lang, top_title=top_title),
            f"{int(summary['top_critical']):,}",
            t("kpi_top_badge", lang=lang, lever=summary["active_lever"]),
            "amber",
            "amber",
            "#18181b",
        )
    with c4:
        render_kpi_card(
            t("kpi_vip_label", lang=lang),
            f"{int(summary['vip_critical']):,}",
            t(
                "kpi_vip_badge",
                lang=lang,
                vip_crit_pct=summary["vip_crit_pct"],
                vip_total=int(summary["vip_total"]),
            ),
            "ink",
            "amber",
        )

    st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
    left_col, right_col = st.columns([1.42, 1])

    with left_col:
        st.subheader(t("churn_chart_sub", lang=lang))
        t_low = t("tier_low", lang=lang)
        t_mod = t("tier_mod", lang=lang)
        t_crit = t("tier_crit", lang=lang)
        tier_rows = [
            {"Tier": t_low, "Observed Churn (%)": summary["low_rate"], "Color": "#16a34a"},
            {"Tier": t_mod, "Observed Churn (%)": summary["mod_rate"], "Color": "#71717a"},
            {"Tier": t_crit, "Observed Churn (%)": summary["crit_rate"], "Color": "#b10036"},
        ]
        tier_df = pd.DataFrame(tier_rows)
        y_max = max(52.0, float(summary["crit_rate"]) + 10.0)
        chart = (
            alt.Chart(tier_df)
            .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=56)
            .encode(
                x=alt.X("Tier:N", sort=[t_low, t_mod, t_crit], axis=alt.Axis(labelAngle=0, title=None)),
                y=alt.Y(
                    "Observed Churn (%):Q",
                    scale=alt.Scale(domain=[0, y_max]),
                    title=t("y_holdout_churn", lang=lang),
                ),
                color=alt.Color("Color:N", scale=None, legend=None),
                tooltip=[
                    alt.Tooltip("Tier:N", title=t("col_tier", lang=lang)),
                    alt.Tooltip("Observed Churn (%):Q", title=t("col_obs_churn", lang=lang)),
                ],
            )
            .properties(height=250)
        )
        text_labels = chart.mark_text(dy=-8, fontWeight="bold", fontSize=12).encode(
            text=alt.Text("Observed Churn (%):Q", format=".1f")
        )
        st.altair_chart(chart + text_labels, width="stretch")
        if float(summary["lift_x"]) > 0:
            st.caption(t("churn_caption_lift", lang=lang, roc_auc=roc_auc, lift_x=float(summary["lift_x"])))
        else:
            st.caption(t("churn_caption_nolift", lang=lang, roc_auc=roc_auc))

    with right_col:
        st.subheader(t("live_collector_sub", lang=lang))
        primary_comp = summary["primary_comp"]
        secondary_comp = summary["secondary_comp"]
        ts_clean = (scraped_at or "N/A")[:19].replace("T", " ")
        st.caption(t("live_data_caption", lang=lang, domain=MARKET_DOMAIN, ts=ts_clean))
        st.markdown(
            f"""
            <div class="pb-card"><strong>{html.escape(str(primary_comp['name']))}</strong> <span class="pb-pill red" style="float:right;">{html.escape(t('matches_pill', lang=lang, count=int(primary_comp['count'])))}</span><br/><small style="color:#8a002a;">{html.escape(str(primary_comp['subtitle']))}</small></div>
            <div class="pb-card"><strong>{html.escape(str(secondary_comp['name']))}</strong> <span class="pb-pill" style="float:right;">{html.escape(t('matches_pill', lang=lang, count=int(secondary_comp['count'])))}</span><br/><small style="color:#71717a;">{html.escape(str(secondary_comp['subtitle']))}</small></div>
            <div class="pb-card"><strong>{html.escape(t('promos_title', lang=lang))}</strong> <span class="pb-pill" style="float:right;">{html.escape(t('promos_pill', lang=lang, count=int(summary['promotions_count'])))}</span><br/><small style="color:#71717a;">{html.escape(str(summary['promotions_subtitle']))}</small></div>
            <div class="pb-card"><strong>{html.escape(t('crash_title', lang=lang, currency=CURRENCY))}</strong> <span class="pb-pill amber" style="float:right;">{html.escape(t('crash_pill', lang=lang, count=int(summary['casino_count'])))}</span><br/><small style="color:#71717a;">{html.escape(str(summary['casino_subtitle']))}</small></div>
            """,
            unsafe_allow_html=True,
        )

    st.warning(str(summary["priority_message"]), icon=":material/flag:")


def render_player_personas() -> None:
    """Écran 2 — Comparatif des 4 Personas K-Means."""
    lang = get_lang()
    profiles = load_cluster_profiles()
    meta = profiles.get("_metadata", {})
    segments = profiles.get("segments", {})
    total_players = int(meta.get("total_players", 0))
    silhouette = meta.get("silhouette_score", 0.0)
    total_critical = sum(int(s.get("joueurs_risque_critique", 0)) for s in segments.values())

    render_page_header(
        "",
        t("personas_title", lang=lang),
        t(
            "personas_caption",
            lang=lang,
            total_players=total_players,
            silhouette=silhouette,
            total_critical=total_critical,
        ),
    )

    ordered_keys = [
        "Parieurs Sportifs Fidèles",
        "Parieurs Sportifs Volatils (À Fidéliser)",
        "Passionnés Casino & Crash Games",
        "VIP / High-Rollers à Sécuriser",
    ]
    domain_labels = [persona_label(k, lang=lang) for k in ordered_keys]

    comp_rows = [
        {
            "Segment": persona_label(k, lang=lang),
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
                        domain=domain_labels,
                        range=["#18181b", "#b10036", "#71717a", "#8a002a"],
                    ),
                ),
                tooltip=[
                    alt.Tooltip("Segment:N", title=t("col_segment", lang=lang)),
                    alt.Tooltip("Share (%):Q", title=t("col_share", lang=lang)),
                ],
            )
            .properties(height=75)
        )
        st.altair_chart(comp_chart, width="stretch")

    cols = st.columns(2)
    for idx, key in enumerate(ordered_keys):
        seg = segments.get(key, {})
        disp_name = persona_label(key, lang=lang)
        is_volatile = "Volatils" in key
        is_vip = "VIP" in key
        card_cls = "pb-card highlight" if is_volatile else ("pb-card vip" if is_vip else "pb-card")
        badge = t("badge_priority", lang=lang) if is_volatile else (t("badge_protect", lang=lang) if is_vip else t("badge_core", lang=lang))
        badge_cls = "amber" if is_volatile else ("red" if is_vip else "")
        crit_count = int(seg.get("joueurs_risque_critique", 0))

        with cols[idx % 2]:
            st.markdown(
                f"""
                <div class="{card_cls}">
                  <div style="display:flex; justify-content:space-between; align-items:center;">
                    <strong>{idx + 1}. {html.escape(disp_name)}</strong>
                    <span class="pb-pill {badge_cls}">{html.escape(badge)} · {seg.get('part_base_pct', 0)}%</span>
                  </div>
                  <div style="display:flex; justify-content:space-between; align-items:baseline; margin:0.55rem 0;">
                    <span style="font-size:1.4rem; font-weight:800;">{int(seg.get('nb_joueurs', 0)):,} <small style="font-weight:500; color:#71717a;">{html.escape(t('players_unit', lang=lang))}</small></span>
                    <span class="pb-pill red">{html.escape(t('critical_pill', lang=lang, count=crit_count, pct=seg.get('part_risque_critique_pct', 0)))}</span>
                  </div>
                  <div style="font-size:0.84rem; color:#52525b;">
                    {t('persona_metrics', lang=lang, stake=seg.get('mise_moyenne', 0), currency=CURRENCY, ggr=seg.get('ggr_moyen', 0), vertical=html.escape(str(seg.get('produit_principal', ''))))}
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            b1, b2 = st.columns(2)
            with b1:
                if st.button(
                    t("btn_target_churn", lang=lang, count=crit_count),
                    key=f"btn_go_churn_{idx}",
                    type="primary" if is_volatile else "secondary",
                    width="stretch",
                ):
                    st.session_state["pending_churn_persona"] = key
                    st.session_state["pending_churn_risk"] = "Critique"
                    st.session_state["pending_nav_page"] = "churn"
                    st.rerun()
            with b2:
                suggested_lever = (
                    "VIP High-Touch Retention"
                    if is_vip
                    else ("Cashback Freebet" if "Casino" in key else "Free Bets")
                )
                if st.button(t("btn_gen_brief", lang=lang), key=f"btn_go_brief_{idx}", width="stretch"):
                    st.session_state["pending_ai_persona"] = key
                    st.session_state["pending_ai_lever"] = suggested_lever
                    st.session_state["pending_nav_page"] = "strategist"
                    st.rerun()


def render_churn_alert_center() -> None:
    """Écran 3 — Filtres Segment × Risque, Jeu Responsable & Export CSV sécurisé."""
    lang = get_lang()
    df = load_players_df()
    churn_report = load_churn_report()
    if df.empty:
        st.error(t("dataset_missing", lang=lang))
        return

    top_drivers = list((churn_report.get("top_churn_drivers_auc_drop") or {}).items())[:3]
    render_page_header(
        "",
        t("churn_title", lang=lang),
        t("churn_caption", lang=lang, total=len(df), currency=CURRENCY),
    )

    persona_keys = ["__all__"] + list(PERSONA_LABELS_EN.keys())
    risk_keys = ["__all__", "Critique", "Modéré", "Faible"]

    if "churn_persona_filter" not in st.session_state or st.session_state["churn_persona_filter"] not in persona_keys:
        st.session_state["churn_persona_filter"] = "Parieurs Sportifs Volatils (À Fidéliser)"
    if "churn_risk_filter" not in st.session_state or st.session_state["churn_risk_filter"] not in risk_keys:
        st.session_state["churn_risk_filter"] = "Critique"

    pending_persona = st.session_state.pop("pending_churn_persona", None)
    if pending_persona in persona_keys:
        st.session_state["churn_persona_filter"] = pending_persona
    pending_risk = st.session_state.pop("pending_churn_risk", None)
    if pending_risk in risk_keys:
        st.session_state["churn_risk_filter"] = pending_risk

    f1, f2, f3 = st.columns(3)
    selected_persona = f1.selectbox(
        t("filter_persona", lang=lang),
        persona_keys,
        key="churn_persona_filter",
        format_func=lambda k: t("filter_all", lang=lang) if k == "__all__" else persona_label(k, lang=lang),
    )
    selected_risk = f2.selectbox(
        t("filter_risk", lang=lang),
        risk_keys,
        key="churn_risk_filter",
        format_func=lambda k: t("filter_all", lang=lang) if k == "__all__" else risk_label(k, lang=lang),
    )
    payment_options = ["__all__"] + sorted(df["payment_method"].dropna().unique().tolist())
    selected_payment = f3.selectbox(
        t("filter_payment", lang=lang),
        payment_options,
        format_func=lambda k: t("filter_all", lang=lang) if k == "__all__" else str(k),
    )

    exclude_rg = st.checkbox(t("rg_checkbox", lang=lang), value=True)

    filtered = df.copy()
    if selected_persona != "__all__":
        filtered = filtered[filtered["persona"] == selected_persona]
    if selected_risk != "__all__":
        filtered = filtered[filtered["churn_risk_level"] == selected_risk]
    if selected_payment != "__all__":
        filtered = filtered[filtered["payment_method"] == selected_payment]

    rg_flagged_count = int((filtered["responsible_gambling_flag"] == "Yes").sum()) if "responsible_gambling_flag" in filtered.columns else 0
    if exclude_rg and "responsible_gambling_flag" in filtered.columns:
        filtered = filtered[filtered["responsible_gambling_flag"] != "Yes"]

    if rg_flagged_count > 0:
        if exclude_rg:
            st.info(t("rg_info", lang=lang, rg_count=rg_flagged_count, remaining=len(filtered)), icon=":material/shield:")
        else:
            st.warning(t("rg_warn", lang=lang, rg_count=rg_flagged_count), icon=":material/warning:")

    d_cols = st.columns(3)
    for idx, (driver, impact_val) in enumerate(top_drivers):
        with d_cols[idx]:
            render_kpi_card(
                t("driver_card_title", lang=lang, idx=idx + 1),
                driver,
                t("driver_impact", lang=lang, val=float(impact_val)),
                "red" if idx == 0 else ("amber" if idx == 1 else "ink"),
            )

    export_df = prepare_crm_export_df(filtered.sort_values("churn_risk_score_pct", ascending=False))
    st.markdown(t("filtered_cohort", lang=lang, count=len(export_df)))
    st.dataframe(export_df.head(250), width="stretch", hide_index=True)

    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    persona_slug = "all" if selected_persona == "__all__" else PERSONA_LABELS_EN.get(selected_persona, "segment").lower().replace(" ", "_").replace("/", "_")
    risk_slug = "all" if selected_risk == "__all__" else risk_label(selected_risk, lang="en").lower()
    st.download_button(
        label=t("btn_download_csv", lang=lang, count=len(export_df)),
        data=csv_bytes,
        file_name=f"primebet_crm_{persona_slug}_{risk_slug}.csv",
        mime="text/csv",
        type="primary",
    )
