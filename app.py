from __future__ import annotations

import html
import os
import sys
from datetime import date
from pathlib import Path
from typing import List, Optional

import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent
# Robust imports: allow running from parent folder as well.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.email_generator import generate_email
from agents.email_sender import send_email_detailed
from agents.logger import fetch_logs, insert_log, logs_to_dicts, ensure_db
from agents.templates import STAGE_LABELS
from agents.trigger_logic import detect_and_stage_overdue, load_invoices_csv


APP_TITLE = "Lumen Desk"
APP_SUBTITLE = "Collections console — pipeline, draft, evidence."
DEFAULT_CSV = ROOT / "data" / "invoices.csv"

# Light editorial layout: warm paper, ink type, coral accent — not default Streamlit dark chrome.
THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Libre+Baskerville:ital,wght@0,400;0,700;1,400&family=Source+Sans+3:ital,wght@0,400;0,600;0,700;1,400&display=swap');

:root {
  --lx-paper: #f3f0e8;
  --lx-ink: #141414;
  --lx-muted: #5c5852;
  --lx-line: #dcd6cc;
  --lx-accent: #c45c3e;
  --lx-accent-soft: rgba(196, 92, 62, 0.12);
  --lx-card: #fffcf7;
  --lx-serif: "Libre Baskerville", Georgia, serif;
  --lx-sans: "Source Sans 3", system-ui, sans-serif;
}

.stApp, [data-testid="stAppViewContainer"] { background: var(--lx-paper) !important; }
[data-testid="stAppViewContainer"] > .main { background: transparent !important; }
.block-container {
  padding-top: 1rem !important;
  padding-bottom: 2rem !important;
  max-width: 1320px !important;
}
footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent !important; }

/* Kill default sidebar rail — controls live in-page */
[data-testid="stSidebar"] { display: none !important; }
[data-testid="collapsedControl"] { display: none !important; }

.main { font-family: var(--lx-sans) !important; }
.main label { font-family: var(--lx-sans) !important; }
/* Streamlit dark theme can force white headings — override all markdown text to ink */
.main h1, .main h2, .main h3, .main h4, .main h5, .main h6,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4,
[data-testid="stMarkdownContainer"] h5,
[data-testid="stMarkdownContainer"] h6 {
  font-family: var(--lx-serif) !important;
  color: var(--lx-ink) !important;
  opacity: 1 !important;
}
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] td,
[data-testid="stMarkdownContainer"] th {
  color: #1f2937 !important;
  opacity: 1 !important;
}
[data-testid="stMarkdownContainer"] a {
  color: #0b5cad !important;
}

/* Top brand bar */
.lx-topbar {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  border-bottom: 2px solid var(--lx-ink);
  padding: 0.35rem 0 0.85rem;
  margin-bottom: 1.25rem;
}
.lx-brand { font-family: var(--lx-serif); font-size: 1.45rem; font-weight: 700; color: var(--lx-ink) !important; }
.lx-mark { color: var(--lx-accent); margin-right: 0.35rem; }
.lx-tagline { font-family: var(--lx-sans); font-size: 0.78rem; letter-spacing: 0.12em; text-transform: uppercase; color: var(--lx-muted) !important; }

/* Control deck — tight, not giant metrics */
.lx-deck {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 10px;
  padding: 12px 14px;
  background: var(--lx-card);
  border: 1px solid var(--lx-line);
  border-radius: 4px;
  margin-bottom: 1rem;
}

/* Pill navigation (radio) */
div[data-testid="stRadio"] > div { flex-wrap: wrap !important; gap: 10px !important; justify-content: center !important; }
div[data-testid="stRadio"] label {
  font-family: var(--lx-sans) !important;
  border: 1px solid var(--lx-line) !important;
  background: #fff !important;
  padding: 10px 22px !important;
  border-radius: 999px !important;
  color: var(--lx-ink) !important;
}
div[data-testid="stRadio"] label[data-baseweb="radio"] span { font-weight: 600 !important; }
div[data-testid="stRadio"] label span,
div[data-testid="stRadio"] label p {
  color: #111827 !important;
  opacity: 1 !important;
}

