"""
app.py - TaskFlow Personal Task Manager & Gemini AI Study Companion.

A dark Midnight Plum & Deep Violet productivity SaaS dashboard backed by SQLite
(tasks.db) and powered by the official Google Gen AI SDK (google-genai).

Pages:
- Dashboard: Live KPIs, Circular Progress, Productivity Overview, Today's Priorities,
             Plotly charts, Gemini AI Study Briefing, and Upcoming Tasks
- Add Task: Validated task creation form (with description) saved to SQLite
- All Tasks: Search, priority/status filters, detail view, quick complete, edit & delete
- Calendar: Interactive monthly calendar with priority indicators and inline editing
- Task Analytics: Live SQL aggregations, circular completion ring, and insights
- Study Assistant: Glowing purple AI orb, conversational Gemini chat grounded in SQLite
"""

from __future__ import annotations

import calendar
import html
from datetime import date, timedelta
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import database as db
import gemini_assistant as gemini

# ---------------------------------------------------------------------------
# Page Configuration & Initialization
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="TaskFlow — Personal Task Manager",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Ensure SQLite database exists and safe migrations are applied on startup
db.init_db()

# ---------------------------------------------------------------------------
# Design Tokens (Midnight Plum, Deep Violet, Lavender, Mint & Peach)
# ---------------------------------------------------------------------------
COLORS = {
    "bg_main": "#0D0A16",
    "bg_sidebar": "#130F21",
    "bg_card": "#19142B",
    "bg_elevated": "#221B3A",
    "accent_primary": "#8B5CF6",
    "accent_lavender": "#C084FC",
    "accent_secondary": "#38BDF8",
    "mint": "#34D399",
    "peach": "#FDBA74",
    "warning": "#FBBF24",
    "danger": "#FB7185",
    "text_main": "#F5F3FF",
    "text_muted": "#A5A0BD",
    "border": "#2F264F",
}

NAV_ITEMS = [
    ("Dashboard", "◈  Dashboard"),
    ("Add Task", "＋  Add Task"),
    ("All Tasks", "☰  All Tasks"),
    ("Calendar", "◫  Calendar"),
    ("Task Analytics", "◔  Task Analytics"),
    ("Study Assistant", "✦  Study Assistant"),
]

# Crisp inline Lucide-style SVGs
ICONS = {
    "logo": '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="5"/><path d="m8 12 2.5 2.5L16 9"/></svg>',
    "layers": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/></svg>',
    "clock": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    "zap": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>',
    "check_circle": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    "calendar": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="4" rx="2"/><line x1="16" x2="16" y1="2" y2="6"/><line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/></svg>',
}


