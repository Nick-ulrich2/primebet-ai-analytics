"""Point d'entrée du Dashboard Exécutif Streamlit — Primebet AI Analytics."""

from __future__ import annotations

import base64
import html

import streamlit as st

from src.collector.scheduler import ensure_background_scrape_scheduler
from src.config import LOGO_PATH
from src.dashboard.data_loader import resolve_user_display_name
from src.dashboard.i18n import get_lang, nav_label, render_language_switcher, t
from src.dashboard.styles import inject_brand_css
from src.dashboard.views_analytics import (
    render_churn_alert_center,
    render_executive_overview,
    render_player_personas,
    render_sign_in,
)
from src.dashboard.views_operations import (
    render_ai_strategist,
    render_conversion_optimization,
    render_live_market_feed,
    render_mlops_loop,
)

PAGES = {
    "overview": render_executive_overview,
    "personas": render_player_personas,
    "churn": render_churn_alert_center,
    "live": render_live_market_feed,
    "strategist": render_ai_strategist,
    "mlops": render_mlops_loop,
    "conversion": render_conversion_optimization,
}


def main() -> None:
    st.set_page_config(
        page_title="Primebet AI Analytics",
        page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else None,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_brand_css()
    ensure_background_scrape_scheduler()

    if "lang" not in st.session_state:
        st.session_state["lang"] = "en"
    lang = get_lang()

    if not st.session_state.get("authenticated", False):
        render_sign_in()
        return

    page_ids = list(PAGES.keys())
    pending_page = st.session_state.pop("pending_nav_page", None)
    if pending_page in page_ids:
        st.session_state["nav_page"] = pending_page
    if "nav_page" not in st.session_state or st.session_state["nav_page"] not in page_ids:
        st.session_state["nav_page"] = page_ids[0]

    with st.sidebar:
        if LOGO_PATH.exists():
            logo_b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
            st.markdown(
                f"<div style='display:flex; justify-content:center; margin-bottom:0.5rem;'>"
                f"<img src='data:image/png;base64,{logo_b64}' style='width:175px; max-width:85%; height:auto;' alt='Primebet Logo'/>"
                f"</div>",
                unsafe_allow_html=True,
            )
        st.markdown(
            f"""
            <div style="text-align:center; margin-bottom:0.6rem;">
              <strong style="font-size:1.05rem; color:#18181b;">Primebet AI</strong><br/>
              <small style="color:#b10036; font-weight:700;">{html.escape(t("sidebar_subtitle", lang=lang))}</small>
            </div>
            """,
            unsafe_allow_html=True,
        )
        render_language_switcher("sidebar")
        st.divider()

        selected_page = st.radio(
            t("workspace_label", lang=lang),
            page_ids,
            key="nav_page",
            format_func=lambda pid: nav_label(pid, lang=lang),
            label_visibility="collapsed",
            width="stretch",
        )

        st.divider()
        user_email = st.session_state.get("user_email", "")
        user_name = st.session_state.get("user_name") or resolve_user_display_name(user_email, lang=lang)
        st.caption(f":material/person: **{user_name}**" + (f" (`{user_email}`)" if user_email else ""))
        if st.button(t("sign_out_btn", lang=lang), icon=":material/logout:", width="stretch"):
            st.session_state["authenticated"] = False
            st.rerun()

    PAGES[selected_page]()


if __name__ == "__main__":
    main()
