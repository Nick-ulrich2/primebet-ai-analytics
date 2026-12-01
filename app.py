"""Point d'entrée du Dashboard Exécutif Streamlit — Primebet AI Analytics."""

from __future__ import annotations

import base64
import html

import streamlit as st

from src.config import LOGO_PATH
from src.dashboard.data_loader import resolve_user_display_name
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
    ":material/monitoring: Executive Overview": render_executive_overview,
    ":material/group: Player Personas": render_player_personas,
    ":material/warning: Churn Alert Center": render_churn_alert_center,
    ":material/rss_feed: Live Market Feed": render_live_market_feed,
    ":material/psychology: AI Strategist": render_ai_strategist,
    ":material/settings: MLOps & Loop": render_mlops_loop,
    ":material/trending_up: Conversion (Soon)": render_conversion_optimization,
}


def main() -> None:
    st.set_page_config(
        page_title="Primebet AI Analytics",
        page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else None,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_brand_css()

    if not st.session_state.get("authenticated", False):
        render_sign_in()
        return

    page_names = list(PAGES.keys())
    if "nav_page" not in st.session_state or st.session_state["nav_page"] not in page_names:
        st.session_state["nav_page"] = page_names[0]

    with st.sidebar:
        if LOGO_PATH.exists():
            logo_b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
            st.markdown(
                f"<div style='display:flex; justify-content:center; margin-bottom:0.5rem;'>"
                f"<img src='data:image/png;base64,{logo_b64}' style='width:110px; height:auto;' alt='Primebet Logo'/>"
                f"</div>",
                unsafe_allow_html=True,
            )
        st.markdown(
            """
            <div style="text-align:center; margin-bottom:0.6rem;">
              <strong style="font-size:1.05rem; color:#18181b;">Primebet AI</strong><br/>
              <small style="color:#e73f38; font-weight:700;">DME Systems</small>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.divider()

        selected_page = st.radio(
            "Workspace",
            page_names,
            key="nav_page",
            label_visibility="collapsed",
        )

        st.divider()
        user_email = st.session_state.get("user_email", "")
        user_name = st.session_state.get("user_name") or resolve_user_display_name(user_email)
        st.caption(f":material/person: **{user_name}**" + (f" (`{user_email}`)" if user_email else ""))
        if st.button("Sign Out", width="stretch"):
            st.session_state["authenticated"] = False
            st.rerun()

    PAGES[selected_page]()


if __name__ == "__main__":
    main()