# ---------------------------------------------------------------------------
# Session State Helpers
# ---------------------------------------------------------------------------
def init_session_state() -> None:
    """Initialize required Streamlit session state variables."""
    today = date.today()
    defaults: dict[str, Any] = {
        "current_page": "Dashboard",
        "editing_task_id": None,
        "deleting_task_id": None,
        "viewing_task_id": None,
        "flash_message": None,
        "calendar_year": today.year,
        "calendar_month": today.month,
        "calendar_selected_date": today.isoformat(),
        "calendar_editing_task_id": None,
        "assistant_messages": [],
        "assistant_context_sig": None,
        "dashboard_ai_cache": None,
        "dashboard_ai_sig": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def navigate_to(page_name: str) -> None:
    """Switch active page and reset transient inline edit/delete panels."""
    st.session_state["current_page"] = page_name
    st.session_state["editing_task_id"] = None
    st.session_state["deleting_task_id"] = None
    st.session_state["viewing_task_id"] = None
    st.session_state["calendar_editing_task_id"] = None


def set_flash(level: str, message: str) -> None:
    """Store a one-shot notification message across st.rerun()."""
    st.session_state["flash_message"] = (level, message)


def render_flash() -> None:
    """Display and clear any pending flash notification."""
    flash = st.session_state.get("flash_message")
    if not flash:
        return
    level, message = flash
    st.session_state["flash_message"] = None
    if level == "success":
        st.success(message)
    elif level == "warning":
        st.warning(message)
    elif level == "error":
        st.error(message)
    else:
        st.info(message)


def invalidate_ai_caches() -> None:
    """Force Gemini dashboard recommendations to refresh on next render after DB writes."""
    st.session_state["dashboard_ai_sig"] = None


def render_html(markup: str) -> None:
    """Render HTML/CSS cleanly in Streamlit without CommonMark indented-code blocks."""
    compact = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(compact, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Custom Midnight Plum & Deep Violet CSS + Glowing Purple Orb
# ---------------------------------------------------------------------------
def inject_custom_css() -> None:
    """Inject premium Midnight Plum & Violet dark theme CSS and lightweight animations."""
    render_html(f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        :root {{
            --bg-main: {COLORS['bg_main']};
            --bg-sidebar: {COLORS['bg_sidebar']};
            --bg-card: {COLORS['bg_card']};
            --bg-elevated: {COLORS['bg_elevated']};
            --accent-primary: {COLORS['accent_primary']};
            --accent-lavender: {COLORS['accent_lavender']};
            --accent-secondary: {COLORS['accent_secondary']};
            --mint: {COLORS['mint']};
            --peach: {COLORS['peach']};
            --warning: {COLORS['warning']};
            --danger: {COLORS['danger']};
            --text-main: {COLORS['text_main']};
            --text-muted: {COLORS['text_muted']};
            --border-subtle: {COLORS['border']};
        }}

        @keyframes fadeInUp {{
            from {{ opacity: 0; transform: translateY(8px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}

        @keyframes fadeInSoft {{
            from {{ opacity: 0; }}
            to {{ opacity: 1; }}
        }}

        @keyframes orbPulse {{
            0%, 100% {{
                transform: scale(1);
                box-shadow: 0 0 22px rgba(139, 92, 246, 0.55), 0 0 46px rgba(192, 132, 252, 0.28);
            }}
            50% {{
                transform: scale(1.045);
                box-shadow: 0 0 30px rgba(167, 139, 250, 0.72), 0 0 60px rgba(192, 132, 252, 0.36);
            }}
        }}

        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
            }}
        }}

        /* Base App & Midnight Plum Gradient Canvas */
        html, body, [class*="css"], .stApp {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background-color: var(--bg-main);
            color: var(--text-main);
        }}

        .stApp {{
            background:
                radial-gradient(circle at 12% 8%, rgba(139, 92, 246, 0.14), transparent 36%),
                radial-gradient(circle at 88% 12%, rgba(192, 132, 252, 0.09), transparent 34%),
                var(--bg-main);
        }}

        .block-container {{
            padding-top: 1.85rem;
            padding-bottom: 3rem;
            max-width: 1340px;
        }}

        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}
        header[data-testid="stHeader"] {{
            background: rgba(13, 10, 22, 0.72);
            backdrop-filter: blur(10px);
        }}

        /* Sidebar Styling */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #151026 0%, #100C1C 100%);
            border-right: 1px solid var(--border-subtle);
        }}

        section[data-testid="stSidebar"] .block-container {{
            padding-top: 1.4rem;
        }}

        .sidebar-brand {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 0.45rem 0.25rem 1.15rem 0.25rem;
            border-bottom: 1px solid var(--border-subtle);
            margin-bottom: 1.1rem;
        }}

        .sidebar-logo-badge {{
            width: 40px;
            height: 40px;
            border-radius: 12px;
            background: linear-gradient(135deg, rgba(139, 92, 246, 0.32), rgba(192, 132, 252, 0.18));
            border: 1px solid rgba(192, 132, 252, 0.42);
            color: #E9D5FF;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
            box-shadow: 0 4px 14px rgba(139, 92, 246, 0.22);
        }}

        .sidebar-brand-title {{
            font-size: 1.15rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: var(--text-main);
            line-height: 1.2;
        }}

        .sidebar-brand-sub {{
            font-size: 0.74rem;
            color: var(--text-muted);
            margin-top: 2px;
        }}

        .sidebar-section-label {{
            font-size: 0.7rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #7E779E;
            margin: 0.25rem 0 0.6rem 0.25rem;
        }}

        /* Sidebar Navigation Buttons */
        section[data-testid="stSidebar"] .stButton > button {{
            justify-content: flex-start;
            border-radius: 12px;
            padding: 0.58rem 0.85rem;
            font-weight: 500;
            font-size: 0.9rem;
            border: 1px solid transparent;
            transition: background-color 180ms ease, border-color 180ms ease, transform 160ms ease, color 180ms ease;
        }}

        section[data-testid="stSidebar"] .stButton > button[kind="secondary"] {{
            background-color: transparent;
            color: var(--text-muted);
        }}

        section[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {{
            background-color: rgba(34, 27, 58, 0.88);
            border-color: var(--border-subtle);
            color: var(--text-main);
            transform: translateX(2px);
        }}

        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {{
            background: linear-gradient(135deg, rgba(139, 92, 246, 0.28), rgba(192, 132, 252, 0.16));
            border: 1px solid rgba(167, 139, 250, 0.52);
            color: #FAF5FF;
            box-shadow: 0 4px 16px rgba(139, 92, 246, 0.2);
        }}

        section[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {{
            background: linear-gradient(135deg, rgba(139, 92, 246, 0.36), rgba(192, 132, 252, 0.22));
        }}

        .sidebar-stats-box {{
            margin-top: 1.35rem;
            padding: 0.95rem 1rem;
            border-radius: 14px;
            background: rgba(25, 20, 43, 0.92);
            border: 1px solid var(--border-subtle);
            box-shadow: 0 8px 20px rgba(5, 3, 12, 0.35);
            font-size: 0.82rem;
            color: var(--text-muted);
            animation: fadeInSoft 260ms ease-out;
        }}

        .sidebar-stat-row {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0.25rem 0;
        }}

        .sidebar-stat-val {{
            color: var(--text-main);
            font-weight: 600;
        }}

        /* Main Buttons */
        .stButton > button, .stFormSubmitButton > button {{
            border-radius: 11px;
            font-weight: 500;
            transition: all 180ms ease;
        }}

        .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{
            background: linear-gradient(135deg, #8B5CF6, #7C3AED);
            border: 1px solid rgba(192, 132, 252, 0.4);
            color: #FFFFFF;
        }}

        .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{
            background: linear-gradient(135deg, #9333EA, #6D28D9);
            transform: translateY(-1px);
            box-shadow: 0 6px 18px rgba(139, 92, 246, 0.34);
        }}

        .stButton > button[kind="secondary"] {{
            background-color: var(--bg-elevated);
            border: 1px solid var(--border-subtle);
            color: var(--text-main);
        }}

        .stButton > button[kind="secondary"]:hover {{
            border-color: rgba(167, 139, 250, 0.45);
            background-color: #2B2248;
            transform: translateY(-1px);
        }}

        /* Page Header Banner */
        .page-header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            flex-wrap: wrap;
            gap: 12px;
            padding-bottom: 1.1rem;
            margin-bottom: 1.4rem;
            border-bottom: 1px solid var(--border-subtle);
            animation: fadeInUp 240ms ease-out;
        }}

        .page-title {{
            font-size: 1.85rem;
            font-weight: 700;
            letter-spacing: -0.025em;
            color: var(--text-main);
            margin: 0;
            line-height: 1.2;
        }}

        .page-subtitle {{
            font-size: 0.95rem;
            color: var(--text-muted);
            margin-top: 0.3rem;
        }}

        .date-pill {{
            display: inline-flex;
            align-items: center;
            gap: 7px;
            padding: 0.44rem 0.9rem;
            border-radius: 999px;
            background: rgba(25, 20, 43, 0.95);
            border: 1px solid var(--border-subtle);
            color: #D8B4FE;
            font-size: 0.82rem;
            font-weight: 500;
        }}

        /* Floating Rounded Panels & KPI Cards */
        .kpi-card {{
            background: linear-gradient(180deg, rgba(28, 22, 48, 0.96), rgba(21, 17, 37, 0.98));
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 1.15rem 1.2rem;
            position: relative;
            overflow: hidden;
            box-shadow: 0 10px 26px rgba(6, 4, 14, 0.42);
            transition: transform 200ms ease, border-color 200ms ease, box-shadow 200ms ease;
            animation: fadeInUp 280ms ease-out both;
            margin-bottom: 0.75rem;
        }}

        .kpi-card:hover {{
            transform: translateY(-3px);
            border-color: rgba(192, 132, 252, 0.38);
            box-shadow: 0 14px 30px rgba(10, 6, 24, 0.55);
        }}

        .kpi-top-row {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.8rem;
        }}

        .kpi-label {{
            font-size: 0.82rem;
            font-weight: 500;
            color: var(--text-muted);
        }}

        .kpi-icon {{
            width: 34px;
            height: 34px;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
        }}

        .kpi-value {{
            font-size: 2rem;
            font-weight: 700;
            letter-spacing: -0.03em;
            color: var(--text-main);
            line-height: 1.1;
            margin-bottom: 0.35rem;
        }}

        .kpi-caption {{
            font-size: 0.76rem;
            color: #8F89AA;
        }}

        .panel-card {{
            background: linear-gradient(180deg, rgba(26, 21, 45, 0.96), rgba(21, 17, 36, 0.98));
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 1.2rem 1.35rem;
            box-shadow: 0 10px 26px rgba(6, 4, 14, 0.36);
            animation: fadeInUp 280ms ease-out both;
            margin-bottom: 0.9rem;
        }}

        .panel-title {{
            font-size: 1.02rem;
            font-weight: 600;
            color: var(--text-main);
            margin-bottom: 0.2rem;
        }}

        .panel-desc {{
            font-size: 0.82rem;
            color: var(--text-muted);
            margin-bottom: 0.9rem;
        }}

        /* Glowing Purple AI Orb */
        .ai-orb-wrap {{
            display: flex;
            align-items: center;
            gap: 16px;
        }}

        .ai-orb {{
            width: 52px;
            height: 52px;
            border-radius: 50%;
            background: radial-gradient(circle at 32% 30%, #F3E8FF 0%, #C084FC 28%, #8B5CF6 62%, #4C1D95 100%);
            border: 1px solid rgba(233, 213, 255, 0.55);
            flex-shrink: 0;
            animation: orbPulse 3.2s ease-in-out infinite;
        }}

        .ai-orb-sm {{
            width: 34px;
            height: 34px;
            border-radius: 50%;
            background: radial-gradient(circle at 32% 30%, #F3E8FF 0%, #C084FC 30%, #8B5CF6 65%, #4C1D95 100%);
            border: 1px solid rgba(233, 213, 255, 0.5);
            flex-shrink: 0;
            animation: orbPulse 3.2s ease-in-out infinite;
        }}

        .ai-briefing-card {{
            background: linear-gradient(135deg, rgba(139, 92, 246, 0.16), rgba(34, 27, 58, 0.96) 45%, rgba(25, 20, 43, 0.98));
            border: 1px solid rgba(167, 139, 250, 0.36);
            border-radius: 18px;
            padding: 1.25rem 1.4rem;
            box-shadow: 0 12px 32px rgba(15, 8, 34, 0.5);
            animation: fadeInUp 280ms ease-out both;
            margin-bottom: 1rem;
        }}

        /* Chat Bubbles */
        .chat-bubble-user {{
            background: linear-gradient(135deg, rgba(139, 92, 246, 0.3), rgba(124, 58, 237, 0.22));
            border: 1px solid rgba(192, 132, 252, 0.38);
            border-radius: 16px 16px 4px 16px;
            padding: 0.85rem 1.05rem;
            margin: 0.45rem 0 0.45rem auto;
            max-width: 84%;
            color: #FAF5FF;
            box-shadow: 0 6px 18px rgba(10, 6, 24, 0.3);
            animation: fadeInUp 200ms ease-out;
        }}

        .chat-bubble-assistant {{
            background: linear-gradient(180deg, rgba(30, 24, 52, 0.98), rgba(23, 18, 40, 0.98));
            border: 1px solid rgba(139, 92, 246, 0.3);
            border-radius: 16px 16px 16px 4px;
            padding: 0.95rem 1.15rem;
            margin: 0.45rem auto 0.65rem 0;
            max-width: 90%;
            color: var(--text-main);
            box-shadow: 0 8px 22px rgba(6, 4, 14, 0.36);
            animation: fadeInUp 220ms ease-out;
        }}

        .chat-role-label {{
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            margin-bottom: 0.35rem;
        }}

        /* Badges */
        .badge {{
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 0.2rem 0.62rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            white-space: nowrap;
        }}

        .badge-dot {{
            width: 6px;
            height: 6px;
            border-radius: 50%;
            display: inline-block;
        }}

        .prio-high {{
            background: rgba(251, 113, 133, 0.16);
            color: #FDA4AF;
            border: 1px solid rgba(251, 113, 133, 0.35);
        }}
        .prio-medium {{
            background: rgba(253, 186, 116, 0.15);
            color: #FDBA74;
            border: 1px solid rgba(253, 186, 116, 0.34);
        }}
        .prio-low {{
            background: rgba(52, 211, 153, 0.14);
            color: #6EE7B7;
            border: 1px solid rgba(52, 211, 153, 0.32);
        }}

        .status-pending {{
            background: rgba(253, 186, 116, 0.14);
            color: #FDBA74;
            border: 1px solid rgba(253, 186, 116, 0.32);
        }}
        .status-inprogress {{
            background: rgba(192, 132, 252, 0.15);
            color: #D8B4FE;
            border: 1px solid rgba(192, 132, 252, 0.34);
        }}
        .status-completed {{
            background: rgba(52, 211, 153, 0.15);
            color: #6EE7B7;
            border: 1px solid rgba(52, 211, 153, 0.32);
        }}

        .urgency-overdue {{
            background: rgba(251, 113, 133, 0.18);
            color: #FB7185;
            border: 1px solid rgba(251, 113, 133, 0.42);
        }}
        .urgency-soon {{
            background: rgba(253, 186, 116, 0.15);
            color: #FDBA74;
            border: 1px solid rgba(253, 186, 116, 0.34);
        }}
        .urgency-upcoming {{
            background: rgba(165, 160, 189, 0.12);
            color: #C4B5FD;
            border: 1px solid rgba(165, 160, 189, 0.25);
        }}

        /* Empty State */
        .empty-state {{
            background: rgba(25, 20, 43, 0.85);
            border: 1px dashed #3B2F63;
            border-radius: 16px;
            padding: 2rem 1.4rem;
            text-align: center;
            color: var(--text-muted);
            animation: fadeInSoft 250ms ease-out;
        }}

        .empty-state-title {{
            font-size: 1rem;
            font-weight: 600;
            color: var(--text-main);
            margin-bottom: 0.35rem;
        }}

        .empty-state-sub {{
            font-size: 0.86rem;
            color: var(--text-muted);
        }}

        /* Forms & Inputs */
        div[data-testid="stForm"] {{
            background: linear-gradient(180deg, rgba(26, 21, 45, 0.96), rgba(21, 17, 36, 0.98));
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 1.35rem 1.45rem;
            box-shadow: 0 10px 26px rgba(6, 4, 14, 0.38);
            animation: fadeInUp 260ms ease-out;
        }}

        div[data-testid="stMetric"] {{
            background: linear-gradient(180deg, rgba(26, 21, 45, 0.96), rgba(21, 17, 36, 0.98));
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 1rem 1.15rem;
            transition: transform 180ms ease, border-color 180ms ease;
        }}

        div[data-testid="stMetric"]:hover {{
            transform: translateY(-2px);
            border-color: rgba(192, 132, 252, 0.42);
        }}

        div[data-baseweb="input"] > div,
        div[data-baseweb="textarea"] > div,
        div[data-baseweb="select"] > div,
        div[data-testid="stDateInput"] > div > div {{
            background-color: var(--bg-elevated) !important;
            border-color: var(--border-subtle) !important;
            border-radius: 11px !important;
            color: var(--text-main) !important;
        }}

        div[data-baseweb="input"] input,
        div[data-baseweb="textarea"] textarea {{
            color: var(--text-main) !important;
        }}

        div[data-testid="stAlert"] {{
            border-radius: 12px;
            animation: fadeInSoft 220ms ease-out;
        }}

        /* Task Table */
        .task-table-header {{
            background-color: var(--bg-elevated);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 0.65rem 0.9rem;
            margin-bottom: 0.5rem;
            font-size: 0.76rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--text-muted);
        }}

        .task-row-divider {{
            height: 1px;
            background-color: var(--border-subtle);
            margin: 0.35rem 0 0.65rem 0;
        }}

        .task-id-chip {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.8rem;
            color: #C4B5FD;
            background-color: var(--bg-elevated);
            border: 1px solid var(--border-subtle);
            border-radius: 7px;
            padding: 0.18rem 0.5rem;
            display: inline-block;
        }}

        .task-name-text {{
            font-size: 0.93rem;
            font-weight: 500;
            color: var(--text-main);
            word-break: break-word;
        }}

        .task-name-done {{
            color: #7E779E;
            text-decoration: line-through;
        }}

        .progress-track {{
            width: 100%;
            height: 8px;
            background-color: var(--bg-elevated);
            border-radius: 999px;
            overflow: hidden;
            margin-top: 0.5rem;
        }}

        .progress-fill {{
            height: 100%;
            border-radius: 999px;
            background: linear-gradient(90deg, #8B5CF6, #C084FC, #34D399);
            transition: width 350ms ease;
        }}

        /* Monthly Calendar Grid */
        .cal-weekday-header {{
            text-align: center;
            font-size: 0.74rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #A5A0BD;
            padding: 0.45rem 0;
            background: rgba(34, 27, 58, 0.72);
            border-radius: 10px;
            margin-bottom: 0.35rem;
        }}

        .cal-cell {{
            background: rgba(25, 20, 43, 0.92);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 0.5rem 0.55rem;
            min-height: 78px;
            margin-bottom: 0.25rem;
            transition: border-color 180ms ease, transform 180ms ease;
        }}

        .cal-cell-today {{
            border: 1px solid rgba(52, 211, 153, 0.72);
            box-shadow: inset 0 0 0 1px rgba(52, 211, 153, 0.22);
        }}

        .cal-cell-selected {{
            background: linear-gradient(180deg, rgba(139, 92, 246, 0.22), rgba(25, 20, 43, 0.98));
            border: 1px solid rgba(192, 132, 252, 0.78);
        }}

        .cal-cell-muted {{
            background: rgba(17, 13, 29, 0.45);
            border: 1px dashed rgba(47, 38, 79, 0.55);
            border-radius: 12px;
            min-height: 78px;
            padding: 0.5rem 0.55rem;
            margin-bottom: 0.25rem;
            color: #4E466E;
        }}

        .cal-dots {{
            display: flex;
            flex-wrap: wrap;
            gap: 4px;
            margin-top: 0.4rem;
        }}

        .cal-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            display: inline-block;
        }}
        </style>
        """)


# ---------------------------------------------------------------------------
# UI Helper Components
# ---------------------------------------------------------------------------
def priority_badge_html(priority: str) -> str:
    """Return colored HTML badge for task priority."""
    cls_map = {
        "High": ("prio-high", "#FB7185"),
        "Medium": ("prio-medium", "#FDBA74"),
        "Low": ("prio-low", "#34D399"),
    }
    cls, dot = cls_map.get(priority, ("prio-low", "#34D399"))
    safe = html.escape(priority)
    return (
        f'<span class="badge {cls}">'
        f'<span class="badge-dot" style="background:{dot};"></span>{safe}</span>'
    )


def status_badge_html(status: str) -> str:
    """Return colored HTML badge for task status."""
    cls_map = {
        "Pending": ("status-pending", "#FDBA74"),
        "In Progress": ("status-inprogress", "#C084FC"),
        "Completed": ("status-completed", "#34D399"),
    }
    cls, dot = cls_map.get(status, ("status-pending", "#FDBA74"))
    safe = html.escape(status)
    return (
        f'<span class="badge {cls}">'
        f'<span class="badge-dot" style="background:{dot};"></span>{safe}</span>'
    )


def urgency_badge_html(urgency: str, days_remaining: int) -> str:
    """Return colored deadline urgency pill for upcoming/overdue tasks."""
    if urgency == "Overdue":
        label = f"Overdue ({abs(days_remaining)}d)"
        cls = "urgency-overdue"
    elif urgency == "Due Today":
        label = "Due Today"
        cls = "urgency-soon"
    elif urgency == "Due Soon":
        label = f"In {days_remaining}d"
        cls = "urgency-soon"
    else:
        label = f"In {days_remaining}d"
        cls = "urgency-upcoming"
    return f'<span class="badge {cls}">{html.escape(label)}</span>'


def circular_progress_svg(percentage: float, size: int = 92) -> str:
    """Render an SVG circular progress indicator ring in mint & lavender."""
    pct = min(max(float(percentage), 0.0), 100.0)
    radius = 36
    circumference = 2 * 3.14159265 * radius
    offset = circumference * (1.0 - pct / 100.0)
    svg = (
        f'<svg width="{size}" height="{size}" viewBox="0 0 92 92" style="flex-shrink:0;">'
        '<defs><linearGradient id="tfRingGrad" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#C084FC"/><stop offset="100%" stop-color="#34D399"/>'
        '</linearGradient></defs>'
        f'<circle cx="46" cy="46" r="{radius}" fill="none" stroke="#2B2248" stroke-width="8"/>'
        f'<circle cx="46" cy="46" r="{radius}" fill="none" stroke="url(#tfRingGrad)" stroke-width="8" '
        f'stroke-linecap="round" stroke-dasharray="{circumference:.2f}" '
        f'stroke-dashoffset="{offset:.2f}" transform="rotate(-90 46 46)"/>'
        f'<text x="46" y="49" text-anchor="middle" fill="#F5F3FF" font-size="16" font-weight="700" '
        f'font-family="Inter, sans-serif">{pct:.0f}%</text></svg>'
    )
    return svg


def render_kpi_card(
    title: str,
    value: int | str,
    caption: str,
    icon_svg: str,
    accent_hex: str,
    bg_tint: str,
) -> None:
    """Render a styled Midnight Plum KPI card with hover lift and icon badge."""
    render_html(f"""
        <div class="kpi-card" style="border-top: 2px solid {accent_hex};">
            <div class="kpi-top-row">
                <span class="kpi-label">{html.escape(title)}</span>
                <div class="kpi-icon" style="background:{bg_tint}; color:{accent_hex};">
                    {icon_svg}
                </div>
            </div>
            <div class="kpi-value">{html.escape(str(value))}</div>
            <div class="kpi-caption">{html.escape(caption)}</div>
        </div>
        """)


def render_empty_state(title: str, subtitle: str) -> None:
    """Render a clean dark empty state card."""
    render_html(f"""
        <div class="empty-state">
            <div class="empty-state-title">{html.escape(title)}</div>
            <div class="empty-state-sub">{html.escape(subtitle)}</div>
        </div>
        """)


def render_page_header(title: str, subtitle: str, show_date: bool = True) -> None:
    """Render consistent page header with optional current date pill."""
    today_label = date.today().strftime("%A, %b %d, %Y")
    date_html = (
        f'<div class="date-pill">{ICONS["calendar"]}<span>{today_label}</span></div>'
        if show_date
        else ""
    )
    render_html(f"""
        <div class="page-header">
            <div>
                <h1 class="page-title">{html.escape(title)}</h1>
                <div class="page-subtitle">{html.escape(subtitle)}</div>
            </div>
            {date_html}
        </div>
        """)


# ---------------------------------------------------------------------------
# Plotly Chart Builders
# ---------------------------------------------------------------------------
def build_status_donut_chart(status_summary: dict[str, int]) -> go.Figure:
    """Build dark-themed Plotly donut chart for task status distribution."""
    labels = ["Pending", "In Progress", "Completed"]
    values = [status_summary.get(lbl, 0) for lbl in labels]
    colors = [COLORS["peach"], COLORS["accent_lavender"], COLORS["mint"]]
    total = sum(values)

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.64,
                marker=dict(colors=colors, line=dict(color=COLORS["bg_card"], width=3)),
                textinfo="percent+value",
                textfont=dict(color=COLORS["text_main"], size=12),
                hovertemplate="<b>%{label}</b><br>Tasks: %{value}<br>Share: %{percent}<extra></extra>",
                sort=False,
            )
        ]
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=COLORS["text_main"]),
        margin=dict(t=16, b=16, l=16, r=16),
        height=300,
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.12,
            xanchor="center",
            x=0.5,
            font=dict(color=COLORS["text_muted"], size=12),
        ),
        annotations=[
            dict(
                text=f"<b>{total}</b><br><span style='font-size:11px;color:#A5A0BD;'>Total</span>",
                x=0.5,
                y=0.5,
                font=dict(size=20, color=COLORS["text_main"]),
                showarrow=False,
            )
        ],
    )
    return fig


def build_priority_bar_chart(priority_summary: dict[str, int]) -> go.Figure:
    """Build dark-themed Plotly bar chart for priority distribution."""
    labels = ["High", "Medium", "Low"]
    values = [priority_summary.get(lbl, 0) for lbl in labels]
    colors = [COLORS["danger"], COLORS["peach"], COLORS["mint"]]

    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=values,
                marker=dict(color=colors, line=dict(width=0)),
                text=values,
                textposition="outside",
                textfont=dict(color=COLORS["text_main"], size=13),
                hovertemplate="<b>%{x} Priority</b><br>Tasks: %{y}<extra></extra>",
                width=0.46,
            )
        ]
    )
    max_val = max(values) if values else 0
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=COLORS["text_main"]),
        margin=dict(t=28, b=24, l=24, r=16),
        height=300,
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            tickfont=dict(color=COLORS["text_muted"], size=13),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="rgba(165, 160, 189, 0.12)",
            zeroline=False,
            dtick=1 if max_val <= 10 else None,
            range=[0, max(max_val + 1.5, 3)],
            tickfont=dict(color=COLORS["text_muted"], size=12),
        ),
    )
    return fig


# ---------------------------------------------------------------------------
# Sidebar Navigation
# ---------------------------------------------------------------------------
def render_sidebar() -> str:
    """Render sidebar logo, navigation menu, and live SQLite snapshot."""
    with st.sidebar:
        render_html(f"""
            <div class="sidebar-brand">
                <div class="sidebar-logo-badge">{ICONS['logo']}</div>
                <div>
                    <div class="sidebar-brand-title">TaskFlow</div>
                    <div class="sidebar-brand-sub">AI Study & Task Suite</div>
                </div>
            </div>
            <div class="sidebar-section-label">Workspace</div>
            """)

        active_page = st.session_state["current_page"]
        for page_name, display_label in NAV_ITEMS:
            is_active = active_page == page_name
            st.button(
                display_label,
                key=f"nav_{page_name}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
                on_click=navigate_to,
                args=(page_name,),
            )

        # Live SQLite mini-summary in sidebar
        total_count = db.get_total_tasks_count()
        pending_count = db.get_pending_tasks_count()
        overdue_count = db.get_overdue_tasks_count()

        overdue_color = COLORS["danger"] if overdue_count > 0 else COLORS["mint"]
        ai_status_dot = COLORS["mint"] if gemini.is_gemini_configured() else COLORS["peach"]
        ai_status_text = "Gemini Ready" if gemini.is_gemini_configured() else "API Key Needed"

        render_html(f"""
            <div class="sidebar-stats-box">
                <div style="font-weight:600; color:#F5F3FF; margin-bottom:0.45rem; font-size:0.8rem;">
                    Live Database Snapshot
                </div>
                <div class="sidebar-stat-row">
                    <span>Total Tasks</span>
                    <span class="sidebar-stat-val">{total_count}</span>
                </div>
                <div class="sidebar-stat-row">
                    <span>Pending</span>
                    <span class="sidebar-stat-val" style="color:{COLORS['peach']};">{pending_count}</span>
                </div>
                <div class="sidebar-stat-row">
                    <span>Overdue</span>
                    <span class="sidebar-stat-val" style="color:{overdue_color};">{overdue_count}</span>
                </div>
                <div style="margin-top:0.55rem; padding-top:0.5rem; border-top:1px solid #2F264F; font-size:0.74rem; display:flex; justify-content:space-between; align-items:center;">
                    <span style="color:#8F89AA;">SQLite • tasks.db</span>
                    <span style="color:{ai_status_dot}; font-weight:600;">● {ai_status_text}</span>
                </div>
            </div>
            """)

    return st.session_state["current_page"]


# ---------------------------------------------------------------------------
# Shared Edit & Detail Form Helper
# ---------------------------------------------------------------------------
def render_edit_form(
    task: dict[str, Any],
    state_key: str,
    form_prefix: str,
) -> None:
    """Render inline edit form (preserving description, priority, due date, status)."""
    task_id = task["task_id"]
    render_html(f"""
        <div class="panel-card" style="border-color: rgba(192, 132, 252, 0.5); background: #221B3A;">
            <div class="panel-title">Editing Task #{task_id}</div>
            <div class="panel-desc" style="margin-bottom:0;">Update details and save directly to SQLite.</div>
        </div>
        """)
    with st.form(f"{form_prefix}_{task_id}"):
        new_name = st.text_input("Task Name", value=task["task_name"], max_chars=200)
        new_desc = st.text_area(
            "Task Description",
            value=task.get("description", ""),
            max_chars=1000,
            height=90,
            placeholder="Optional notes, syllabus topics, or submission details...",
        )
        e1, e2, e3 = st.columns(3)
        with e1:
            new_priority = st.selectbox(
                "Priority",
                options=list(db.PRIORITIES),
                index=list(db.PRIORITIES).index(task["priority"]),
            )
        with e2:
            try:
                parsed_date = date.fromisoformat(task["due_date"])
            except ValueError:
                parsed_date = date.today()
            new_due = st.date_input("Due Date", value=parsed_date)
        with e3:
            new_status = st.selectbox(
                "Status",
                options=list(db.STATUSES),
                index=list(db.STATUSES).index(task["status"]),
            )

        save_col, cancel_col = st.columns(2)
        with save_col:
            save_clicked = st.form_submit_button("Save Changes", type="primary", use_container_width=True)
        with cancel_col:
            cancel_clicked = st.form_submit_button("Cancel", use_container_width=True)

    if cancel_clicked:
        st.session_state[state_key] = None
        st.rerun()

    if save_clicked:
        if not (new_name or "").strip():
            st.error("Task name cannot be empty.")
        else:
            try:
                updated = db.update_task(
                    task_id=task_id,
                    task_name=new_name,
                    priority=new_priority,
                    due_date=new_due,
                    status=new_status,
                    description=new_desc,
                )
                st.session_state[state_key] = None
                invalidate_ai_caches()
                if updated:
                    set_flash("success", f"Task #{task_id} updated successfully.")
                else:
                    set_flash("warning", f"Task #{task_id} could not be found.")
                st.rerun()
            except ValueError as err:
                st.error(str(err))


# ---------------------------------------------------------------------------
# Dashboard Gemini Recommendation Section
# ---------------------------------------------------------------------------
def _get_cached_dashboard_ai(
    all_tasks: list[dict[str, Any]],
    metrics: dict[str, Any],
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Fetch Gemini dashboard recommendation, refreshing whenever SQLite changes."""
    sig = gemini.compute_context_signature(all_tasks)
    if (
        not force_refresh
        and st.session_state.get("dashboard_ai_cache") is not None
        and st.session_state.get("dashboard_ai_sig") == sig
    ):
        return st.session_state["dashboard_ai_cache"]

    rec = gemini.generate_dashboard_recommendations(all_tasks, metrics)
    st.session_state["dashboard_ai_cache"] = rec
    st.session_state["dashboard_ai_sig"] = sig
    return rec