/* Charts inherit theme; force light frame when browser uses dark Streamlit theme */
[data-testid="stVegaLiteChart"],
[data-testid="stArrowVegaLiteChart"],
div[data-testid="stVerticalBlock"] [data-testid="stVegaLiteChart"] {
  background: #ffffff !important;
  border: 1px solid var(--lx-line) !important;
  border-radius: 4px !important;
}

/* Header toolbar (Deploy) — keep readable */
header[data-testid="stHeader"] button,
header[data-testid="stHeader"] a,
[data-testid="stToolbar"] button,
[data-testid="stToolbar"] a {
  color: #111827 !important;
  opacity: 1 !important;
}

/* Panel headers */
.lx-panel-head { margin: 1.5rem 0 0.75rem; }
.lx-panel-title { font-family: var(--lx-serif); font-size: 1.05rem; color: var(--lx-ink) !important; margin: 0; letter-spacing: -0.02em; }
p.lx-panel-sub { font-family: var(--lx-sans); font-size: 0.8rem; color: var(--lx-muted) !important; margin: 0.2rem 0 0 0; }

/* Stat strip — horizontal micro bands */
.lx-strip {
  display: flex; flex-wrap: wrap; gap: 0; border: 1px solid var(--lx-ink); border-radius: 2px; overflow: hidden; margin: 0.75rem 0 1.25rem;
}
.lx-stat { flex: 1 1 120px; padding: 12px 14px; background: #fff; border-right: 1px solid var(--lx-line); }
.lx-stat:last-child { border-right: none; }
.lx-stat-k { display: block; font-size: 0.65rem; letter-spacing: 0.14em; text-transform: uppercase; color: var(--lx-muted) !important; }
.lx-stat-v { font-family: var(--lx-serif); font-size: 1.35rem; color: var(--lx-ink) !important; font-weight: 700; }

/* Split surfaces */
.lx-surface {
  background: var(--lx-card);
  border: 1px solid var(--lx-line);
  border-radius: 4px;
  padding: 14px 16px;
  min-height: 120px;
}
/* Evidence / timeline — force readable (dark Streamlit theme was washing these out) */
.lx-timeline {
  font-family: var(--lx-sans) !important;
  font-size: 0.92rem !important;
  line-height: 1.45 !important;
  color: #0f172a !important;
  background: #ffffff !important;
  border: 1px solid #cbd5e1 !important;
  border-left: 4px solid var(--lx-accent) !important;
  padding: 10px 12px 10px 14px !important;
  margin: 8px 0 !important;
  border-radius: 4px !important;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06) !important;
}
.lx-timeline,
.lx-timeline * {
  opacity: 1 !important;
}
.lx-timeline strong {
  color: #0f172a !important;
  font-weight: 800 !important;
  text-transform: uppercase;
  font-size: 0.75rem;
  letter-spacing: 0.06em;
}
/* Invoice id chips — dark slab, light text (always readable) */
.lx-timeline code {
  background: #1e293b !important;
  color: #f8fafc !important;
  padding: 2px 8px !important;
  border-radius: 4px !important;
  font-size: 0.82rem !important;
  border: 1px solid #0f172a !important;
}
[data-testid="stMarkdownContainer"] .lx-timeline,
[data-testid="stMarkdownContainer"] .lx-timeline *:not(code) {
  color: #0f172a !important;
}

/* Evidence: section title */
h4.lx-evidence-h, .lx-evidence-h {
  font-family: var(--lx-serif) !important;
  color: #0f172a !important;
  font-size: 1rem !important;
  margin: 0.5rem 0 0.75rem 0 !important;
}

