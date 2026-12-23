"""Gemeinsames Design-System (Navy/Teal) passend zur HTML-Vorlage domainuebersicht_2026_interaktiv_v3."""

from __future__ import annotations

import html
import json
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from src.config import HOSTER_URLS
from src.data_loader import parse_pipe_list
from src.version_checks import eval_cms, eval_mysql, eval_php, worst_level

TEMPLATE_CSS = """
<style>
:root {
    --bg: #f4f7f8;
    --surface: #ffffff;
    --text: #1b2a38;
    --muted: #5a6d7c;
    --border: #dce5e9;
    --accent: #0f766e;
    --accent-light: #e6f4f2;
    --navy: #0f2942;
    --ok-bg: #dcfce7;
    --ok-text: #166534;
    --err-bg: #fee2e2;
    --err-text: #991b1b;
    --warn-bg: #fef3c7;
    --warn-text: #92400e;
    --grey-bg: #f1f5f9;
    --grey-text: #475569;
}

/* Globale Schriftgröße vergrößern (skaliert alle rem-Werte auf jeder Seite um +12,5 %) */
html {
    font-size: 18px;
}

.stApp {
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}

/* Transparentes oberes Streamlit-Chrome, damit der abgerundete Header frei steht */
header[data-testid="stHeader"] {
    background: transparent;
}

.block-container {
    max-width: 1360px !important;
    padding-top: 2.25rem;
    padding-bottom: 0.75rem;
    padding-left: 5rem !important;
    padding-right: 5rem !important;
}

/* Sidebar + Markenkopf "EVENTUS Intranet" (Dunkelblau, weiße Schrift, grüner Hover-/Aktiv-Kasten) */
section[data-testid="stSidebar"] {
    background: var(--navy);
    border-right: none;
    box-shadow: 2px 0 12px rgba(15, 41, 66, 0.14);
    color: #ffffff;
}
div[data-testid="stSidebarHeader"] {
    padding: 0.75rem 1rem 0.25rem 1rem;
    min-height: 0;
}
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button,
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg {
    color: #ffffff !important;
    fill: #ffffff !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] {
    padding-top: 0;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"]::before {
    content: "EVENTUS Intranet";
    display: block;
    margin: 0.25rem 1rem 0.65rem 1rem;
    padding: 0;
    background: none;
    border: none;
    border-radius: 0;
    box-shadow: none;
    color: #ffffff;
    font-size: 1.25rem;
    font-weight: 800;
    letter-spacing: -0.01em;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a {
    border-radius: 8px;
    margin: 0.12rem 0.5rem;
    font-size: 1.02rem;
    color: #ffffff !important;
    transition: background 0.15s ease;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a span,
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a p {
    font-size: 1.02rem;
    color: #ffffff !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover {
    background: var(--accent) !important;
    color: #ffffff !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] {
    background: var(--accent) !important;
    color: #ffffff !important;
    font-weight: 700;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] span {
    font-weight: 700;
}
section[data-testid="stSidebar"] .stButton > button {
    width: 100%;
    background: var(--accent);
    color: #fff;
    border: none;
    border-radius: 8px;
    font-weight: 600;
}
section[data-testid="stSidebar"] .stButton > button:hover {
    background: #14968c;
    color: #fff;
}
/* Trennstriche in der linken Navigationsleiste entfernen */
section[data-testid="stSidebar"] hr,
section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"] {
    display: none !important;
    border: none !important;
}
/* Version & Stand unten in der linken Leiste */
div[data-testid="stSidebarContent"] {
    display: flex;
    flex-direction: column;
    min-height: 100vh;
}
div[data-testid="stSidebarUserContent"] {
    margin-top: auto;
    padding-bottom: 0.75rem;
}
.tpl-sidebar-footer {
    font-size: 0.82rem;
    color: rgba(255, 255, 255, 0.8);
    padding: 0.5rem 0.25rem 0 0.25rem;
    line-height: 1.45;
}
.tpl-sidebar-footer strong {
    color: #ffffff;
}
/* Größeres Chat-Eingabefeld direkt unter Projekt-DB-Zeile, exakt gleiche Breite wie Header/Chat-Verlauf */
div[data-testid="stBottom"] {
    position: static !important;
    background: transparent !important;
    width: 100% !important;
    padding: 0 !important;
    margin-top: 0 !important;
}
div[data-testid="stBottom"] > div {
    width: 100% !important;
    max-width: 100% !important;
    padding: 0 !important;
    margin: 0 !important;
}
div[data-testid="stBottomBlockContainer"] {
    max-width: 1360px !important;
    width: 100% !important;
    margin: 0 auto !important;
    padding: 0.25rem 5rem 2rem 5rem !important;
    box-sizing: border-box !important;
}
div[data-testid="stChatInput"] {
    width: 100% !important;
    max-width: 100% !important;
}
div[data-testid="stChatInput"] textarea {
    min-height: 150px !important;
    color: #000000 !important;
    caret-color: #000000 !important;
}
div[data-testid="stChatInput"] textarea::placeholder {
    color: #475569 !important;
}
.tpl-text-link {
    color: #0563c1 !important;
    font-size: 0.88rem;
    font-weight: 600;
    text-decoration: none !important;
    cursor: pointer;
}
.tpl-text-link:hover {
    text-decoration: underline !important;
}

/* Buttons & Download-Buttons */
.stButton > button,
.stDownloadButton > button {
    background: var(--navy);
    color: #fff;
    border: none;
    border-radius: 8px;
    font-size: 0.84rem;
    font-weight: 600;
    padding: 0.48rem 0.95rem;
    transition: background 0.15s ease, transform 0.12s ease;
}
.stButton > button:hover,
.stDownloadButton > button:hover {
    background: var(--accent);
    color: #fff;
}

/* Header-Banner (modern abgerundet, weniger Abstand oben über Überschrift) */
.tpl-header {
    background: linear-gradient(135deg, var(--navy), var(--accent));
    color: #fff;
    padding: 1.05rem 1.75rem 1.2rem 1.75rem;
    border-radius: 16px;
    overflow: hidden;
    margin-bottom: 1.1rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 1rem;
    box-shadow: 0 8px 24px rgba(15, 41, 66, 0.14);
}
.tpl-header h1 {
    font-size: 1.55rem;
    font-weight: 700;
    margin: 0 0 0.2rem 0 !important;
    padding: 0 !important;
    color: #fff;
    line-height: 1.2;
}
.tpl-header p {
    color: #d1fae5;
    font-size: 0.9rem;
    margin: 0 !important;
    padding: 0 !important;
}
.tpl-stats {
    display: flex;
    gap: 0.65rem;
    flex-wrap: wrap;
}
.tpl-stat-pill {
    background: rgba(255, 255, 255, 0.15);
    border: 1px solid rgba(255, 255, 255, 0.26);
    border-radius: 10px;
    padding: 0.48rem 0.9rem;
    text-align: center;
    min-width: 84px;
    backdrop-filter: blur(4px);
}
.tpl-stat-pill .num {
    font-size: 1.2rem;
    font-weight: 700;
    display: block;
    line-height: 1.2;
}
.tpl-stat-pill .lbl {
    font-size: 0.7rem;
    opacity: 0.92;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}

/* Filter- & Expander-Karten */
div[data-testid="stExpander"] {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    box-shadow: 0 4px 12px rgba(15, 41, 66, 0.04);
    overflow: hidden;
}
div[data-testid="stExpander"] summary p {
    font-size: 0.8rem;
    font-weight: 700;
    color: var(--navy);
    text-transform: uppercase;
    letter-spacing: 0.03em;
}

/* KPI Metric Cards */
div[data-testid="stMetric"] {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 0.95rem 1.1rem;
    box-shadow: 0 4px 12px rgba(15, 41, 66, 0.04);
}
div[data-testid="stMetricLabel"] p {
    font-size: 0.73rem;
    font-weight: 600;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.03em;
}
div[data-testid="stMetricValue"] {
    color: var(--navy);
    font-weight: 700;
}

/* Haupt-Tabelle (wie Vorlage) */
.tpl-table-wrap {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    overflow-x: auto;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.03);
    margin-bottom: 0.85rem;
}
.tpl-table {
    width: 100%;
    border-collapse: collapse;
    min-width: 780px;
    font-size: 0.81rem;
}
.tpl-table th {
    background: var(--navy);
    color: #fff;
    text-align: left;
    padding: 0.62rem 0.55rem;
    font-size: 0.71rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    white-space: nowrap;
}
.tpl-table td {
    padding: 0.52rem 0.55rem;
    border-bottom: 1px solid var(--border);
    vertical-align: middle;
    color: var(--text);
}
.tpl-table tr:nth-child(even) td { background: #f9fbfc; }
.tpl-table tr:hover td { background: #eef6f5; }
.tpl-table a {
    color: #0563c1;
    text-decoration: none;
    font-weight: 600;
}
.tpl-table a:hover { text-decoration: underline; }

/* Badges & CMS-Buttons */
.tpl-badge {
    display: inline-block;
    padding: 0.16rem 0.5rem;
    border-radius: 999px;
    font-size: 0.71rem;
    font-weight: 600;
    white-space: nowrap;
}
.b-intern { background: #e0f2fe; color: #075985; }
.b-extern { background: #ede9fe; color: #5b21b6; }
.b-alt { background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; }
.b-ok { background: var(--ok-bg); color: var(--ok-text); }
.b-teal { background: #ccfbf1; color: #115e59; }
.b-err { background: var(--err-bg); color: var(--err-text); }
.b-warn { background: var(--warn-bg); color: var(--warn-text); }
.b-neutral { background: var(--grey-bg); color: var(--grey-text); }
.tpl-dash { color: var(--muted); font-weight: 600; padding-left: 0.25rem; }

.tpl-cms-pill {
    display: inline-flex;
    align-items: center;
    background: var(--accent-light);
    color: var(--accent) !important;
    border: 1px solid #b8dfd9;
    padding: 0.22rem 0.6rem;
    border-radius: 6px;
    font-size: 0.78rem;
    font-weight: 600;
    white-space: nowrap;
    text-decoration: none !important;
    cursor: pointer;
    transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}
.tpl-cms-pill:hover {
    background: var(--accent);
    color: #fff !important;
    border-color: var(--accent);
    text-decoration: none !important;
}
.tpl-cms-pill.cms-warn {
    background: var(--warn-bg);
    color: var(--warn-text) !important;
    border-color: #fcd34d;
}
.tpl-cms-pill.cms-warn:hover {
    background: #f59e0b;
    color: #fff !important;
    border-color: #f59e0b;
}
.tpl-cms-pill.cms-err {
    background: var(--err-bg);
    color: var(--err-text) !important;
    border-color: #fca5a5;
}
.tpl-cms-pill.cms-err:hover {
    background: #dc2626;
    color: #fff !important;
    border-color: #dc2626;
}
.tpl-cms-pill.scan-only {
    background: #f1f5f9;
    color: #334155 !important;
    border-color: #cbd5e1;
}
.tpl-cms-pill.scan-only:hover {
    background: var(--navy);
    color: #fff !important;
    border-color: var(--navy);
}

/* Modal-Popup (reines CSS :target, öffnet sofort bei Klick auf CMS) */
.tpl-modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(15, 41, 66, 0.58);
    display: none;
    align-items: center;
    justify-content: center;
    z-index: 999999;
    padding: 1rem;
    backdrop-filter: blur(2px);
}
.tpl-modal-backdrop:target {
    display: flex;
}
.tpl-modal-bg-close {
    position: fixed;
    inset: 0;
    z-index: 1;
    cursor: default;
}
.tpl-modal-dialog {
    position: relative;
    z-index: 2;
    background: #fff;
    border-radius: 14px;
    width: 100%;
    max-width: 580px;
    max-height: 90vh;
    display: flex;
    flex-direction: column;
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.28);
    overflow: hidden;
    animation: tplPop 0.16s ease-out;
}
@keyframes tplPop {
    from { transform: scale(0.96); opacity: 0; }
    to { transform: scale(1); opacity: 1; }
}
.tpl-modal-x {
    color: #fff !important;
    text-decoration: none !important;
    font-size: 1.55rem;
    line-height: 1;
    padding: 0 0.25rem;
    opacity: 0.85;
    transition: opacity 0.15s ease;
}
.tpl-modal-x:hover {
    opacity: 1;
}
.tpl-modal-footer {
    padding: 0.8rem 1.25rem;
    background: #f8fafc;
    border-top: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.8rem;
    color: var(--muted);
}
.tpl-modal-footer a {
    color: #0563c1 !important;
    font-weight: 600;
    text-decoration: none !important;
}
.tpl-modal-footer a:hover {
    text-decoration: underline !important;
}

/* Detail-Karte (Wappalyzer-Modal-Stil) */
.tpl-modal-card {
    background: #fff;
    border: 1px solid var(--border);
    border-radius: 12px;
    box-shadow: 0 6px 20px rgba(15, 41, 66, 0.08);
    overflow: hidden;
    margin-top: 0.5rem;
}
.tpl-modal-header {
    background: var(--navy);
    color: #fff;
    padding: 1rem 1.25rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.5rem;
}
.tpl-modal-header h2 {
    font-size: 1.05rem;
    font-weight: 700;
    margin: 0 !important;
    padding: 0 !important;
    color: #fff;
}
.tpl-modal-header .sub {
    font-size: 0.78rem;
    color: #cbd5e1;
    margin-top: 0.12rem;
}
.tpl-modal-header a {
    color: #a7f3d0;
    text-decoration: none;
    font-weight: 600;
    font-size: 0.84rem;
}
.tpl-modal-header a:hover { text-decoration: underline; }
.tpl-modal-body { padding: 1.15rem 1.25rem; overflow-y: auto; }

.tpl-tech-group { margin-bottom: 1.05rem; }
.tpl-tech-group:last-child { margin-bottom: 0; }
.tpl-tech-group-title {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    margin-bottom: 0.45rem;
    border-bottom: 1px solid var(--border);
    padding-bottom: 0.25rem;
}
.tpl-tech-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    padding: 0.36rem 0;
    font-size: 0.87rem;
}
.tpl-tech-name { font-weight: 600; color: var(--text); }
.tpl-ver-wrap { display: flex; flex-direction: column; gap: 0.08rem; }
.tpl-ver-note { font-size: 0.72rem; color: var(--muted); }
.tpl-tech-ver {
    font-size: 0.77rem;
    background: #f1f5f9;
    color: #334155;
    padding: 0.15rem 0.5rem;
    border-radius: 5px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
.tpl-plugin-list {
    display: flex;
    flex-wrap: wrap;
    gap: 0.32rem;
    margin-top: 0.25rem;
    margin-bottom: 0.55rem;
}
.tpl-plugin-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    padding: 0.18rem 0.52rem;
    border-radius: 6px;
    font-size: 0.75rem;
    font-weight: 600;
}
.tpl-plugin-chip.wp { background: #dbeafe; color: #1e40af; border: 1px solid #bfdbfe; }
.tpl-plugin-chip.other { background: #fef3c7; color: #92400e; border: 1px solid #fde68a; }
.tpl-plugin-chip.theme { background: #f3e8ff; color: #6b21a8; border: 1px solid #e9d5ff; }
.tpl-err-box {
    background: var(--err-bg);
    color: var(--err-text);
    border-radius: 6px;
    padding: 0.55rem 0.75rem;
    font-size: 0.8rem;
    margin-top: 0.45rem;
    word-break: break-word;
}
.tpl-card-section {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1rem 1.2rem;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.03);
    margin-bottom: 1rem;
}
.tpl-card-section h3 {
    font-size: 0.96rem;
    font-weight: 700;
    color: var(--navy);
    margin: 0 0 0.6rem 0;
}
a.tpl-home-card-link,
a.tpl-home-card-link:visited {
    display: block;
    text-decoration: none !important;
    color: inherit !important;
    cursor: pointer;
}
a.tpl-home-card-link .tpl-card-section {
    min-height: 7.2rem;
    transition: border-color 0.15s ease, box-shadow 0.15s ease, transform 0.15s ease;
}
a.tpl-home-card-link:hover .tpl-card-section {
    border-color: var(--accent);
    box-shadow: 0 6px 16px rgba(15, 41, 66, 0.1);
    transform: translateY(-2px);
}
a.tpl-home-card-link:hover .tpl-card-section h3 {
    color: var(--accent);
}
.tpl-empty {
    text-align: center;
    padding: 2rem 1rem;
    color: var(--muted);
    font-size: 0.92rem;
}
</style>
"""