def render_dashboard_ai_section(
    all_tasks: list[dict[str, Any]],
    metrics: dict[str, Any],
) -> None:
    """Render Gemini-powered Dashboard Recommendations without replacing existing panels."""
    render_html("""
        <div class="ai-briefing-card">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
                <div class="ai-orb-wrap">
                    <div class="ai-orb-sm"></div>
                    <div>
                        <div style="font-size:1.05rem; font-weight:700; color:#FAF5FF;">
                            Gemini AI Study Briefing
                        </div>
                        <div style="font-size:0.8rem; color:#C4B5FD;">
                            Live recommendations grounded in your SQLite task records
                        </div>
                    </div>
                </div>
            </div>
        </div>
        """)

    btn_c1, btn_c2, _spacer = st.columns([1.8, 1.3, 4.9], gap="small")
    with btn_c1:
        st.button(
            "✦ Open Study Assistant",
            key="dash_open_assistant_btn",
            type="primary",
            use_container_width=True,
            on_click=navigate_to,
            args=("Study Assistant",),
        )
    with btn_c2:
        refresh_clicked = st.button(
            "↻ Refresh AI",
            key="dash_refresh_ai_btn",
            use_container_width=True,
        )

    if refresh_clicked:
        with st.spinner("Refreshing Gemini study recommendations..."):
            rec = _get_cached_dashboard_ai(all_tasks, metrics, force_refresh=True)
    else:
        rec = _get_cached_dashboard_ai(all_tasks, metrics, force_refresh=False)

    col_left, col_right = st.columns([1.1, 1.0], gap="medium")
    with col_left:
        steps_html = "".join(
            f"<li style='margin-bottom:0.3rem; color:#E2E8F0;'>{html.escape(step)}</li>"
            for step in rec.get("next_steps", [])
        )
        render_html(f"""
            <div class="panel-card" style="border-left: 3px solid #A78BFA; height:100%;">
                <div style="font-size:0.74rem; font-weight:600; text-transform:uppercase; letter-spacing:0.06em; color:#C084FC; margin-bottom:0.25rem;">
                    Top Recommended Task
                </div>
                <div style="font-size:1.05rem; font-weight:700; color:#F5F3FF; margin-bottom:0.45rem;">
                    {html.escape(rec.get('top_task', ''))}
                </div>
                <div style="font-size:0.86rem; color:#A5A0BD; margin-bottom:0.75rem;">
                    <strong style="color:#E9D5FF;">Why:</strong> {html.escape(rec.get('why_recommended', ''))}
                </div>
                <div style="font-size:0.76rem; font-weight:600; text-transform:uppercase; letter-spacing:0.05em; color:#34D399; margin-bottom:0.3rem;">
                    Suggested Next Steps
                </div>
                <ul style="margin:0; padding-left:1.15rem; font-size:0.85rem;">
                    {steps_html}
                </ul>
            </div>
            """)

    with col_right:
        plan_html = "".join(
            f"<li style='margin-bottom:0.35rem; color:#E2E8F0;'>{html.escape(item)}</li>"
            for item in rec.get("daily_study_plan", [])
        )
        note = rec.get("status_note") or ""
        note_color = COLORS["mint"] if rec.get("ok") else COLORS["peach"]
        render_html(f"""
            <div class="panel-card" style="border-left: 3px solid #34D399; height:100%;">
                <div style="font-size:0.74rem; font-weight:600; text-transform:uppercase; letter-spacing:0.06em; color:#34D399; margin-bottom:0.35rem;">
                    Daily Study Plan
                </div>
                <ol style="margin:0 0 0.75rem 0; padding-left:1.2rem; font-size:0.86rem;">
                    {plan_html}
                </ol>
                <div style="font-size:0.76rem; color:{note_color}; border-top:1px solid #2F264F; padding-top:0.5rem;">
                    {html.escape(note)}
                </div>
            </div>
            """)