/* Multiselect / status filter — light field, dark text */
[data-baseweb="select"] > div,
ul[role="listbox"],
div[data-baseweb="popover"] {
  background-color: #ffffff !important;
  color: #111827 !important;
}
[data-testid="stMultiSelect"] [data-baseweb="tag"] span,
[data-testid="stMultiSelect"] span {
  color: #111827 !important;
}

/* Metrics — flatter */
div[data-testid="stMetric"] {
  background: #fff !important;
  border: 1px solid var(--lx-line) !important;
  border-radius: 4px !important;
  padding: 0.65rem 0.85rem !important;
}
div[data-testid="stMetric"] label { color: var(--lx-muted) !important; font-family: var(--lx-sans) !important; font-size: 0.7rem !important; text-transform: uppercase; letter-spacing: 0.1em !important; }
div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
  font-family: var(--lx-serif) !important;
  color: var(--lx-ink) !important;
  font-size: 1.25rem !important;
}

/* Buttons — label text is nested; theme often paints <p>/<span> wrong → fix all descendants */
.stButton > button[kind="primary"] {
  background: #111827 !important;
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
  font-family: var(--lx-sans) !important;
  font-weight: 700 !important;
  border: 2px solid #111827 !important;
  border-radius: 6px !important;
}
.stButton > button[kind="primary"] *,
.stButton > button[kind="primary"] p,
.stButton > button[kind="primary"] span,
.stButton > button[kind="primary"] div {
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
  opacity: 1 !important;
}

.stButton > button[kind="secondary"] {
  background: #ffffff !important;
  color: #111827 !important;
  -webkit-text-fill-color: #111827 !important;
  border: 2px solid #111827 !important;
  border-radius: 6px !important;
}
.stButton > button[kind="secondary"] *,
.stButton > button[kind="secondary"] p,
.stButton > button[kind="secondary"] span,
.stButton > button[kind="secondary"] div {
  color: #111827 !important;
  -webkit-text-fill-color: #111827 !important;
  opacity: 1 !important;
}

/* Download widgets — same nested label issue; match primary contrast */
[data-testid="stDownloadButton"] button,
[data-testid="stDownloadButton"] > button,
.stDownloadButton button {
  background: #111827 !important;
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
  border: 2px solid #111827 !important;
  border-radius: 6px !important;
  font-weight: 700 !important;
}
[data-testid="stDownloadButton"] button *,
[data-testid="stDownloadButton"] button p,
[data-testid="stDownloadButton"] button span,
[data-testid="stDownloadButton"] button div {
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
  opacity: 1 !important;
}

/* Make toggles and top controls clearly visible */
label, .stMarkdown, p, span {
  opacity: 1 !important;
}
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] span,
[data-testid="stCaptionContainer"] p,
div[data-testid="stFileUploader"] small,
div[data-testid="stFileUploader"] span,
div[data-testid="stDateInput"] label,
div[data-testid="stToggle"] label,
div[data-testid="stToggle"] p,
div[data-testid="stToggle"] span {
  color: #111827 !important;
  opacity: 1 !important;
  font-weight: 700 !important;
}
div[data-testid="stToggle"] label,
div[data-testid="stDateInput"] label,
div[data-testid="stFileUploader"] label {
  color: var(--lx-ink) !important;
  font-weight: 700 !important;
}
div[data-testid="stToggle"] div[role="switch"] {
  background-color: #cbd5e1 !important;
  border: 1px solid #94a3b8 !important;
}
div[data-testid="stToggle"] div[role="switch"][aria-checked="true"] {
  background-color: var(--lx-accent) !important;
  border-color: #a6462c !important;
}
div[data-testid="stToggle"] div[role="switch"] > div {
  background: #ffffff !important;
  border: 1px solid #334155 !important;
}
div[data-testid="stDateInput"] input {
  border: 2px solid #1f2937 !important;
}
[data-testid="stCaptionContainer"] p {
  color: #374151 !important;
  font-weight: 600 !important;
}