def _esc(val: Any) -> str:
    return html.escape(str("" if val is None else val), quote=True)


def apply_theme() -> None:
    from src.config import APP_VERSION, get_app_last_updated

    st.markdown(TEMPLATE_CSS, unsafe_allow_html=True)
    updated = get_app_last_updated()
    st.sidebar.markdown(
        f'<div class="tpl-sidebar-footer">'
        f'<div><strong>Version {_esc(APP_VERSION)}</strong></div>'
        f'<div>Letzte Änderung: {_esc(updated)}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_header(title: str, subtitle: str, pills: Optional[List[Tuple[str, Any]]] = None) -> None:
    pills_html = ""
    if pills:
        inner = "".join(
            f'<div class="tpl-stat-pill"><span class="num">{_esc(val)}</span>'
            f'<span class="lbl">{_esc(label)}</span></div>'
            for label, val in pills
        )
        pills_html = f'<div class="tpl-stats">{inner}</div>'
    st.markdown(
        f'<div class="tpl-header"><div><h1>{_esc(title)}</h1><p>{_esc(subtitle)}</p></div>{pills_html}</div>',
        unsafe_allow_html=True,
    )


def _status_badge(val: str) -> str:
    if not val or val == "-":
        return '<span class="tpl-dash">-</span>'
    cls = "b-ok" if "AKTIV" in val.upper() else "b-warn"
    return f'<span class="tpl-badge {cls}">{_esc(val)}</span>'


def _reg_badge(val: str) -> str:
    if not val or val == "-":
        return '<span class="tpl-dash">-</span>'
    if val == "REGISTRIERT":
        return '<span class="tpl-badge b-ok">REGISTRIERT</span>'
    if val == "DNS-SERVERFEHLER":
        return '<span class="tpl-badge b-err">DNS-SERVERFEHLER</span>'
    return f'<span class="tpl-badge b-warn">{_esc(val)}</span>'


def _reach_badge(val: str) -> str:
    if not val or val == "-":
        return '<span class="tpl-dash">-</span>'
    if val.startswith("OK (200)"):
        return f'<span class="tpl-badge b-ok">{_esc(val)}</span>'
    if "FEHLER" in val:
        return f'<span class="tpl-badge b-err">{_esc(val)}</span>'
    return f'<span class="tpl-badge b-warn">{_esc(val)}</span>'


def _level_badge(status_obj: Dict[str, str]) -> str:
    lvl = status_obj.get("level", "unknown")
    cls = {"ok": "b-ok", "warn": "b-warn", "err": "b-err"}.get(lvl, "b-neutral")
    return f'<span class="tpl-badge {cls}" title="{_esc(status_obj.get("note", ""))}">{_esc(status_obj.get("label", "-"))}</span>'


def _cms_pill(row: pd.Series, modal_id: Optional[str] = None) -> str:
    cms = row.get("cms", "-")
    has_cms = bool(cms and cms not in ("-", "Keine Inhalte"))
    cms_st = eval_cms(cms, row.get("cms_version", ""))
    php_st = eval_php(row.get("php_version", ""))
    mysql_st = eval_mysql(row.get("mysql_version", ""))
    w = worst_level(cms_st, php_st, mysql_st)
    state_cls = " cms-err" if w == "err" else (" cms-warn" if w == "warn" else "")
    tip_parts = []
    for name, st_obj in ((cms if has_cms else "CMS", cms_st), ("PHP", php_st), ("MySQL", mysql_st)):
        if st_obj["level"] != "unknown" and st_obj["label"] != "-":
            tip_parts.append(f"{name}: {st_obj['label']}")
    tip = " | ".join(tip_parts) if tip_parts else "Details anzeigen"
    has_scan = bool(row.get("http_status") or row.get("technologies") or row.get("scan_error"))
    if has_cms:
        label = _esc(cms)
        cls = f"tpl-cms-pill{state_cls}"
    elif has_scan:
        label = "Scan-Info"
        cls = f"tpl-cms-pill scan-only{state_cls}"
    else:
        return '<span class="tpl-dash">-</span>'
    if modal_id:
        return f'<a href="#{_esc(modal_id)}" target="_self" class="{cls}" title="{_esc(tip)}">{label}</a>'
    return f'<span class="{cls}" title="{_esc(tip)}">{label}</span>'


def _build_detail_sections(row: pd.Series) -> str:
    cms_st = eval_cms(row.get("cms", ""), row.get("cms_version", ""))
    php_st = eval_php(row.get("php_version", ""))
    mysql_st = eval_mysql(row.get("mysql_version", ""))
    cms_name = row.get("cms") if row.get("cms") not in ("", "-") else "CMS"

    sections = [
        f"""
        <div class="tpl-tech-group">
            <div class="tpl-tech-group-title">Versionsprüfung (Ampel: Grün / Gelb / Rot)</div>
            <div class="tpl-tech-row">
                <div class="tpl-ver-wrap"><span class="tpl-tech-name">PHP</span><span class="tpl-ver-note">{_esc(php_st['note'])}</span></div>
                {_level_badge(php_st)}
            </div>
            <div class="tpl-tech-row">
                <div class="tpl-ver-wrap"><span class="tpl-tech-name">MySQL / Datenbank</span><span class="tpl-ver-note">{_esc(mysql_st['note'])}</span></div>
                {_level_badge(mysql_st)}
            </div>
            <div class="tpl-tech-row">
                <div class="tpl-ver-wrap"><span class="tpl-tech-name">{_esc(cms_name)}</span><span class="tpl-ver-note">{_esc(cms_st['note'])}</span></div>
                {_level_badge(cms_st)}
            </div>
        </div>
        """
    ]

    wp_plugins = parse_pipe_list(row.get("wp_plugins", ""))
    wp_themes = parse_pipe_list(row.get("wp_themes", ""))
    other_plugins = parse_pipe_list(row.get("other_plugins", ""))
    if wp_plugins or wp_themes or other_plugins:
        parts = []
        if wp_plugins:
            chips = "".join(
                f'<span class="tpl-plugin-chip wp">{_esc(p["name"])}'
                + (f' <span class="tpl-ver-note">v{_esc(p["version"])}</span>' if p["version"] else "")
                + "</span>"
                for p in wp_plugins
            )
            parts.append(f'<div class="tpl-ver-note"><strong>WordPress-Plugins ({len(wp_plugins)}):</strong></div><div class="tpl-plugin-list">{chips}</div>')
        if wp_themes:
            chips = "".join(
                f'<span class="tpl-plugin-chip theme">Theme: {_esc(t["name"])}'
                + (f' <span class="tpl-ver-note">v{_esc(t["version"])}</span>' if t["version"] else "")
                + "</span>"
                for t in wp_themes
            )
            parts.append(f'<div class="tpl-ver-note"><strong>Themes ({len(wp_themes)}):</strong></div><div class="tpl-plugin-list">{chips}</div>')
        if other_plugins:
            chips = "".join(
                f'<span class="tpl-plugin-chip other">{_esc(o["name"])}'
                + (f' <span class="tpl-ver-note">v{_esc(o["version"])}</span>' if o["version"] else "")
                + "</span>"
                for o in other_plugins
            )
            parts.append(f'<div class="tpl-ver-note"><strong>Andere Plugins / Erweiterungen ({len(other_plugins)}):</strong></div><div class="tpl-plugin-list">{chips}</div>')
        sections.append(
            f'<div class="tpl-tech-group"><div class="tpl-tech-group-title">Plugins &amp; Themes (markiert)</div>{"".join(parts)}</div>'
        )

    if row.get("http_status") or row.get("fallback_used") or row.get("server_header") or row.get("x_powered_by") or row.get("scan_error"):
        fb_label = {
            "none": "HTTPS (SSL gültig)",
            "ssl_unverified": "HTTPS (SSL-Fallback / verify=False)",
            "http": "HTTP-Fallback (kein HTTPS)",
            "failed": "Nicht erreichbar",
        }.get(row.get("fallback_used", ""), row.get("fallback_used") or "-")
        status_txt = f"HTTP {row['http_status']}" if row.get("http_status") else "Kein HTTP-Status"
        rows_html = [
            f'<div class="tpl-tech-row"><span class="tpl-tech-name">HTTP-Status</span><span class="tpl-tech-ver">{_esc(status_txt)}</span></div>',
            f'<div class="tpl-tech-row"><span class="tpl-tech-name">Verbindung / Fallback</span><span class="tpl-tech-ver">{_esc(fb_label)}</span></div>',
        ]
        if row.get("server_header"):
            rows_html.append(f'<div class="tpl-tech-row"><span class="tpl-tech-name">Server-Header</span><span class="tpl-tech-ver">{_esc(row["server_header"])}</span></div>')
        if row.get("x_powered_by"):
            rows_html.append(f'<div class="tpl-tech-row"><span class="tpl-tech-name">X-Powered-By</span><span class="tpl-tech-ver">{_esc(row["x_powered_by"])}</span></div>')
        if row.get("final_url"):
            rows_html.append(f'<div class="tpl-ver-note" style="word-break:break-all;">Ziel-URL: {_esc(row["final_url"])}</div>')
        if row.get("scan_error"):
            rows_html.append(f'<div class="tpl-err-box">{_esc(row["scan_error"])}</div>')
        sections.append(
            f'<div class="tpl-tech-group"><div class="tpl-tech-group-title">Live-Tech-Scan</div>{"".join(rows_html)}</div>'
        )

    tech_raw = row.get("technologies", "")
    if tech_raw:
        try:
            techs = json.loads(tech_raw)
        except Exception:
            techs = []
        if techs:
            groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            for t in techs:
                for cat in (t.get("categories") or ["Sonstige"]):
                    groups[cat].append(t)
            for cat in sorted(groups.keys()):
                items_html = "".join(
                    f'<div class="tpl-tech-row"><span class="tpl-tech-name">{_esc(t["name"])}</span>'
                    f'<span class="tpl-tech-ver">{_esc(", ".join(t["versions"]) if t.get("versions") else "erkannt")}</span></div>'
                    for t in groups[cat]
                )
                sections.append(
                    f'<div class="tpl-tech-group"><div class="tpl-tech-group-title">{_esc(cat)}</div>{items_html}</div>'
                )

    sections.append(
        f"""
        <div class="tpl-tech-group">
            <div class="tpl-tech-group-title">Bestandsdaten (Übersicht)</div>
            <div class="tpl-tech-row"><span class="tpl-tech-name">Hoster</span><span class="tpl-tech-ver">{_esc(row.get('hoster', '-'))}</span></div>
            <div class="tpl-tech-row"><span class="tpl-tech-name">Erreichbarkeit</span>{_reach_badge(row.get('erreichbarkeit', '-'))}</div>
            <div class="tpl-tech-row"><span class="tpl-tech-name">Register</span>{_reg_badge(row.get('registrierung', '-'))}</div>
        </div>
        """
    )
    return "".join(line.strip() for s in sections for line in s.splitlines())


def _render_modal_html(row: pd.Series, modal_id: str) -> str:
    target_url = row.get("final_url") or row.get("url") or "#"
    body_html = _build_detail_sections(row)
    return (
        f'<div id="{_esc(modal_id)}" class="tpl-modal-backdrop">'
        '<a href="#_" class="tpl-modal-bg-close" aria-label="Schließen"></a>'
        '<div class="tpl-modal-dialog">'
        '<div class="tpl-modal-header">'
        f'<div><h2>{_esc(row.get("domain", ""))}</h2><div class="sub">{_esc(row.get("firma", "-"))}</div></div>'
        '<a href="#_" class="tpl-modal-x" aria-label="Schließen">&times;</a>'
        '</div>'
        f'<div class="tpl-modal-body">{body_html}</div>'
        '<div class="tpl-modal-footer">'
        '<span>Klick auf &times; oder außerhalb schließt das Fenster</span>'
        f'<a href="{_esc(target_url)}" target="_blank" rel="noopener">Website öffnen &rarr;</a>'
        '</div>'
        '</div>'
        '</div>'
    )


def render_domain_table(df: pd.DataFrame) -> None:
    if df.empty:
        st.markdown(
            '<div class="tpl-table-wrap"><div class="tpl-empty">Keine Einträge entsprechen den aktuellen Filtern.</div></div>',
            unsafe_allow_html=True,
        )
        return

    body_rows = []
    modals_html = []
    for idx, (_, r) in enumerate(df.iterrows()):
        typ = r.get("typ", "Intern")
        typ_cls = "b-intern" if typ == "Intern" else ("b-extern" if typ == "Extern" else "b-alt")
        hoster = r.get("hoster", "")
        if not hoster or hoster in ("Unbekannt", "-"):
            hoster_html = '<span class="tpl-dash">-</span>'
        else:
            h_url = r.get("webspace_url") or HOSTER_URLS.get(hoster, "")
            hoster_html = f'<a href="{_esc(h_url)}" target="_blank" rel="noopener">{_esc(hoster)}</a>' if h_url else _esc(hoster)

        cms = r.get("cms", "-")
        has_cms = bool(cms and cms not in ("-", "Keine Inhalte"))
        has_scan = bool(r.get("http_status") or r.get("technologies") or r.get("scan_error"))
        modal_id = f"tech-modal-{idx}" if (has_cms or has_scan) else None
        if modal_id:
            modals_html.append(_render_modal_html(r, modal_id))

        body_rows.append(
            f"<tr>"
            f'<td><span class="tpl-badge {typ_cls}">{_esc(typ)}</span></td>'
            f"<td>{_esc(r.get('firma', '-'))}</td>"
            f'<td><a href="{_esc(r.get("url", "#"))}" target="_blank" rel="noopener">{_esc(r.get("domain", ""))}</a></td>'
            f"<td>{_status_badge(r.get('status', '-'))}</td>"
            f"<td>{_reg_badge(r.get('registrierung', '-'))}</td>"
            f"<td>{_cms_pill(r, modal_id=modal_id)}</td>"
            f"<td>{hoster_html}</td>"
            f"<td>{_esc(r.get('admin', '-'))}</td>"
            f"<td>{_reach_badge(r.get('erreichbarkeit', '-'))}</td>"
            f"</tr>"
        )

    table_html = (
        '<div class="tpl-table-wrap"><table class="tpl-table">'
        "<thead><tr>"
        "<th>Typ</th><th>Firma</th><th>Domain / Subdomain</th>"
        "<th>Status</th><th>Register</th><th>CMS &amp; Version</th>"
        "<th>Hoster</th><th>Admin Name</th><th>Erreichbarkeit</th>"
        "</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></div>"
        f"{''.join(modals_html)}"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_detail_card(row: pd.Series) -> None:
    target_url = row.get("final_url") or row.get("url") or "#"
    card_html = (
        '<div class="tpl-modal-card">'
        f'<div class="tpl-modal-header">'
        f'<div><h2>{_esc(row.get("domain", ""))}</h2><div class="sub">{_esc(row.get("firma", "-"))}</div></div>'
        f'<a href="{_esc(target_url)}" target="_blank" rel="noopener">Website öffnen &rarr;</a>'
        f'</div>'
        f'<div class="tpl-modal-body">{_build_detail_sections(row)}</div>'
        '</div>'
    )
    st.markdown(card_html, unsafe_allow_html=True)


def _inv_kat_badge(kategorie: str) -> str:
    kat = (kategorie or "").strip()
    cls_map = {
        "Notebook": "b-intern",
        "Smartphone": "b-extern",
        "Handyvertrag": "b-warn",
        "Drucker": "b-alt",
        "Sonstige Hardware": "b-neutral",
        "Software": "b-ok",
    }
    cls = cls_map.get(kat, "b-neutral")
    return f'<span class="tpl-badge {cls}">{_esc(kat or "-")}</span>'


def _inv_status_badge(status: str) -> str:
    s = (status or "").strip()
    if not s:
        return '<span class="tpl-dash">-</span>'
    if s == "Im Einsatz":
        cls = "b-ok"
    elif s in ("Lager / Frei",):
        cls = "b-intern"
    elif s in ("In Reparatur",):
        cls = "b-warn"
    elif s in ("Defekt", "Gekündigt"):
        cls = "b-err"
    else:
        cls = "b-neutral"
    return f'<span class="tpl-badge {cls}">{_esc(s)}</span>'


def _inv_detail_row(label: str, value: Any, badge_html: Optional[str] = None) -> str:
    if badge_html is not None:
        return f'<div class="tpl-tech-row"><span class="tpl-tech-name">{_esc(label)}</span>{badge_html}</div>'
    txt = str("" if value is None else value).strip()
    if not txt:
        return ""
    return f'<div class="tpl-tech-row"><span class="tpl-tech-name">{_esc(label)}</span><span class="tpl-tech-ver">{_esc(txt)}</span></div>'


def _inv_build_detail_sections(row: pd.Series) -> str:
    from src.inventar_store import (
        days_until_expiry,
        format_date_de,
        format_euro,
        get_missing_fields,
        parse_euro,
        parse_history,
    )

    kat = str(row.get("kategorie", "")).strip()
    sections: List[str] = []

    # 1. Stammdaten
    base_rows = [
        _inv_detail_row("Seriennummer", row.get("geraete_id", "")),
        _inv_detail_row("Kategorie", "", _inv_kat_badge(kat)),
        _inv_detail_row("Status", "", _inv_status_badge(row.get("status", ""))),
        _inv_detail_row("Bezeichnung", row.get("bezeichnung", "")),
        _inv_detail_row("Hersteller", row.get("hersteller", "")),
        _inv_detail_row("Modell", row.get("modell", "")),
        _inv_detail_row("ID", row.get("seriennummer", "")),
        _inv_detail_row("Firma", row.get("firma", "")),
        _inv_detail_row("Abteilung", row.get("abteilung", "")),
        _inv_detail_row("Standort", row.get("standort", "")),
    ]
    base_html = "".join(r for r in base_rows if r)
    sections.append(f'<div class="tpl-tech-group"><div class="tpl-tech-group-title">Stammdaten</div>{base_html}</div>')

    # 2. Besitz & Historie
    owner_rows = [
        _inv_detail_row("Aktueller Besitzer", row.get("besitzer", "") or "—"),
        _inv_detail_row("Vorbesitzer", row.get("vorbesitzer", "") or "—"),
        _inv_detail_row("Letzte Übergabe", format_date_de(row.get("uebergabe_datum", ""))),
    ]
    hist = parse_history(row.get("besitzer_historie", ""))
    hist_html = ""
    if hist:
        items = []
        for entry in reversed(hist):
            d_txt = format_date_de(entry.get("datum", ""))
            von = entry.get("von", "—")
            an = entry.get("an", "—")
            notiz = entry.get("notiz", "")
            line = f'<div class="tpl-ver-note" style="padding:0.2rem 0;border-top:1px dashed #e2e8f0;"><strong>{_esc(d_txt)}</strong>: {_esc(von)} &rarr; {_esc(an)}'
            if notiz:
                line += f' <span style="color:#64748b;">({_esc(notiz)})</span>'
            line += "</div>"
            items.append(line)
        hist_html = '<div style="margin-top:0.45rem;">' + "".join(items) + "</div>"
    sections.append(
        f'<div class="tpl-tech-group"><div class="tpl-tech-group-title">Besitzer &amp; Historie</div>'
        f'{"".join(r for r in owner_rows if r)}{hist_html}</div>'
    )

    # 3. Kategorie-spezifische Technik / Vertrag
    spec_rows: List[str] = []
    if kat in ("Notebook", "Sonstige Hardware"):
        spec_rows.extend([
            _inv_detail_row("Hostname", row.get("hostname", "")),
            _inv_detail_row("MAC-Adresse", row.get("mac_adresse", "")),
            _inv_detail_row("Betriebssystem", row.get("betriebssystem", "")),
            _inv_detail_row("RAM / Speicher", row.get("ram_speicher", "")),
        ])
    elif kat == "Smartphone":
        spec_rows.extend([
            _inv_detail_row("IMEI", row.get("imei", "")),
            _inv_detail_row("Rufnummer", row.get("rufnummer", "")),
            _inv_detail_row("Verknüpfter Vertrag", row.get("vertrags_id", "")),
            _inv_detail_row("MAC-Adresse", row.get("mac_adresse", "")),
        ])
    elif kat == "Handyvertrag":
        mp = parse_euro(row.get("monatspreis", ""))
        spec_rows.extend([
            _inv_detail_row("Rufnummer", row.get("rufnummer", "")),
            _inv_detail_row("Anbieter", row.get("anbieter", "")),
            _inv_detail_row("Tarif", row.get("tarif", "")),
            _inv_detail_row("SIM-Karten-Nr. (ICCID)", row.get("sim_karten_nr", "")),
            _inv_detail_row("Datenvolumen", row.get("datenvolumen", "")),
            _inv_detail_row("Monatspreis", format_euro(mp) if mp > 0 else row.get("monatspreis", "")),
            _inv_detail_row("Vertragsende", format_date_de(row.get("vertragsende", ""))),
            _inv_detail_row("Kündigungsfrist", row.get("kuendigungsfrist", "")),
            _inv_detail_row("Verknüpftes Gerät", row.get("geraet_verknuepft", "")),
        ])
    elif kat == "Drucker":
        spec_rows.extend([
            _inv_detail_row("IP-Adresse", row.get("ip_adresse", "")),
            _inv_detail_row("MAC-Adresse", row.get("mac_adresse", "")),
            _inv_detail_row("Anschlussart", row.get("anschluss_art", "")),
            _inv_detail_row("Toner- / Tintenmodell", row.get("toner_modell", "")),
            _inv_detail_row("Zählerstand", row.get("zaehlerstand", "")),
            _inv_detail_row("Wartungsvertrag", row.get("wartungsvertrag", "")),
        ])
    spec_html = "".join(r for r in spec_rows if r)
    if spec_html:
        sections.append(
            f'<div class="tpl-tech-group"><div class="tpl-tech-group-title">Details ({_esc(kat)})</div>{spec_html}</div>'
        )

    # 4. Kauf / Garantie
    kp = parse_euro(row.get("kaufpreis", ""))
    exp_days = days_until_expiry(row)
    exp_badge = None
    if exp_days is not None:
        if exp_days < 0:
            exp_badge = f'<span class="tpl-badge b-err">Abgelaufen ({abs(exp_days)} T.)</span>'
        elif exp_days <= 90:
            exp_badge = f'<span class="tpl-badge b-warn">In {exp_days} Tagen</span>'
        else:
            exp_badge = f'<span class="tpl-badge b-ok">Noch {exp_days} Tage</span>'
    fin_rows = [
        _inv_detail_row("Kauf- / Vertragsbeginn", format_date_de(row.get("kaufdatum", ""))),
        _inv_detail_row("Kaufpreis", format_euro(kp) if kp > 0 else row.get("kaufpreis", "")),
        _inv_detail_row("Lieferant / Händler", row.get("lieferant", "")),
        _inv_detail_row("Rechnungs- / Kunden-Nr.", row.get("rechnungsnr", "")),
        _inv_detail_row(
            "Garantie bis" if kat != "Handyvertrag" else "Vertragsende",
            format_date_de(row.get("garantie_bis", "") if kat != "Handyvertrag" else row.get("vertragsende", "")),
        ),
    ]
    if exp_badge:
        fin_rows.append(_inv_detail_row("Restlaufzeit", "", exp_badge))
    fin_html = "".join(r for r in fin_rows if r)
    if fin_html:
        sections.append(
            f'<div class="tpl-tech-group"><div class="tpl-tech-group-title">Beschaffung &amp; Laufzeit</div>{fin_html}</div>'
        )

    # 5. Fehlende Daten & Notizen
    missing = get_missing_fields(row)
    if missing:
        chips = "".join(f'<span class="tpl-plugin-chip other">{_esc(m)}</span>' for m in missing)
        sections.append(
            f'<div class="tpl-tech-group"><div class="tpl-tech-group-title">Fehlende Angaben ({len(missing)})</div>'
            f'<div class="tpl-plugin-list">{chips}</div></div>'
        )

    notizen = str(row.get("notizen", "")).strip()
    if notizen:
        sections.append(
            f'<div class="tpl-tech-group"><div class="tpl-tech-group-title">Notizen</div>'
            f'<div class="tpl-ver-note" style="font-size:0.84rem;color:var(--text);white-space:pre-wrap;">{_esc(notizen)}</div></div>'
        )

    return "".join(line.strip() for s in sections for line in s.splitlines())


def _inv_render_modal_html(row: pd.Series, modal_id: str) -> str:
    gid = str(row.get("geraete_id", "")).strip()
    sub_parts = [str(row.get("hersteller", "")).strip(), str(row.get("modell", "")).strip()]
    subtitle = " ".join(p for p in sub_parts if p) or str(row.get("bezeichnung", "")).strip() or str(row.get("kategorie", "")).strip()
    updated = str(row.get("aktualisiert_am", "")).strip()
    footer_left = f"Zuletzt aktualisiert: {_esc(updated)}" if updated else "Klick auf × oder außerhalb schließt das Fenster"
    return (
        f'<div id="{_esc(modal_id)}" class="tpl-modal-backdrop">'
        '<a href="#_" class="tpl-modal-bg-close" aria-label="Schließen"></a>'
        '<div class="tpl-modal-dialog">'
        '<div class="tpl-modal-header">'
        f'<div><h2>{_esc(gid)}</h2><div class="sub">{_esc(subtitle)}</div></div>'
        '<a href="#_" class="tpl-modal-x" aria-label="Schließen">&times;</a>'
        '</div>'
        f'<div class="tpl-modal-body">{_inv_build_detail_sections(row)}</div>'
        f'<div class="tpl-modal-footer"><span>{footer_left}</span><a href="#_" target="_self">Schließen</a></div>'
        '</div>'
        '</div>'
    )


def render_inventar_table(df: pd.DataFrame, use_query_edit: bool = True) -> None:
    """Rendert die Inventarliste als gestylte HTML-Tabelle; Klick auf die Geräte-ID öffnet das editierbare Popup."""
    from urllib.parse import quote

    from src.inventar_store import days_until_expiry, format_date_de, get_missing_fields

    if df.empty:
        st.markdown(
            '<div class="tpl-table-wrap"><div class="tpl-empty">Keine Inventareinträge vorhanden oder keine Treffer für die aktuellen Filter.</div></div>',
            unsafe_allow_html=True,
        )
        return

    body_rows: List[str] = []
    modals_html: List[str] = []
    for idx, (_, r) in enumerate(df.iterrows()):
        gid = str(r.get("geraete_id", "-")).strip() or "-"
        if use_query_edit:
            href = f"?inv_edit={quote(gid, safe='')}"
            title = "Klicken zum Bearbeiten / Löschen"
        else:
            modal_id = f"inv-modal-{idx}"
            modals_html.append(_inv_render_modal_html(r, modal_id))
            href = f"#{modal_id}"
            title = "Details & Historie anzeigen"

        kat = str(r.get("kategorie", "")).strip()
        model_parts = [str(r.get("hersteller", "")).strip(), str(r.get("modell", "")).strip()]
        model_txt = " ".join(p for p in model_parts if p)
        if not model_txt:
            model_txt = str(r.get("tarif", "")).strip() or str(r.get("bezeichnung", "")).strip() or "-"
        bez = str(r.get("bezeichnung", "")).strip()
        if bez and bez.lower() != model_txt.lower():
            model_html = f"<strong>{_esc(model_txt)}</strong><div style='font-size:0.72rem;color:var(--muted);'>{_esc(bez)}</div>"
        else:
            model_html = f"<strong>{_esc(model_txt)}</strong>"

        sn_or_id = str(r.get("seriennummer", "")).strip()
        if kat == "Handyvertrag":
            sn_or_id = str(r.get("rufnummer", "")).strip() or str(r.get("sim_karten_nr", "")).strip()
        elif kat == "Smartphone" and not sn_or_id:
            sn_or_id = str(r.get("imei", "")).strip()

        exp_raw = r.get("vertragsende", "") if kat == "Handyvertrag" else r.get("garantie_bis", "")
        exp_txt = format_date_de(exp_raw)
        exp_days = days_until_expiry(r)
        if not exp_txt:
            exp_html = '<span class="tpl-dash">-</span>'
        elif exp_days is not None and exp_days < 0:
            exp_html = f'<span class="tpl-badge b-err" title="Abgelaufen">{_esc(exp_txt)}</span>'
        elif exp_days is not None and exp_days <= 90:
            exp_html = f'<span class="tpl-badge b-warn" title="Läuft in {exp_days} Tagen ab">{_esc(exp_txt)}</span>'
        else:
            exp_html = _esc(exp_txt)

        missing = get_missing_fields(r)
        if missing:
            miss_html = f'<span class="tpl-badge b-warn" title="{_esc(", ".join(missing))}">{len(missing)} offen</span>'
        else:
            miss_html = '<span class="tpl-badge b-ok">Komplett</span>'

        body_rows.append(
            "<tr>"
            f'<td><a href="{_esc(href)}" target="_self" class="tpl-cms-pill" title="{_esc(title)}">{_esc(gid)}</a></td>'
            f"<td>{_inv_kat_badge(kat)}</td>"
            f"<td>{_inv_status_badge(r.get('status', ''))}</td>"
            f"<td>{model_html}</td>"
            f"<td>{_esc(sn_or_id or '-')}</td>"
            f"<td>{_esc(r.get('besitzer', '') or '-')}</td>"
            f"<td>{_esc(r.get('vorbesitzer', '') or '-')}</td>"
            f"<td>{_esc(r.get('standort', '') or '-')}</td>"
            f"<td>{exp_html}</td>"
            f"<td>{miss_html}</td>"
            "</tr>"
        )

    table_html = (
        '<div class="tpl-table-wrap"><table class="tpl-table">'
        "<thead><tr>"
        "<th>Seriennummer</th><th>Kategorie</th><th>Status</th><th>Gerät / Tarif</th>"
        "<th>ID / Rufnummer</th><th>Besitzer</th><th>Vorbesitzer</th>"
        "<th>Standort</th><th>Garantie / Ende</th><th>Daten</th>"
        "</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></div>"
        f"{''.join(modals_html)}"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def _inv_expiry_html(raw_date: Any, exp_days: Optional[int]) -> str:
    from src.inventar_store import format_date_de

    exp_txt = format_date_de(raw_date)
    if not exp_txt:
        return '<span class="tpl-dash">-</span>'
    if exp_days is not None and exp_days < 0:
        return f'<span class="tpl-badge b-err" title="Abgelaufen">{_esc(exp_txt)}</span>'
    if exp_days is not None and exp_days <= 90:
        return f'<span class="tpl-badge b-warn" title="Läuft in {exp_days} Tagen ab">{_esc(exp_txt)}</span>'
    return _esc(exp_txt)


def _inv_missing_html(missing: List[str]) -> str:
    if missing:
        return f'<span class="tpl-badge b-warn" title="{_esc(", ".join(missing))}">{len(missing)} offen</span>'
    return '<span class="tpl-badge b-ok">Komplett</span>'


def render_hardware_table(df: pd.DataFrame) -> None:
    """Rendert die Hardware-Tabelle (Notebooks, Smartphones, Drucker, Sonstige Hardware)."""
    from urllib.parse import quote

    from src.inventar_store import days_until_expiry, get_missing_fields

    if df.empty:
        st.markdown(
            '<div class="tpl-table-wrap"><div class="tpl-empty">Keine Hardware-Einträge vorhanden oder keine Treffer für die aktuellen Filter.</div></div>',
            unsafe_allow_html=True,
        )
        return

    body_rows: List[str] = []
    for _, r in df.iterrows():
        gid = str(r.get("geraete_id", "-")).strip() or "-"
        href = f"?inv_edit={quote(gid, safe='')}"
        kat = str(r.get("kategorie", "")).strip()

        model_parts = [str(r.get("hersteller", "")).strip(), str(r.get("modell", "")).strip()]
        model_txt = " ".join(p for p in model_parts if p) or str(r.get("bezeichnung", "")).strip() or "-"
        bez = str(r.get("bezeichnung", "")).strip()
        if bez and bez.lower() != model_txt.lower():
            model_html = f"<strong>{_esc(model_txt)}</strong><div style='font-size:0.72rem;color:var(--muted);'>{_esc(bez)}</div>"
        else:
            model_html = f"<strong>{_esc(model_txt)}</strong>"

        id_val = str(r.get("seriennummer", "")).strip()
        if kat == "Smartphone" and not id_val:
            id_val = str(r.get("imei", "")).strip()

        body_rows.append(
            "<tr>"
            f'<td><a href="{_esc(href)}" target="_self" class="tpl-cms-pill" title="Klicken zum Bearbeiten / Löschen">{_esc(gid)}</a></td>'
            f"<td>{_inv_kat_badge(kat)}</td>"
            f"<td>{_inv_status_badge(r.get('status', ''))}</td>"
            f"<td>{model_html}</td>"
            f"<td>{_esc(id_val or '-')}</td>"
            f"<td>{_esc(r.get('besitzer', '') or '-')}</td>"
            f"<td>{_esc(r.get('vorbesitzer', '') or '-')}</td>"
            f"<td>{_esc(r.get('standort', '') or '-')}</td>"
            f"<td>{_inv_expiry_html(r.get('garantie_bis', ''), days_until_expiry(r))}</td>"
            f"<td>{_inv_missing_html(get_missing_fields(r))}</td>"
            "</tr>"
        )

    table_html = (
        '<div class="tpl-table-wrap"><table class="tpl-table">'
        "<thead><tr>"
        "<th>Seriennummer</th><th>Kategorie</th><th>Status</th><th>Gerät</th>"
        "<th>ID / IMEI</th><th>Besitzer</th><th>Vorbesitzer</th>"
        "<th>Standort</th><th>Garantie bis</th><th>Daten</th>"
        "</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_software_table(df: pd.DataFrame) -> None:
    """Rendert die Software-Tabelle mit software-spezifischen Spalten."""
    from urllib.parse import quote

    if df.empty:
        st.markdown(
            '<div class="tpl-table-wrap"><div class="tpl-empty">Keine Software-Einträge vorhanden oder keine Treffer für die aktuellen Filter.</div></div>',
            unsafe_allow_html=True,
        )
        return

    body_rows: List[str] = []
    for _, r in df.iterrows():
        gid = str(r.get("geraete_id", "-")).strip() or "-"
        href = f"?inv_edit={quote(gid, safe='')}"
        prog = str(r.get("modell", "")).strip() or str(r.get("bezeichnung", "")).strip() or "-"
        zweck = str(r.get("bezeichnung", "")).strip()
        if zweck.lower() == prog.lower():
            zweck = ""

        # Erste Lizenz-Zeile aus Notizen herausziehen, falls vorhanden
        liz_txt = ""
        for line in str(r.get("notizen", "")).splitlines():
            ls = line.strip()
            if ls.lower().startswith("lizenz:"):
                liz_txt = ls.split(":", 1)[1].strip()
                break
        if len(liz_txt) > 58:
            liz_txt = liz_txt[:55].rstrip() + "…"

        body_rows.append(
            "<tr>"
            f'<td><a href="{_esc(href)}" target="_self" class="tpl-cms-pill" title="Klicken zum Bearbeiten / Löschen">{_esc(gid)}</a></td>'
            f"<td><strong>{_esc(prog)}</strong></td>"
            f"<td>{_esc(r.get('hersteller', '') or '-')}</td>"
            f"<td>{_esc(zweck or '-')}</td>"
            f"<td>{_esc(r.get('standort', '') or '-')}</td>"
            f"<td>{_inv_status_badge(r.get('status', ''))}</td>"
            f"<td>{_esc(liz_txt or '-')}</td>"
            "</tr>"
        )

    table_html = (
        '<div class="tpl-table-wrap"><table class="tpl-table">'
        "<thead><tr>"
        "<th>Software-ID</th><th>Programm</th><th>Hersteller</th>"
        "<th>Einsatzzweck</th><th>Einsatzort</th><th>Status</th><th>Lizenz</th>"
        "</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_vertraege_table(df: pd.DataFrame) -> None:
    """Rendert die Handyvertrags-Tabelle mit vertrags-spezifischen Spalten."""
    from urllib.parse import quote

    from src.inventar_store import days_until_expiry, format_euro, get_missing_fields, parse_euro

    if df.empty:
        st.markdown(
            '<div class="tpl-table-wrap"><div class="tpl-empty">Keine Verträge vorhanden oder keine Treffer für die aktuellen Filter.</div></div>',
            unsafe_allow_html=True,
        )
        return

    body_rows: List[str] = []
    for _, r in df.iterrows():
        gid = str(r.get("geraete_id", "-")).strip() or "-"
        href = f"?inv_edit={quote(gid, safe='')}"
        tarif = str(r.get("tarif", "")).strip() or str(r.get("bezeichnung", "")).strip() or "-"
        bez = str(r.get("bezeichnung", "")).strip()
        if bez and bez.lower() != tarif.lower():
            tarif_html = f"<strong>{_esc(tarif)}</strong><div style='font-size:0.72rem;color:var(--muted);'>{_esc(bez)}</div>"
        else:
            tarif_html = f"<strong>{_esc(tarif)}</strong>"

        mp = parse_euro(r.get("monatspreis", ""))
        mp_txt = format_euro(mp) if mp > 0 else (str(r.get("monatspreis", "")).strip() or "-")

        body_rows.append(
            "<tr>"
            f'<td><a href="{_esc(href)}" target="_self" class="tpl-cms-pill" title="Klicken zum Bearbeiten / Löschen">{_esc(gid)}</a></td>'
            f"<td>{_inv_status_badge(r.get('status', ''))}</td>"
            f"<td>{_esc(r.get('anbieter', '') or '-')}</td>"
            f"<td>{tarif_html}</td>"
            f"<td>{_esc(r.get('rufnummer', '') or '-')}</td>"
            f"<td>{_esc(r.get('datenvolumen', '') or '-')}</td>"
            f"<td>{_esc(mp_txt)}</td>"
            f"<td>{_esc(r.get('besitzer', '') or '-')}</td>"
            f"<td>{_esc(r.get('geraet_verknuepft', '') or '-')}</td>"
            f"<td>{_inv_expiry_html(r.get('vertragsende', ''), days_until_expiry(r))}</td>"
            f"<td>{_inv_missing_html(get_missing_fields(r))}</td>"
            "</tr>"
        )

    table_html = (
        '<div class="tpl-table-wrap"><table class="tpl-table">'
        "<thead><tr>"
        "<th>Vertrags-ID</th><th>Status</th><th>Anbieter</th><th>Tarif</th>"
        "<th>Rufnummer</th><th>Daten</th><th>Preis / Monat</th>"
        "<th>Besitzer</th><th>Gerät</th><th>Vertragsende</th><th>Vollst.</th>"
        "</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def _aufg_status_badge(val: str) -> str:
    s = str("" if val is None else val).strip()
    if not s:
        return '<span class="tpl-dash">-</span>'
    up = s.upper()
    if "ABGESCHLOSSEN" in up or "ERLEDIGT" in up or "FERTIG" in up:
        cls = "b-teal"
    elif "IN BEARBEITUNG" in up:
        cls = "b-ok"
    elif "BLOCKIERT" in up or "ÜBERFÄLLIG" in up or "UEBERFAELLIG" in up or "DRINGEND" in up:
        cls = "b-err"
    elif "UNKLAR" in up or "ABSTIMMUNG" in up or "KLÄRUNG" in up or "ZURÜCKGESTELLT" in up:
        cls = "b-neutral"
    elif "LAUFEND" in up or "PARALLEL" in up:
        cls = "b-intern"
    elif "DIREKT" in up or "OFFEN" in up:
        cls = "b-warn"
    else:
        cls = "b-alt"
    return f'<span class="tpl-badge {cls}">{_esc(s)}</span>'


def _aufg_prio_badge(val: str) -> str:
    s = str("" if val is None else val).strip()
    if not s:
        return '<span class="tpl-dash">-</span>'
    up = s.upper()
    if up == "HOCH":
        cls = "b-err"
    elif up == "MITTEL":
        cls = "b-warn"
    elif up == "NIEDRIG":
        cls = "b-ok"
    else:
        cls = "b-neutral"
    return f'<span class="tpl-badge {cls}">{_esc(s)}</span>'


def render_aufgaben_table(df: pd.DataFrame, extra_query: Optional[Dict[str, str]] = None) -> None:
    """Rendert die Aufgabenliste als gestylte HTML-Tabelle; Klick auf den Namen öffnet die Detailansicht."""
    from urllib.parse import urlencode

    if df.empty:
        st.markdown(
            '<div class="tpl-table-wrap"><div class="tpl-empty">Keine Aufgaben vorhanden oder keine Treffer für die aktuellen Filter.</div></div>',
            unsafe_allow_html=True,
        )
        return

    base_params: Dict[str, str] = {k: v for k, v in (extra_query or {}).items() if v}

    body_rows: List[str] = []
    for _, r in df.iterrows():
        nr = str(r.get("nr", "")).strip() or "-"
        name = str(r.get("aufgabe", "")).strip() or "-"
        params = {"aufg_detail": nr, **base_params}
        href = f"?{urlencode(params)}"
        bereich = str(r.get("bereich", "")).strip() or "-"
        unterbereich = str(r.get("unterbereich", "")).strip() or "-"
        status = str(r.get("status", "")).strip()
        prio = str(r.get("prioritaet", "")).strip()

        body_rows.append(
            "<tr>"
            f'<td style="white-space:nowrap;font-weight:700;color:var(--navy);">{_esc(nr)}</td>'
            f'<td><a href="{_esc(href)}" target="_self" title="Details zur Aufgabe anzeigen">{_esc(name)}</a></td>'
            f"<td>{_esc(bereich)}</td>"
            f"<td>{_esc(unterbereich)}</td>"
            f"<td>{_aufg_status_badge(status)}</td>"
            f"<td>{_aufg_prio_badge(prio)}</td>"
            "</tr>"
        )

    table_html = (
        '<div class="tpl-table-wrap"><table class="tpl-table">'
        "<thead><tr>"
        "<th>Nr.</th><th>Aufgabe</th><th>Bereich</th><th>Unterbereich</th>"
        "<th>Status</th><th>Priorität</th>"
        "</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)