# ---------------------------------------------------------------------------
# Page 1: Dashboard
# ---------------------------------------------------------------------------
def render_dashboard_page() -> None:
    """Render main overview dashboard with KPIs, Progress, Priorities, Charts, AI Briefing, and Upcoming Tasks."""
    render_page_header(
        "Welcome to TaskFlow",
        "Stay focused. Get things done.",
        show_date=True,
    )
    render_flash()

    # Fetch all metrics & tasks dynamically from SQLite
    all_tasks = db.get_all_tasks()
    metrics = db.get_analytics_metrics()
    total_tasks = metrics["total_tasks"]
    pending_tasks = metrics["pending_tasks"]
    in_progress_tasks = metrics["in_progress_tasks"]
    completed_tasks = metrics["completed_tasks"]
    overdue_tasks = metrics["overdue_tasks"]
    completion_pct = metrics["completion_percentage"]
    status_summary = metrics["status_summary"]
    priority_summary = metrics["priority_summary"]
    upcoming_tasks = metrics["upcoming_list"]
    todays_priorities = db.get_todays_priorities()

    # Four KPI Metric Cards
    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1:
        render_kpi_card(
            "Total Tasks",
            total_tasks,
            "All records in SQLite",
            ICONS["layers"],
            COLORS["accent_primary"],
            "rgba(139, 92, 246, 0.2)",
        )
    with c2:
        render_kpi_card(
            "Pending Tasks",
            pending_tasks,
            "Waiting to be started",
            ICONS["clock"],
            COLORS["peach"],
            "rgba(253, 186, 116, 0.16)",
        )
    with c3:
        render_kpi_card(
            "In Progress",
            in_progress_tasks,
            "Currently active work",
            ICONS["zap"],
            COLORS["accent_lavender"],
            "rgba(192, 132, 252, 0.16)",
        )
    with c4:
        render_kpi_card(
            "Completed Tasks",
            completed_tasks,
            f"{completion_pct}% completion rate",
            ICONS["check_circle"],
            COLORS["mint"],
            "rgba(52, 211, 153, 0.16)",
        )

    # Productivity Overview, Circular Progress & Today's Priorities
    ov_col, prio_col = st.columns([1.05, 1.35], gap="medium")
    with ov_col:
        ring_svg = circular_progress_svg(completion_pct)
        overdue_badge_color = COLORS["danger"] if overdue_tasks > 0 else COLORS["mint"]
        render_html(f"""
            <div class="panel-card">
                <div class="panel-title">Productivity Overview</div>
                <div class="panel-desc">Live task progress indicators from SQLite</div>
                <div style="display:flex; align-items:center; gap:18px; margin-bottom:0.85rem;">
                    {ring_svg}
                    <div style="flex:1;">
                        <div style="font-size:0.9rem; font-weight:600; color:#F5F3FF;">
                            {completed_tasks} of {total_tasks} completed
                        </div>
                        <div style="font-size:0.8rem; color:#A5A0BD; margin-top:0.2rem;">
                            Overdue: <strong style="color:{overdue_badge_color};">{overdue_tasks}</strong> &nbsp;•&nbsp;
                            Due Soon: <strong style="color:{COLORS['peach']};">{metrics['due_soon_tasks']}</strong>
                        </div>
                        <div class="progress-track">
                            <div class="progress-fill" style="width:{min(max(completion_pct, 0), 100)}%;"></div>
                        </div>
                    </div>
                </div>
            </div>
            """)

    with prio_col:
        render_html("""
            <div class="panel-card" style="margin-bottom:0.55rem;">
                <div class="panel-title">Today's Priorities</div>
                <div class="panel-desc" style="margin-bottom:0;">Tasks due today or overdue requiring immediate attention</div>
            </div>
            """)
        if not todays_priorities:
            render_empty_state(
                "No urgent deadlines for today",
                "You have zero overdue or due-today tasks pending.",
            )
        else:
            for item in todays_priorities[:3]:
                tid = item["task_id"]
                desc_preview = (item.get("description") or "").strip()
                desc_line = (
                    f"<div style='font-size:0.78rem; color:#A5A0BD; margin-top:0.25rem;'>{html.escape(desc_preview[:95])}</div>"
                    if desc_preview
                    else ""
                )
                is_past = item["due_date"] < date.today().isoformat()
                border_col = COLORS["danger"] if is_past else COLORS["peach"]
                render_html(f"""
                    <div class="panel-card" style="padding:0.7rem 1rem; margin-bottom:0.45rem; border-left:3px solid {border_col};">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
                            <span class="task-name-text">#{tid} {html.escape(item['task_name'])}</span>
                            <div style="display:flex; gap:6px; align-items:center;">
                                {priority_badge_html(item['priority'])}
                                {status_badge_html(item['status'])}
                            </div>
                        </div>
                        {desc_line}
                    </div>
                    """)

    render_html("<div style='height:0.35rem;'></div>")

    # Gemini AI Dashboard Recommendations Section (Section 3)
    render_dashboard_ai_section(all_tasks, metrics)

    # Charts Section (Preserved)
    chart_col1, chart_col2 = st.columns(2, gap="medium")
    with chart_col1:
        render_html("""
            <div class="panel-card">
                <div class="panel-title">Task Status Distribution</div>
                <div class="panel-desc">Live breakdown across Pending, In Progress, and Completed</div>
            </div>
            """)
        if total_tasks == 0:
            render_empty_state(
                "No status data yet",
                "Add your first task to visualize your workflow distribution.",
            )
        else:
            st.plotly_chart(
                build_status_donut_chart(status_summary),
                use_container_width=True,
                config={"displayModeBar": False},
            )

    with chart_col2:
        render_html("""
            <div class="panel-card">
                <div class="panel-title">Priority Distribution</div>
                <div class="panel-desc">Workload volume grouped by High, Medium, and Low priority</div>
            </div>
            """)
        if total_tasks == 0:
            render_empty_state(
                "No priority data yet",
                "Create tasks with different priorities to track urgency.",
            )
        else:
            st.plotly_chart(
                build_priority_bar_chart(priority_summary),
                use_container_width=True,
                config={"displayModeBar": False},
            )

    render_html("<div style='height:0.6rem;'></div>")

    # Upcoming Tasks Section (Preserved)
    head_left, head_right = st.columns([4, 1])
    with head_left:
        render_html("""
            <div style="margin-bottom:0.65rem;">
                <div class="panel-title" style="font-size:1.12rem;">Upcoming Tasks</div>
                <div class="panel-desc" style="margin-bottom:0;">Active deadlines sorted by urgency. Overdue and approaching tasks are highlighted.</div>
            </div>
            """)
    with head_right:
        st.button(
            "＋ Add Task",
            key="dash_add_btn",
            type="primary",
            use_container_width=True,
            on_click=navigate_to,
            args=("Add Task",),
        )

    if not upcoming_tasks:
        if total_tasks == 0:
            render_empty_state(
                "Your task board is empty",
                "Click '＋ Add Task' to create your first task and start tracking deadlines.",
            )
        else:
            render_empty_state(
                "All caught up!",
                "Every task in your workspace is marked Completed.",
            )
    else:
        for task in upcoming_tasks[:8]:
            task_id = task["task_id"]
            is_overdue = task["urgency"] == "Overdue"
            border_accent = (
                "border-left: 3px solid #FB7185;"
                if is_overdue
                else (
                    "border-left: 3px solid #FDBA74;"
                    if task["urgency"] in ("Due Today", "Due Soon")
                    else "border-left: 3px solid #2F264F;"
                )
            )
            desc_text = (task.get("description") or "").strip()
            desc_html = (
                f"<div style='font-size:0.8rem; color:#A5A0BD; margin-top:0.35rem;'>{html.escape(desc_text)}</div>"
                if desc_text
                else ""
            )
            render_html(f"""
                <div class="panel-card" style="padding:0.85rem 1.1rem; margin-bottom:0.55rem; {border_accent}">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                        <div style="display:flex; align-items:center; gap:10px; min-width:220px;">
                            <span class="task-id-chip">#{task_id}</span>
                            <span class="task-name-text">{html.escape(task['task_name'])}</span>
                        </div>
                        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                            {urgency_badge_html(task['urgency'], task['days_remaining'])}
                            {priority_badge_html(task['priority'])}
                            {status_badge_html(task['status'])}
                            <span style="font-size:0.82rem; color:#A5A0BD; margin-left:4px;">Due {html.escape(task['due_date'])}</span>
                        </div>
                    </div>
                    {desc_html}
                </div>
                """)
            btn_col, _spacer = st.columns([1.4, 6.6])
            with btn_col:
                if st.button("✓ Mark Done", key=f"dash_done_{task_id}", use_container_width=True):
                    db.update_task_status(task_id, "Completed")
                    invalidate_ai_caches()
                    set_flash("success", f"Marked task #{task_id} '{task['task_name']}' as Completed.")
                    st.rerun()