[data-testid="stDataFrame"] { border: 1px solid var(--lx-line) !important; border-radius: 4px !important; }
div.stAlert { border-radius: 4px !important; font-family: var(--lx-sans) !important; }

details[data-testid="stExpander"] {
  border: 1px dashed var(--lx-line) !important;
  border-radius: 4px !important;
  background: #faf8f4 !important;
}
.streamlit-expanderHeader { font-family: var(--lx-sans) !important; color: var(--lx-ink) !important; }

span.lx-pill {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 2px;
  font-size: 11px;
  font-family: var(--lx-sans);
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  margin: 0 6px 4px 0;
  border: 1px solid rgba(0,0,0,0.12);
  vertical-align: middle;
}

.stTextInput input, .stTextArea textarea, .stDateInput input {
  font-family: var(--lx-sans) !important;
  border-radius: 4px !important;
  border-color: var(--lx-line) !important;
  background: #fff !important;
  color: var(--lx-ink) !important;
}
hr { border-color: var(--lx-line) !important; }

/* Newer Streamlit / BaseWeb button hooks (download + form actions) */
button[data-testid="baseButton-primary"] {
  background: #111827 !important;
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
  border: 2px solid #111827 !important;
}
button[data-testid="baseButton-primary"] * {
  color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important;
}
button[data-testid="baseButton-secondary"] {
  background: #ffffff !important;
  color: #111827 !important;
  -webkit-text-fill-color: #111827 !important;
  border: 2px solid #111827 !important;
}
button[data-testid="baseButton-secondary"] * {
  color: #111827 !important;
  -webkit-text-fill-color: #111827 !important;
}
</style>
"""


def _inject_theme() -> None:
    st.markdown(THEME_CSS, unsafe_allow_html=True)


def _lx_topbar() -> None:
    st.markdown(
        f"""
        <div class="lx-topbar">
          <div class="lx-brand"><span class="lx-mark">◆</span>{html.escape(APP_TITLE)}</div>
          <div class="lx-tagline">{html.escape(APP_SUBTITLE)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _lx_panel(title: str, subtitle: Optional[str] = None) -> None:
    sub_html = ""
    if subtitle:
        sub_html = f'<p class="lx-panel-sub">{html.escape(subtitle)}</p>'
    st.markdown(
        f'<div class="lx-panel-head"><h3 class="lx-panel-title">{html.escape(title)}</h3>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def _lx_stat_strip(pairs: List[tuple[str, str]]) -> None:
    cells = []
    for k, v in pairs:
        cells.append(
            f'<div class="lx-stat"><span class="lx-stat-k">{html.escape(k)}</span>'
            f'<span class="lx-stat-v">{html.escape(v)}</span></div>'
        )
    st.markdown(f'<div class="lx-strip">{"".join(cells)}</div>', unsafe_allow_html=True)


def _db_path() -> str:
    # Security: allow override via env; default stays inside project logs/ folder.
    return os.getenv("SQLITE_DB_PATH", str(ROOT / "logs" / "email_logs.db"))


@st.cache_data(show_spinner=False)
def cached_load_df(csv_path: str) -> pd.DataFrame:
    return load_invoices_csv(csv_path)


@st.cache_data(show_spinner=False)
def cached_trigger(df: pd.DataFrame, today_iso: str) -> List[dict]:
    # Cache-friendly: return serializable dicts
    today = date.fromisoformat(today_iso)
    triggered = detect_and_stage_overdue(df, today=today)
    out: List[dict] = []
    for t in triggered:
        d = {
            "invoice_no": t.invoice.invoice_no,
            "client_name": t.invoice.client_name,
            "amount": t.invoice.amount,
            "amount_currency": t.invoice.amount_currency,
            "due_date": t.invoice.due_date.isoformat(),
            "email": t.invoice.email,
            "followup_count": t.invoice.followup_count,
            "overdue_days": t.overdue_days,
            "stage": (t.escalation.stage if t.escalation else 0),
            "tone": (t.escalation.tone if t.escalation else "Not overdue"),
            "action": (t.escalation.action if t.escalation else "none"),
            "badge_color": (t.escalation.badge_color if t.escalation else "#64748b"),
            "validation_errors": list(t.validation_errors),
        }
        out.append(d)
    return out


def _badge(text: str, color: str) -> str:
    return f"<span class='lx-pill' style='background:{html.escape(color)};color:#111;'>{html.escape(text)}</span>"


def _stage_distribution(df_cases: pd.DataFrame) -> pd.DataFrame:
    counts = df_cases["stage"].value_counts().sort_index()
    out = pd.DataFrame({"stage": counts.index, "count": counts.values})
    out["label"] = out["stage"].map(lambda s: STAGE_LABELS.get(int(s), f"Stage {s}"))
    return out


def _init_state():
    if "generated_emails" not in st.session_state:
        st.session_state.generated_emails = {}  # invoice_no -> {subject, body, model, stage, tone}


def main() -> None:
    st.set_page_config(
        page_title=f"{APP_TITLE} · Collections",
        page_icon="◆",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _init_state()
    _inject_theme()
    _lx_topbar()

    uploaded = None
    c1, c2, c3, c4, c5 = st.columns([1, 1.15, 1, 1.2, 2.2])
    with c1:
        use_upload = st.toggle("CSV upload", value=False)
    with c2:
        today = st.date_input("As-of date", value=date.today(), key="lx_date")
    with c3:
        enable_real_send = st.toggle("Gmail send", value=False)
    with c4:
        if use_upload:
            uploaded = st.file_uploader("File", type=["csv"], label_visibility="collapsed")
    with c5:
        st.caption("Data stays in-session. No left sidebar — use the screen switcher below.")

    has_key = bool(os.getenv("GEMINI_API_KEY", "").strip())
    offline_mode = os.getenv("OFFLINE_MODE", "0").strip() == "1"
    has_email_addr = bool(os.getenv("EMAIL_ADDRESS", "").strip())
    has_email_pwd = bool(os.getenv("EMAIL_PASSWORD", "").strip())
    test_mode = os.getenv("TEST_MODE", "0").strip() == "1"
    allowed = os.getenv("ALLOWED_TEST_EMAILS", "").strip()

    tiny1, tiny2, tiny3 = st.columns(3)
    tiny1.caption(
        f"AI: **{'key' if has_key else 'offline tpl'}** · Offline env: **{offline_mode}**"
    )
    tiny2.caption(f"SMTP: **{'ready' if (has_email_addr and has_email_pwd) else 'incomplete'}**")
    tiny3.caption(f"TEST_MODE: **{test_mode}** · allowlist: **{allowed or '∅'}**")

    try:
        csv_path = str(DEFAULT_CSV)
        if uploaded is not None:
            df_raw = pd.read_csv(uploaded)
            required_cols = ["invoice_no", "client_name", "amount", "due_date", "email", "followup_count"]
            missing = [c for c in required_cols if c not in df_raw.columns]
            if missing:
                raise ValueError(f"Uploaded CSV is missing required columns: {missing}")
            df = df_raw
        else:
            df = cached_load_df(csv_path)
    except Exception as e:
        st.error(f"Failed to load invoices CSV. {e}")
        st.stop()

    triggered_rows = cached_trigger(df, today_iso=today.isoformat())
    df_cases = pd.DataFrame(triggered_rows)
    overdue_email_df = df_cases[
        (df_cases["action"] == "email")
        & (df_cases["overdue_days"] > 0)
        & (df_cases["validation_errors"].astype(str) == "[]")
    ]
    legal_df = df_cases[df_cases["action"] == "legal"]
    invalid_df = df_cases[df_cases["validation_errors"].astype(str) != "[]"]

    dbp = _db_path()
    ensure_db(dbp)
    logs = fetch_logs(dbp, limit=500)
    df_logs = pd.DataFrame(logs_to_dicts(logs))
    sent_count = int((df_logs.get("status") == "sent").sum()) if not df_logs.empty else 0
    failed_count = int((df_logs.get("status") == "failed").sum()) if not df_logs.empty else 0
    last_delivery_ts = None
    if not df_logs.empty:
        delivered = df_logs[df_logs["status"].isin(["sent", "failed"])]
        if not delivered.empty:
            last_delivery_ts = str(delivered.iloc[0]["timestamp"])

    view = st.radio(
        "screen",
        ["Pipeline", "Compose", "Evidence"],
        horizontal=True,
        label_visibility="collapsed",
        key="lx_screen",
    )

    if view == "Pipeline":
        jp1, jp2 = st.columns([1, 3])
        with jp1:
            if st.button("Open Compose — Gmail send", key="lx_jump_compose", type="primary"):
                st.session_state["lx_screen"] = "Compose"
                st.rerun()
        with jp2:
            st.info(
                "**Gmail send is on the Compose tab**, not here. Turn **Gmail send** ON in the top row, "
                "then **Compose** → pick an invoice → **Send Gmail**."
            )
        _lx_panel("Portfolio pulse", "Chart left · exceptions right · raw table tucked away.")
        _lx_stat_strip(
            [
                ("Invoices", str(len(df_cases))),
                ("Outbox queue", str(len(overdue_email_df))),
                ("Legal hold", str(len(legal_df))),
                ("Invalid", str(len(invalid_df))),
                ("Sent (real)", str(sent_count)),
            ]
        )
        if len(invalid_df) > 0:
            st.warning(f"{len(invalid_df)} row(s) have validation errors — fix CSV or they stay out of automation.")

        mid_l, mid_r = st.columns([1.25, 1])
        with mid_l:
            st.markdown("##### Escalation mix")
            dist_src = df_cases[df_cases["stage"] > 0].copy()
            if len(dist_src) == 0:
                st.info("Nothing overdue — chart stays empty.")
            else:
                dist = _stage_distribution(dist_src)
                chart_df = dist.set_index("label")[["count"]]
                st.bar_chart(chart_df, use_container_width=True)

        with mid_r:
            st.markdown("##### Exceptions & dispatch")
            if len(legal_df) == 0:
                st.success("Legal queue is clear.")
            else:
                for _, r in legal_df.iterrows():
                    st.markdown(
                        f"- **{html.escape(str(r['invoice_no']))}** — {html.escape(str(r['client_name']))} · "
                        f"{int(r['overdue_days'])}d late · {html.escape(str(r['email']))}"
                    )
            st.caption("These matters skip email; route internally.")
            q1, q2 = st.columns(2)
            q1.metric("Failed SMTP", str(failed_count))
            q2.metric("Last activity", last_delivery_ts or "—")

        with st.expander("Raw invoice ledger (full table)", expanded=False):
            display_cols = [
                "invoice_no",
                "client_name",
                "amount_currency",
                "due_date",
                "overdue_days",
                "stage",
                "tone",
                "email",
                "followup_count",
            ]
            st.dataframe(df_cases[display_cols], use_container_width=True, hide_index=True)

    elif view == "Compose":
        st.success(
            "**Send Gmail:** enable **Gmail send** in the top row → select **Active matter** → click **Send Gmail** (needs a generated draft first)."
        )
        _lx_panel("Drafting floor", "Pick one matter — no accordion wall of expanders.")
        top_a, top_b = st.columns([1, 1.2])
        with top_a:
            if st.button("Generate drafts for every queued invoice", type="primary", use_container_width=True):
                from datetime import datetime as _dt
                from agents.escalation_engine import EscalationDecision
                from agents.utils import InvoiceRecord

                n = 0
                for _, row in overdue_email_df.iterrows():
                    inv_id = row["invoice_no"]
                    if inv_id in st.session_state.generated_emails:
                        continue
                    inv = InvoiceRecord(
                        invoice_no=row["invoice_no"],
                        client_name=row["client_name"],
                        amount=float(row["amount"]),
                        due_date=_dt.strptime(row["due_date"], "%Y-%m-%d").date(),
                        email=row["email"],
                        followup_count=int(row["followup_count"]),
                    )
                    esc = EscalationDecision(
                        stage=int(row["stage"]),
                        tone=row["tone"],
                        action=row["action"],
                        badge_color=row["badge_color"],
                    )
                    g = generate_email(invoice=inv, escalation=esc, overdue_days=int(row["overdue_days"]))
                    st.session_state.generated_emails[inv_id] = {
                        "subject": g.subject,
                        "body": g.body,
                        "model": g.model,
                        "stage": int(row["stage"]),
                        "tone": row["tone"],
                        "client": row["client_name"],
                    }
                    insert_log(
                        _db_path(),
                        client=row["client_name"],
                        invoice=inv_id,
                        recipient=row["email"],
                        stage=int(row["stage"]),
                        tone=row["tone"],
                        status="generated",
                        error_message="",
                    )
                    n += 1
                st.success(f"Drafted **{n}** new messages.")

        with top_b:
            st.info(
                "This screen is intentionally different from the old layout: **one** selector + **one** preview column."
            )

        if len(overdue_email_df) == 0:
            st.info("No queued invoices. Adjust the as-of date or CSV.")
        else:
            def _fmt_inv(x: str) -> str:
                r = overdue_email_df.loc[overdue_email_df["invoice_no"] == x].iloc[0]
                return f"{x}  —  {r['client_name']}  ·  {r['amount_currency']}  ·  {int(r['overdue_days'])}d"

            inv_sel = st.selectbox(
                "Active matter",
                options=overdue_email_df["invoice_no"].tolist(),
                format_func=_fmt_inv,
                key="lx_pick_inv",
            )
            row = overdue_email_df.loc[overdue_email_df["invoice_no"] == inv_sel].iloc[0]
            inv_no = str(row["invoice_no"])

            st.markdown(
                _badge(f"Stage {int(row['stage'])}", str(row["badge_color"]))
                + _badge(str(row["tone"]), "#d4cbc0"),
                unsafe_allow_html=True,
            )

            b1, b2, b3 = st.columns([1, 1, 1])
            with b1:
                if st.button("Generate / refresh draft", key="lx_one_gen", use_container_width=True):
                    from datetime import datetime as _dt
                    from agents.escalation_engine import EscalationDecision
                    from agents.utils import InvoiceRecord

                    inv = InvoiceRecord(
                        invoice_no=row["invoice_no"],
                        client_name=row["client_name"],
                        amount=float(row["amount"]),
                        due_date=_dt.strptime(row["due_date"], "%Y-%m-%d").date(),
                        email=row["email"],
                        followup_count=int(row["followup_count"]),
                    )
                    esc = EscalationDecision(
                        stage=int(row["stage"]),
                        tone=row["tone"],
                        action=row["action"],
                        badge_color=row["badge_color"],
                    )
                    g = generate_email(invoice=inv, escalation=esc, overdue_days=int(row["overdue_days"]))
                    st.session_state.generated_emails[inv_no] = {
                        "subject": g.subject,
                        "body": g.body,
                        "model": g.model,
                        "stage": int(row["stage"]),
                        "tone": row["tone"],
                        "client": row["client_name"],
                    }
                    insert_log(
                        _db_path(),
                        client=row["client_name"],
                        invoice=inv_no,
                        recipient=row["email"],
                        stage=int(row["stage"]),
                        tone=row["tone"],
                        status="generated",
                        error_message="",
                    )
                    st.success("Draft saved to this session (and logged as generated).")

            with b2:
                can_send = inv_no in st.session_state.generated_emails
                if st.button(
                    "Send Gmail",
                    key="lx_one_send",
                    disabled=not can_send,
                    type="primary",
                    use_container_width=True,
                ):
                    if not enable_real_send:
                        st.warning("Flip **Gmail send** on in the top row first.")
                        insert_log(
                            _db_path(),
                            client=row["client_name"],
                            invoice=inv_no,
                            recipient=row["email"],
                            stage=int(row["stage"]),
                            tone=row["tone"],
                            status="blocked",
                            error_message="Real sending disabled in UI toggle.",
                        )
                    else:
                        email_data = st.session_state.generated_emails.get(inv_no)
                        ok, err = send_email_detailed(
                            row["email"],
                            email_data["subject"] if email_data else "",
                            email_data["body"] if email_data else "",
                        )
                        if ok:
                            st.success("Sent.")
                            insert_log(
                                _db_path(),
                                client=row["client_name"],
                                invoice=inv_no,
                                recipient=row["email"],
                                stage=int(row["stage"]),
                                tone=row["tone"],
                                status="sent",
                                error_message="",
                            )
                        else:
                            st.error(f"Failed. {err}")
                            insert_log(
                                _db_path(),
                                client=row["client_name"],
                                invoice=inv_no,
                                recipient=row["email"],
                                stage=int(row["stage"]),
                                tone=row["tone"],
                                status="failed",
                                error_message=err or "",
                            )

            with b3:
                if st.button("Forget draft", key="lx_one_clr", use_container_width=True):
                    st.session_state.generated_emails.pop(inv_no, None)
                    st.info("Removed from session cache.")

            email_data = st.session_state.generated_emails.get(inv_no)
            prev_l, prev_r = st.columns([1, 1])
            with prev_l:
                st.markdown("**Meta**")
                st.write(f"Recipient: `{row['email']}`")
                st.write(f"Due: **{row['due_date']}**")
            with prev_r:
                if email_data:
                    st.write(f"**Model:** {email_data['model']}")
                    st.text_input("Subject line", value=email_data["subject"], key=f"lx_subj_{inv_no}")
                    st.text_area("Body", value=email_data["body"], height=260, key=f"lx_body_{inv_no}")
                else:
                    st.info("Generate a draft to preview copy here.")

    else:
        _lx_panel("Evidence locker", "Newest events first — plus export, not a giant default stack.")
        if df_logs.empty:
            st.info("SQLite has no rows yet. Generate or send something first.")
        else:
            st.markdown(
                '<h4 class="lx-evidence-h">Latest transmissions</h4>',
                unsafe_allow_html=True,
            )
            for _, lg in df_logs.head(7).iterrows():
                err = str(lg.get("error_message", "") or "")
                err_bit = f" — {html.escape(err[:120])}" if err else ""
                st.markdown(
                    "<div class='lx-timeline'>"
                    f"<strong>{html.escape(str(lg.get('status','')))}</strong> · "
                    f"<code>{html.escape(str(lg.get('invoice','')))}</code> · "
                    f"{html.escape(str(lg.get('client','')))} · "
                    f"{html.escape(str(lg.get('timestamp','')))}"
                    f"{err_bit}</div>",
                    unsafe_allow_html=True,
                )

            status_filter = st.multiselect(
                "Narrow by status",
                options=sorted(df_logs["status"].dropna().unique().tolist()),
                default=[],
            )
            logs_view = df_logs.copy()
            if status_filter:
                logs_view = logs_view[logs_view["status"].isin(status_filter)]

            st.dataframe(logs_view, use_container_width=True, hide_index=True)
            st.download_button(
                "Download filtered CSV",
                data=logs_view.to_csv(index=False).encode("utf-8"),
                file_name="email_audit_logs.csv",
                mime="text/csv",
                type="primary",
            )


if __name__ == "__main__":
    main()

