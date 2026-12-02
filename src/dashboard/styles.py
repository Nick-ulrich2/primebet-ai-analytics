"""Styles CSS et helpers visuels fidèles aux maquettes Brand Edition Primebet."""

from __future__ import annotations

import html

import streamlit as st

BRAND_CSS = """
<style>
  .stApp {
    background-color: #ffffff;
    color: #18181b;
  }
  section[data-testid="stSidebar"] {
    background-color: #fafaf9;
    border-right: 1px solid #e4e4e7;
  }
  section[data-testid="stSidebar"] div[data-testid="stRadio"] {
    width: 100% !important;
  }
  section[data-testid="stSidebar"] div[data-testid="stRadioGroup"],
  section[data-testid="stSidebar"] div[role="radiogroup"] {
    display: flex;
    flex-direction: column;
    align-items: stretch !important;
    gap: 0.55rem;
    width: 100% !important;
  }
  section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] > div,
  section[data-testid="stSidebar"] div[role="radiogroup"] > div {
    width: 100% !important;
    margin: 0 !important;
  }
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"] {
    width: 100% !important;
    display: flex !important;
    justify-content: flex-start !important;
    align-items: center !important;
    background-color: #ffffff !important;
    border: 1px solid #e4e4e7 !important;
    border-radius: 10px !important;
    padding: 0.65rem 1rem !important;
    margin: 0 !important;
    cursor: pointer !important;
    transition: background-color 0.16s ease, border-color 0.16s ease, transform 0.16s ease !important;
    box-shadow: 0 1px 2px rgba(24, 24, 27, 0.04) !important;
  }
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div {
    width: 100% !important;
    display: flex !important;
    justify-content: flex-start !important;
    align-items: center !important;
  }
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child {
    display: none !important;
  }
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:hover,
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-hovered] {
    background-color: #fef3c7 !important;
    border-color: #ffa400 !important;
    transform: translateX(3px);
  }
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:hover p,
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-hovered] p {
    font-weight: 800 !important;
    color: #18181b !important;
  }
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected],
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:has(input:checked) {
    background: linear-gradient(90deg, #fde68a 0%, #fffbeb 100%) !important;
    border: 1.5px solid #ffa400 !important;
    border-left: 4px solid #e73f38 !important;
    box-shadow: 0 2px 6px rgba(255, 164, 0, 0.18) !important;
  }
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected]:hover,
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:has(input:checked):hover {
    background: linear-gradient(90deg, #fcd34d 0%, #fef3c7 100%) !important;
  }
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"] p {
    font-size: 0.94rem !important;
    font-weight: 500 !important;
    color: #18181b !important;
    line-height: 1.3 !important;
    text-align: left !important;
    white-space: nowrap !important;
  }
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected] p,
  section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:has(input:checked) p {
    font-weight: 800 !important;
    color: #18181b !important;
  }
  section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] > div:nth-child(6),
  section[data-testid="stSidebar"] div[role="radiogroup"] > div:nth-child(6),
  section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] > div:nth-child(7),
  section[data-testid="stSidebar"] div[role="radiogroup"] > div:nth-child(7) {
    cursor: not-allowed !important;
  }
  section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] > div:nth-child(6) label[data-testid="stRadioOption"],
  section[data-testid="stSidebar"] div[role="radiogroup"] > div:nth-child(6) label[data-testid="stRadioOption"],
  section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] > div:nth-child(7) label[data-testid="stRadioOption"],
  section[data-testid="stSidebar"] div[role="radiogroup"] > div:nth-child(7) label[data-testid="stRadioOption"] {
    background-color: #f4f4f5 !important;
    border: 1px dashed #d4d4d8 !important;
    opacity: 0.65 !important;
    pointer-events: none !important;
    box-shadow: none !important;
    transform: none !important;
  }
  section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] > div:nth-child(6) label[data-testid="stRadioOption"] p,
  section[data-testid="stSidebar"] div[role="radiogroup"] > div:nth-child(6) label[data-testid="stRadioOption"] p,
  section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] > div:nth-child(7) label[data-testid="stRadioOption"] p,
  section[data-testid="stSidebar"] div[role="radiogroup"] > div:nth-child(7) label[data-testid="stRadioOption"] p {
    color: #71717a !important;
    font-weight: 500 !important;
  }
  .pb-breadcrumb {
    font-size: 0.72rem;
    font-weight: 700;
    color: #e73f38;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 0.15rem;
  }
  .pb-title {
    font-size: 1.65rem;
    font-weight: 800;
    color: #18181b;
    letter-spacing: -0.025em;
    margin: 0;
  }
  .pb-caption {
    font-size: 0.85rem;
    color: #52525b;
    margin-top: 0.2rem;
    margin-bottom: 0.8rem;
  }
  .pb-kpi {
    background: #ffffff;
    border: 1px solid #e4e4e7;
    border-radius: 10px;
    padding: 0.85rem 1rem;
    box-shadow: 0 1px 2px rgba(24, 24, 27, 0.04);
  }
  .pb-kpi.ink { border-top: 3px solid #18181b; }
  .pb-kpi.red { border-top: 3px solid #e73f38; }
  .pb-kpi.amber { border-top: 3px solid #ffa400; }
  .pb-kpi-label {
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #71717a;
  }
  .pb-kpi-value {
    font-size: 1.65rem;
    font-weight: 800;
    color: #18181b;
    line-height: 1.15;
    margin: 0.25rem 0;
    font-variant-numeric: tabular-nums;
  }
  .pb-pill {
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 700;
    padding: 0.15rem 0.55rem;
    border-radius: 999px;
    border: 1px solid #e4e4e7;
    background: #f4f4f5;
    color: #52525b;
  }
  .pb-pill.live { background: #f0fdf4; color: #15803d; border-color: #86efac; }
  .pb-pill.live-pulse {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    background: #f0fdf4;
    color: #15803d;
    border-color: #86efac;
    animation: pb-breathe 1.8s ease-in-out infinite;
    transform-origin: center;
  }
  .pb-live-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #16a34a;
    display: inline-block;
  }
  @keyframes pb-breathe {
    0%   { transform: scale(1);    box-shadow: 0 0 0 0 rgba(22, 163, 74, 0.35); }
    50%  { transform: scale(1.06); box-shadow: 0 0 0 6px rgba(22, 163, 74, 0); }
    100% { transform: scale(1);    box-shadow: 0 0 0 0 rgba(22, 163, 74, 0); }
  }
  .pb-pill.amber { background: #fffbeb; color: #b45309; border-color: #fde68a; }
  .pb-pill.red { background: #fef2f2; color: #b91c1c; border-color: #fecaca; }
  .pb-card {
    background: #ffffff;
    border: 1px solid #e4e4e7;
    border-radius: 10px;
    padding: 1rem 1.1rem;
    margin-bottom: 0.75rem;
    box-shadow: 0 1px 2px rgba(24, 24, 27, 0.04);
  }
  .pb-card.highlight {
    border: 1.5px solid #ffa400;
    background: linear-gradient(180deg, #fffbeb 0%, #ffffff 100%);
  }
  .pb-card.vip {
    border-top: 3px solid #e73f38;
  }
  .pb-market-chip {
    font-size: 0.78rem;
    font-weight: 700;
    color: #b45309;
    background: #fffbeb;
    border: 1px solid #fde68a;
    border-radius: 8px;
    padding: 0.45rem 0.7rem;
    text-align: center;
    margin: 0.4rem 0;
  }
  div.stButton button,
  div.stButton button p,
  div.stDownloadButton button,
  div.stDownloadButton button p,
  div.stFormSubmitButton button,
  div.stFormSubmitButton button p {
    white-space: nowrap !important;
  }
</style>
"""


def inject_brand_css() -> None:
    """Injecte la charte Brand Edition (#ffa400 / #e73f38 / #18181b) dans Streamlit."""
    st.markdown(BRAND_CSS, unsafe_allow_html=True)


def render_page_header(breadcrumb: str, title: str, caption: str) -> None:
    """Affiche l'en-tête uniforme de chaque vue du dashboard."""
    bc_html = f'<div class="pb-breadcrumb">{html.escape(breadcrumb)}</div>' if breadcrumb else ""
    cap_html = f'<div class="pb-caption">{html.escape(caption)}</div>' if caption else ""
    st.markdown(
        f"""
        {bc_html}
        <h1 class="pb-title">{html.escape(title)}</h1>
        {cap_html}
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    badge: str,
    accent: str = "ink",
    badge_tone: str = "",
    value_color: str = "#18181b",
) -> None:
    """Affiche une carte KPI à bordure supérieure colorée."""
    st.markdown(
        f"""
        <div class="pb-kpi {html.escape(accent)}">
          <div class="pb-kpi-label">{html.escape(label)}</div>
          <div class="pb-kpi-value" style="color:{html.escape(value_color)};">{html.escape(value)}</div>
          <span class="pb-pill {html.escape(badge_tone)}">{html.escape(badge)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