# ---------------------------------------------------------------------------
# Page 2: Add Task
# ---------------------------------------------------------------------------
def render_add_task_page() -> None:
    """Render task creation form (including description) with SQLite persistence."""
    render_page_header(
        "Add New Task",
        "Capture a new item, add notes or description, assign priority and deadline.",
        show_date=True,
    )
    render_flash()

    form_col, preview_col = st.columns([3, 2], gap="large")

    with form_col:
        with st.form("add_task_form", clear_on_submit=True):
            render_html('<div class="panel-title" style="margin-bottom:0.8rem;">Task Details</div>')
            task_name = st.text_input(
                "Task Name",
                placeholder="e.g., Complete DBMS Normalization Assignment",
                max_chars=200,
                help="Required. Enter a concise, actionable task title.",
            )
            task_description = st.text_area(
                "Task Description",
                placeholder="Optional notes, syllabus topics, deliverables, or steps...",
                max_chars=1000,
                height=100,
            )

            col_a, col_b = st.columns(2)
            with col_a:
                priority = st.selectbox(
                    "Priority",
                    options=list(db.PRIORITIES),
                    index=1,
                )
            with col_b:
                due_date_val = st.date_input(
                    "Due Date",
                    value=date.today(),
                )

            status = st.selectbox(
                "Status",
                options=list(db.STATUSES),
                index=0,
            )

            render_html("<div style='height:0.4rem;'></div>")
            submitted = st.form_submit_button(
                "Add Task",
                type="primary",
                use_container_width=True,
            )

        if submitted:
            if not (task_name or "").strip():
                st.error("Please enter a valid task name. Empty tasks cannot be saved.")
            else:
                try:
                    new_id = db.add_task(
                        task_name=task_name,
                        priority=priority,
                        due_date=due_date_val,
                        status=status,
                        description=task_description,
                    )
                    invalidate_ai_caches()
                    set_flash(
                        "success",
                        f"Task #{new_id} '{task_name.strip()}' added successfully to tasks.db.",
                    )
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))
                except Exception as exc:
                    st.error(f"Database error while adding task: {exc}")

    with preview_col:
        render_html("""
            <div class="panel-card">
                <div class="panel-title">Recently Added Tasks</div>
                <div class="panel-desc">Latest persisted entries from SQLite</div>
            </div>
            """)
        recent_tasks = sorted(
            db.get_all_tasks(),
            key=lambda item: item["task_id"],
            reverse=True,
        )[:5]

        if not recent_tasks:
            render_empty_state(
                "No tasks recorded yet",
                "Submitted tasks will appear here immediately.",
            )
        else:
            for t in recent_tasks:
                desc_snippet = (t.get("description") or "").strip()
                desc_block = (
                    f"<div style='font-size:0.78rem; color:#A5A0BD; margin:0.25rem 0 0.4rem 0;'>{html.escape(desc_snippet[:110])}</div>"
                    if desc_snippet
                    else ""
                )
                render_html(f"""
                    <div class="panel-card" style="padding:0.8rem 1rem; margin-bottom:0.55rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:0.35rem;">
                            <span class="task-name-text">{html.escape(t['task_name'])}</span>
                            <span class="task-id-chip">#{t['task_id']}</span>
                        </div>
                        {desc_block}
                        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                            {priority_badge_html(t['priority'])}
                            {status_badge_html(t['status'])}
                            <span style="font-size:0.78rem; color:#A5A0BD;">Due {html.escape(t['due_date'])}</span>
                        </div>
                    </div>
                    """)


# ---------------------------------------------------------------------------
# Page 3: All Tasks
# ---------------------------------------------------------------------------
def render_task_detail_panel(task: dict[str, Any]) -> None:
    """Display full task details including description and deadline metadata."""
    tid = task["task_id"]
    desc = (task.get("description") or "").strip() or "No description added for this task."
    render_html(f"""
        <div class="panel-card" style="border-color: rgba(52, 211, 153, 0.45); background: #1E1835;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:0.5rem;">
                <div class="panel-title" style="margin:0;">Task Details — #{tid} {html.escape(task['task_name'])}</div>
                <div style="display:flex; gap:8px;">
                    {priority_badge_html(task['priority'])}
                    {status_badge_html(task['status'])}
                </div>
            </div>
            <div style="font-size:0.84rem; color:#C4B5FD; margin-bottom:0.45rem;">
                Due Date: <strong>{html.escape(task['due_date'])}</strong>
            </div>
            <div style="font-size:0.9rem; color:#E2E8F0; background:rgba(13,10,22,0.45); padding:0.75rem 0.9rem; border-radius:10px; border:1px solid #2F264F;">
                {html.escape(desc)}
            </div>
        </div>
        """)
    if st.button("Close Details", key=f"close_detail_{tid}"):
        st.session_state["viewing_task_id"] = None
        st.rerun()


def render_delete_confirmation(task: dict[str, Any]) -> None:
    """Render confirmation dialog before permanently deleting a task."""
    task_id = task["task_id"]
    st.warning(
        f"Confirm deletion of Task #{task_id}: '{task['task_name']}'? This action permanently removes the record from SQLite."
    )
    c1, c2, _ = st.columns([1.2, 1.2, 5.6])
    with c1:
        if st.button("Confirm Delete", key=f"confirm_del_{task_id}", type="primary", use_container_width=True):
            deleted = db.delete_task(task_id)
            st.session_state["deleting_task_id"] = None
            invalidate_ai_caches()
            if deleted:
                set_flash("success", f"Deleted task #{task_id} ('{task['task_name']}').")
            else:
                set_flash("warning", f"Task #{task_id} was already deleted.")
            st.rerun()
    with c2:
        if st.button("Cancel", key=f"cancel_del_{task_id}", use_container_width=True):
            st.session_state["deleting_task_id"] = None
            st.rerun()


def render_all_tasks_page() -> None:
    """Render searchable, filterable task table with View, Edit, Complete, and Delete actions."""
    render_page_header(
        "All Tasks",
        "Search, filter, inspect details, update, and organize every task stored in SQLite.",
        show_date=True,
    )
    render_flash()

    # Search and Filter Controls
    f1, f2, f3, f4 = st.columns([2.6, 1.3, 1.3, 1.1], gap="small")
    with f1:
        search_query = st.text_input(
            "Search by Task Name or Description",
            placeholder="Search tasks...",
            key="tasks_search",
        )
    with f2:
        priority_filter = st.selectbox(
            "Filter by Priority",
            options=["All"] + list(db.PRIORITIES),
            key="tasks_prio_filter",
        )
    with f3:
        status_filter = st.selectbox(
            "Filter by Status",
            options=["All"] + list(db.STATUSES),
            key="tasks_status_filter",
        )
    with f4:
        render_html("<div style='height:1.78rem;'></div>")
        st.button(
            "＋ New Task",
            key="all_tasks_add_btn",
            type="primary",
            use_container_width=True,
            on_click=navigate_to,
            args=("Add Task",),
        )

    tasks = db.get_all_tasks(
        search_query=search_query,
        priority_filter=priority_filter,
        status_filter=status_filter,
    )
    total_in_db = db.get_total_tasks_count()

    if total_in_db == 0:
        render_empty_state(
            "No tasks in the database yet",
            "Head over to 'Add Task' to create your first task.",
        )
        return

    if not tasks:
        render_empty_state(
            "No matching tasks found",
            "Try clearing your search text or changing the Priority / Status filters.",
        )
        return

    render_html(f"<div style='font-size:0.84rem; color:#A5A0BD; margin: 0.4rem 0 0.85rem 0;'>"
        f"Showing <strong style='color:#F5F3FF;'>{len(tasks)}</strong> of "
        f"<strong style='color:#F5F3FF;'>{total_in_db}</strong> stored tasks</div>")

    # Active Detail / Edit / Delete panels
    viewing_id = st.session_state.get("viewing_task_id")
    if viewing_id is not None:
        target = db.get_task_by_id(viewing_id)
        if target:
            render_task_detail_panel(target)
        else:
            st.session_state["viewing_task_id"] = None

    editing_id = st.session_state.get("editing_task_id")
    if editing_id is not None:
        target = db.get_task_by_id(editing_id)
        if target:
            render_edit_form(target, "editing_task_id", "edit_form")
        else:
            st.session_state["editing_task_id"] = None

    deleting_id = st.session_state.get("deleting_task_id")
    if deleting_id is not None:
        target = db.get_task_by_id(deleting_id)
        if target:
            render_delete_confirmation(target)
        else:
            st.session_state["deleting_task_id"] = None

    # Table Header
    render_html("""
        <div class="task-table-header">
            <div style="display:grid; grid-template-columns: 0.65fr 2.7fr 1.15fr 1.25fr 1.35fr 2.5fr; gap:10px; align-items:center;">
                <span>Task ID</span>
                <span>Task Name</span>
                <span>Priority</span>
                <span>Due Date</span>
                <span>Status</span>
                <span>Actions</span>
            </div>
        </div>
        """)

    today_str = date.today().isoformat()
    for task in tasks:
        tid = task["task_id"]
        is_completed = task["status"] == "Completed"
        is_overdue = (not is_completed) and (task["due_date"] < today_str)
        name_cls = "task-name-text task-name-done" if is_completed else "task-name-text"
        overdue_tag = (
            ' <span class="badge urgency-overdue" style="margin-left:6px;">Overdue</span>'
            if is_overdue
            else ""
        )
        desc_preview = (task.get("description") or "").strip()
        desc_sub = (
            f"<div style='font-size:0.76rem; color:#8F89AA; margin-top:2px;'>{html.escape(desc_preview[:80])}</div>"
            if desc_preview
            else ""
        )

        c_id, c_name, c_prio, c_due, c_stat, c_act = st.columns(
            [0.65, 2.7, 1.15, 1.25, 1.35, 2.5],
            vertical_alignment="center",
        )
        with c_id:
            render_html(f'<span class="task-id-chip">#{tid}</span>')
        with c_name:
            render_html(f'<span class="{name_cls}">{html.escape(task["task_name"])}</span>{overdue_tag}{desc_sub}')
        with c_prio:
            render_html(priority_badge_html(task["priority"]))
        with c_due:
            due_color = COLORS["danger"] if is_overdue else COLORS["text_muted"]
            render_html(f'<span style="font-size:0.86rem; color:{due_color};">{html.escape(task["due_date"])}</span>')
        with c_stat:
            render_html(status_badge_html(task["status"]))
        with c_act:
            a1, a2, a3, a4 = st.columns(4, gap="small")
            with a1:
                if not is_completed:
                    if st.button("✓", key=f"complete_{tid}", help="Mark as Completed", use_container_width=True):
                        db.update_task_status(tid, "Completed")
                        invalidate_ai_caches()
                        set_flash("success", f"Task #{tid} marked as Completed.")
                        st.rerun()
                else:
                    if st.button("↺", key=f"reopen_{tid}", help="Reopen as Pending", use_container_width=True):
                        db.update_task_status(tid, "Pending")
                        invalidate_ai_caches()
                        set_flash("info", f"Task #{tid} moved back to Pending.")
                        st.rerun()
            with a2:
                if st.button("Info", key=f"view_{tid}", help="View Task Details", use_container_width=True):
                    st.session_state["viewing_task_id"] = tid
                    st.session_state["editing_task_id"] = None
                    st.session_state["deleting_task_id"] = None
                    st.rerun()
            with a3:
                if st.button("Edit", key=f"edit_{tid}", use_container_width=True):
                    st.session_state["editing_task_id"] = tid
                    st.session_state["deleting_task_id"] = None
                    st.session_state["viewing_task_id"] = None
                    st.rerun()
            with a4:
                if st.button("Del", key=f"del_{tid}", help="Delete Task", use_container_width=True):
                    st.session_state["deleting_task_id"] = tid
                    st.session_state["editing_task_id"] = None
                    st.session_state["viewing_task_id"] = None
                    st.rerun()

        render_html('<div class="task-row-divider"></div>')

    with st.expander("Compact Data Table View", expanded=False):
        df = pd.DataFrame(tasks).rename(
            columns={
                "task_id": "Task ID",
                "task_name": "Task Name",
                "description": "Description",
                "priority": "Priority",
                "due_date": "Due Date",
                "status": "Status",
            }
        )
        st.dataframe(df, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# Page 4: Monthly Calendar
# ---------------------------------------------------------------------------
def _shift_calendar_month(delta_months: int) -> None:
    """Move calendar year/month forward or backward by delta_months."""
    year = int(st.session_state["calendar_year"])
    month = int(st.session_state["calendar_month"]) + delta_months
    if month < 1:
        year -= 1
        month = 12
    elif month > 12:
        year += 1
        month = 1
    st.session_state["calendar_year"] = year
    st.session_state["calendar_month"] = month
    st.session_state["calendar_editing_task_id"] = None


def _jump_calendar_today() -> None:
    """Reset calendar to current month and select today's date."""
    today = date.today()
    st.session_state["calendar_year"] = today.year
    st.session_state["calendar_month"] = today.month
    st.session_state["calendar_selected_date"] = today.isoformat()
    st.session_state["calendar_editing_task_id"] = None


def render_calendar_page() -> None:
    """Render interactive Monthly Calendar connected to SQLite tasks."""
    render_page_header(
        "Monthly Calendar",
        "Navigate months, spot priority indicators on deadlines, and inspect or edit tasks by date.",
        show_date=True,
    )
    render_flash()

    year = int(st.session_state["calendar_year"])
    month = int(st.session_state["calendar_month"])
    month_name = f"{calendar.month_name[month]} {year}"
    today = date.today()
    today_iso = today.isoformat()

    # Month Navigation Bar
    nav1, nav2, nav3, nav4 = st.columns([1.1, 3.2, 1.1, 1.1], gap="small")
    with nav1:
        st.button("← Prev", key="cal_prev_month", use_container_width=True, on_click=_shift_calendar_month, args=(-1,))
    with nav2:
        render_html(f"<div style='text-align:center; font-size:1.3rem; font-weight:700; color:#F5F3FF; padding-top:0.25rem;'>{html.escape(month_name)}</div>")
    with nav3:
        st.button("Today", key="cal_today_btn", use_container_width=True, on_click=_jump_calendar_today)
    with nav4:
        st.button("Next →", key="cal_next_month", use_container_width=True, on_click=_shift_calendar_month, args=(1,))

    # Legend for priority indicators
    render_html("""
        <div style="display:flex; gap:16px; flex-wrap:wrap; align-items:center; margin:0.45rem 0 0.85rem 0; font-size:0.8rem; color:#A5A0BD;">
            <span><span class="cal-dot" style="background:#FB7185;"></span> High Priority</span>
            <span><span class="cal-dot" style="background:#FDBA74;"></span> Medium Priority</span>
            <span><span class="cal-dot" style="background:#34D399;"></span> Low Priority</span>
            <span style="margin-left:auto; color:#6EE7B7;">■ Today Highlighted</span>
        </div>
        """)

    month_tasks_map = db.get_tasks_for_month(year, month)
    cal_obj = calendar.Calendar(firstweekday=6)  # Sunday first
    weeks = cal_obj.monthdatescalendar(year, month)

    cal_col, detail_col = st.columns([1.45, 1.0], gap="large")

    with cal_col:
        weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        wd_cols = st.columns(7, gap="small")
        for idx, wd in enumerate(weekdays):
            with wd_cols[idx]:
                render_html(f'<div class="cal-weekday-header">{wd}</div>')

        prio_dot_color = {
            "High": COLORS["danger"],
            "Medium": COLORS["peach"],
            "Low": COLORS["mint"],
        }

        selected_iso = st.session_state["calendar_selected_date"]
        for week in weeks:
            row_cols = st.columns(7, gap="small")
            for idx, day_obj in enumerate(week):
                day_iso = day_obj.isoformat()
                in_current_month = day_obj.month == month
                with row_cols[idx]:
                    if not in_current_month:
                        render_html(f'<div class="cal-cell-muted">{day_obj.day}</div>')
                        continue

                    day_tasks = month_tasks_map.get(day_iso, [])
                    cell_classes = ["cal-cell"]
                    if day_iso == today_iso:
                        cell_classes.append("cal-cell-today")
                    if day_iso == selected_iso:
                        cell_classes.append("cal-cell-selected")

                    dots_html = ""
                    if day_tasks:
                        dots = "".join(
                            f'<span class="cal-dot" style="background:{prio_dot_color.get(t["priority"], "#34D399")};"></span>'
                            for t in day_tasks[:5]
                        )
                        extra = (
                            f"<span style='font-size:0.66rem; color:#C4B5FD;'>+{len(day_tasks)-5}</span>"
                            if len(day_tasks) > 5
                            else ""
                        )
                        dots_html = f'<div class="cal-dots">{dots}{extra}</div>'

                    day_label = f"{day_obj.day}" + (" •" if day_iso == today_iso else "")
                    count_badge = (
                        f"<span style='font-size:0.68rem; color:#C4B5FD;'>{len(day_tasks)}</span>"
                        if day_tasks
                        else ""
                    )
                    render_html(f"""
                        <div class="{' '.join(cell_classes)}">
                            <div style="display:flex; justify-content:space-between; align-items:center;">
                                <span style="font-size:0.84rem; font-weight:700; color:#F5F3FF;">{day_label}</span>
                                {count_badge}
                            </div>
                            {dots_html}
                        </div>
                        """)
                    if st.button(
                        f"Select {day_obj.day}",
                        key=f"cal_day_{day_iso}",
                        use_container_width=True,
                    ):
                        st.session_state["calendar_selected_date"] = day_iso
                        st.session_state["calendar_editing_task_id"] = None
                        st.rerun()

    with detail_col:
        selected_iso = st.session_state["calendar_selected_date"]
        selected_tasks = db.get_tasks_by_date(selected_iso)

        render_html(f"""
            <div class="panel-card">
                <div class="panel-title">Tasks on {html.escape(selected_iso)}</div>
                <div class="panel-desc" style="margin-bottom:0;">
                    {len(selected_tasks)} scheduled record(s) from SQLite
                </div>
            </div>
            """)

        # Inline edit form if user clicked Edit from Calendar
        cal_edit_id = st.session_state.get("calendar_editing_task_id")
        if cal_edit_id is not None:
            edit_target = db.get_task_by_id(cal_edit_id)
            if edit_target:
                render_edit_form(edit_target, "calendar_editing_task_id", "cal_edit_form")
            else:
                st.session_state["calendar_editing_task_id"] = None

        if not selected_tasks:
            render_empty_state(
                f"No tasks due on {selected_iso}",
                "Select a highlighted date on the calendar or add a new task for this date.",
            )
        else:
            for t in selected_tasks:
                tid = t["task_id"]
                desc = (t.get("description") or "").strip() or "No description provided."
                render_html(f"""
                    <div class="panel-card" style="padding:0.95rem 1.05rem; margin-bottom:0.6rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:0.35rem;">
                            <span class="task-name-text">#{tid} {html.escape(t['task_name'])}</span>
                        </div>
                        <div style="font-size:0.83rem; color:#A5A0BD; margin-bottom:0.55rem;">
                            {html.escape(desc)}
                        </div>
                        <div style="display:flex; gap:8px; flex-wrap:wrap; align-items:center;">
                            {priority_badge_html(t['priority'])}
                            {status_badge_html(t['status'])}
                            <span style="font-size:0.78rem; color:#A5A0BD;">Due {html.escape(t['due_date'])}</span>
                        </div>
                    </div>
                    """)
                c_btn1, c_btn2 = st.columns(2, gap="small")
                with c_btn1:
                    if st.button("Open & Edit", key=f"cal_edit_{tid}", use_container_width=True):
                        st.session_state["calendar_editing_task_id"] = tid
                        st.rerun()
                with c_btn2:
                    if t["status"] != "Completed":
                        if st.button("✓ Complete", key=f"cal_done_{tid}", use_container_width=True):
                            db.update_task_status(tid, "Completed")
                            invalidate_ai_caches()
                            set_flash("success", f"Marked task #{tid} as Completed.")
                            st.rerun()


# ---------------------------------------------------------------------------
# Page 5: Task Analytics
# ---------------------------------------------------------------------------
def render_analytics_page() -> None:
    """Render detailed SQL-driven analytics, completion ring, and overdue insights."""
    render_page_header(
        "Task Analytics",
        "Real-time performance metrics and distributions computed directly from SQLite.",
        show_date=True,
    )
    render_flash()

    metrics = db.get_analytics_metrics()
    total = metrics["total_tasks"]
    completion_pct = metrics["completion_percentage"]
    overdue_count = metrics["overdue_tasks"]
    due_soon_count = metrics["due_soon_tasks"]
    status_summary = metrics["status_summary"]
    priority_summary = metrics["priority_summary"]

    m1, m2, m3, m4 = st.columns(4, gap="medium")
    with m1:
        st.metric("Total Tasks", total)
    with m2:
        st.metric("Completion Rate", f"{completion_pct}%")
    with m3:
        st.metric("Overdue Tasks", overdue_count)
    with m4:
        st.metric("Due Within 7 Days", due_soon_count)

    # Completion Progress Bar + Circular Ring
    ring_svg = circular_progress_svg(completion_pct, size=86)
    render_html(f"""
        <div class="panel-card" style="margin-top:0.85rem;">
            <div style="display:flex; align-items:center; gap:18px; flex-wrap:wrap;">
                {ring_svg}
                <div style="flex:1; min-width:220px;">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <div>
                            <div class="panel-title">Overall Completion Progress</div>
                            <div class="panel-desc" style="margin-bottom:0;">
                                {metrics['completed_tasks']} of {total} tasks completed
                            </div>
                        </div>
                        <span style="font-size:1.35rem; font-weight:700; color:{COLORS['mint']};">{completion_pct}%</span>
                    </div>
                    <div class="progress-track">
                        <div class="progress-fill" style="width:{min(max(completion_pct, 0), 100)}%;"></div>
                    </div>
                </div>
            </div>
        </div>
        """)

    if total == 0:
        render_empty_state(
            "No analytics available yet",
            "Add tasks to populate status, priority, and deadline analytics.",
        )
        return

    left, right = st.columns(2, gap="medium")
    with left:
        render_html("""
            <div class="panel-card">
                <div class="panel-title">Status-wise Breakdown</div>
                <div class="panel-desc">Aggregated via SQL GROUP BY status</div>
            </div>
            """)
        st.plotly_chart(
            build_status_donut_chart(status_summary),
            use_container_width=True,
            config={"displayModeBar": False},
        )
        status_rows = [
            {
                "Status": status,
                "Count": count,
                "Share (%)": round((count / total) * 100, 1) if total else 0.0,
            }
            for status, count in status_summary.items()
        ]
        st.dataframe(pd.DataFrame(status_rows), use_container_width=True, hide_index=True)

    with right:
        render_html("""
            <div class="panel-card">
                <div class="panel-title">Priority-wise Breakdown</div>
                <div class="panel-desc">Aggregated via SQL GROUP BY priority</div>
            </div>
            """)
        st.plotly_chart(
            build_priority_bar_chart(priority_summary),
            use_container_width=True,
            config={"displayModeBar": False},
        )
        priority_rows = [
            {
                "Priority": prio,
                "Count": count,
                "Share (%)": round((count / total) * 100, 1) if total else 0.0,
            }
            for prio, count in priority_summary.items()
        ]
        st.dataframe(pd.DataFrame(priority_rows), use_container_width=True, hide_index=True)

    # Upcoming & Overdue Insights
    upcoming_list = metrics["upcoming_list"]
    overdue_items = [t for t in upcoming_list if t["urgency"] == "Overdue"]
    due_soon_items = [t for t in upcoming_list if t["urgency"] in ("Due Today", "Due Soon")]
    render_html(f"""
        <div class="panel-card" style="margin-top:0.5rem;">
            <div class="panel-title">Upcoming & Overdue Task Insights</div>
            <div class="panel-desc" style="margin-bottom:0.4rem;">
                Live deadline health across active tasks
            </div>
            <div style="font-size:0.88rem; color:#E2E8F0;">
                • <strong style="color:#FB7185;">{len(overdue_items)}</strong> overdue active task(s) &nbsp;|&nbsp;
                • <strong style="color:#FDBA74;">{len(due_soon_items)}</strong> task(s) due today or within 7 days &nbsp;|&nbsp;
                • <strong style="color:#C4B5FD;">{len(upcoming_list)}</strong> total active task(s) remaining
            </div>
        </div>
        """)


# ---------------------------------------------------------------------------
# Page 6: Gemini Study Assistant
# ---------------------------------------------------------------------------
def _submit_study_question(question_text: str) -> None:
    """Send a question to Gemini with live SQLite task context and append to chat history."""
    cleaned = (question_text or "").strip()
    if not cleaned:
        return

    all_tasks = db.get_all_tasks()
    metrics = db.get_analytics_metrics()
    history = list(st.session_state["assistant_messages"])

    with st.spinner("Your Study Companion is analyzing your SQLite tasks..."):
        result = gemini.generate_study_reply(
            user_message=cleaned,
            tasks=all_tasks,
            metrics=metrics,
            chat_history=history,
        )

    st.session_state["assistant_messages"].append({"role": "user", "content": cleaned})
    st.session_state["assistant_messages"].append(
        {
            "role": "assistant",
            "content": result["reply"],
            "ok": result["ok"],
        }
    )
    st.session_state["assistant_context_sig"] = gemini.compute_context_signature(all_tasks)


def render_study_assistant_page() -> None:
    """Render Gemini-powered Study Companion chat interface with glowing purple orb."""
    render_page_header(
        "AI Study Assistant",
        "Powered by the official Google Gemini API and grounded in your live SQLite tasks.",
        show_date=True,
    )
    render_flash()

    all_tasks = db.get_all_tasks()
    metrics = db.get_analytics_metrics()
    current_sig = gemini.compute_context_signature(all_tasks)
    context_updated = (
        st.session_state.get("assistant_context_sig") is not None
        and st.session_state.get("assistant_context_sig") != current_sig
    )
    st.session_state["assistant_context_sig"] = current_sig

    # Hero Card with Glowing Purple AI Orb + "Your Study Companion"
    active_count = metrics["pending_tasks"] + metrics["in_progress_tasks"]
    configured = gemini.is_gemini_configured()
    model_name = gemini.get_configured_model()
    status_pill = (
        f"<span class='badge status-completed'>Connected • {html.escape(model_name)}</span>"
        if configured
        else "<span class='badge status-pending'>GEMINI_API_KEY Missing (.env)</span>"
    )

    render_html(f"""
        <div class="ai-briefing-card">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:14px;">
                <div class="ai-orb-wrap">
                    <div class="ai-orb"></div>
                    <div>
                        <h2 style="margin:0; font-size:1.4rem; font-weight:700; color:#FAF5FF;">
                            Your Study Companion
                        </h2>
                        <div style="font-size:0.86rem; color:#C4B5FD; margin-top:0.2rem;">
                            Synced with <strong>{metrics['total_tasks']}</strong> SQLite task(s)
                            ({active_count} active, {metrics['overdue_tasks']} overdue)
                        </div>
                    </div>
                </div>
                <div>{status_pill}</div>
            </div>
        </div>
        """)

    if context_updated:
        st.info("Your task list in SQLite was updated—Gemini context has been refreshed automatically.")

    if not configured:
        st.warning(
            "No `GEMINI_API_KEY` detected. Copy `.env.example` to `.env`, add your Google Gemini API key, "
            "and restart or refresh the app to chat live with Gemini."
        )

    # Suggested Question Buttons
    render_html('<div style="font-size:0.8rem; font-weight:600; text-transform:uppercase; letter-spacing:0.06em; color:#A5A0BD; margin-bottom:0.45rem;">Suggested Questions</div>')
    s_cols = st.columns(3, gap="small")
    for idx, prompt_q in enumerate(gemini.SUGGESTED_QUESTIONS):
        with s_cols[idx % 3]:
            if st.button(prompt_q, key=f"suggested_q_{idx}", use_container_width=True):
                _submit_study_question(prompt_q)
                st.rerun()

    render_html("<div style='height:0.55rem;'></div>")

    # Conversation History Bubbles
    messages = st.session_state["assistant_messages"]
    if not messages:
        render_empty_state(
            "Ask Your Study Companion anything",
            "Try a suggested prompt above or type your own question below to prioritize tasks, break down assignments, or build a daily study plan.",
        )
    else:
        for msg in messages:
            role = msg.get("role", "user")
            content_escaped = html.escape(msg.get("content", "")).replace("\n", "<br>")
            if role == "user":
                render_html(f"""
                    <div class="chat-bubble-user">
                        <div class="chat-role-label" style="color:#E9D5FF;">You</div>
                        <div style="font-size:0.92rem; line-height:1.5;">{content_escaped}</div>
                    </div>
                    """)
            else:
                render_html(f"""
                    <div class="chat-bubble-assistant">
                        <div class="chat-role-label" style="color:#C084FC;">✦ Your Study Companion</div>
                        <div style="font-size:0.92rem; line-height:1.55;">{content_escaped}</div>
                    </div>
                    """)

    render_html("<div style='height:0.5rem;'></div>")

    # Input Bar (Text Input + Send Button + Clear Conversation)
    with st.form("study_assistant_form", clear_on_submit=True):
        in_col, send_col = st.columns([5.2, 1.1], gap="small")
        with in_col:
            user_question = st.text_input(
                "Ask a study question",
                placeholder="e.g., Help me break down my DBMS assignment or plan today...",
                label_visibility="collapsed",
                key="study_assistant_input",
            )
        with send_col:
            send_clicked = st.form_submit_button("Send", type="primary", use_container_width=True)

    if send_clicked:
        if not (user_question or "").strip():
            st.warning("Please enter a question before clicking Send.")
        else:
            _submit_study_question(user_question)
            st.rerun()

    if messages:
        clr_col, _ = st.columns([1.8, 6.2])
        with clr_col:
            if st.button("Clear Conversation", key="clear_assistant_chat", use_container_width=True):
                st.session_state["assistant_messages"] = []
                st.rerun()


# ---------------------------------------------------------------------------
# Application Entry Point
# ---------------------------------------------------------------------------
def main() -> None:
    """Configure UI, render sidebar navigation, and dispatch active page."""
    init_session_state()
    inject_custom_css()
    current_page = render_sidebar()

    if current_page == "Dashboard":
        render_dashboard_page()
    elif current_page == "Add Task":
        render_add_task_page()
    elif current_page == "All Tasks":
        render_all_tasks_page()
    elif current_page == "Calendar":
        render_calendar_page()
    elif current_page == "Task Analytics":
        render_analytics_page()
    elif current_page == "Study Assistant":
        render_study_assistant_page()
    else:
        render_dashboard_page()


if __name__ == "__main__":
    main()
