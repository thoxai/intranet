"""Laden und Aufbereiten lokaler CSV-/Cache-Daten für alle Streamlit-Seiten."""

import io
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from src.config import find_data_file
from src.version_checks import eval_cms, eval_mysql, eval_php, worst_level


def parse_pipe_list(raw: str) -> List[Dict[str, str]]:
    s = (raw or "").strip()
    if not s or s == "-":
        return []
    items = []
    for part in s.split("|"):
        p = part.strip()
        if not p:
            continue
        m = re.match(r"^(.+?)\s*\(([^)]+)\)$", p)
        if m:
            items.append({"name": m.group(1).strip(), "version": m.group(2).strip()})
        else:
            items.append({"name": p, "version": ""})
    return items


def _normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.fillna("")
    for col in df.columns:
        df[col] = df[col].astype(str).str.replace("\xa0", " ", regex=False).str.strip()
    worsts = [
        worst_level(
            eval_cms(r.get("cms", ""), r.get("cms_version", "")),
            eval_php(r.get("php_version", "")),
            eval_mysql(r.get("mysql_version", "")),
        )
        for _, r in df.iterrows()
    ]
    df["_worst"] = worsts
    return df


@st.cache_data(ttl=60)
def load_csv(path_str: str) -> pd.DataFrame:
    df = pd.read_csv(path_str, sep=";", dtype=str, encoding="utf-8-sig")
    return _normalize_df(df)


def load_csv_bytes(raw_bytes: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(raw_bytes), sep=";", dtype=str, encoding="utf-8-sig")
    return _normalize_df(df)


@st.cache_data(ttl=300)
def load_ip_cache(path_str: str) -> Dict[str, str]:
    p = Path(path_str)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data.get("ips", {}) if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_domain_context() -> Tuple[Optional[pd.DataFrame], Dict[str, str]]:
    """
    Lädt Domaindaten für die aktuelle Streamlit-Unterseite:
    1. Optionaler Upload in der Seitenleiste (wird in session_state zwischengespeichert)
    2. Lokale ./data/domains_data.csv (oder ./domains_data.csv)
    """
    ip_path = find_data_file("domains_ip_cache.json")
    ip_map = load_ip_cache(str(ip_path))

    uploaded = st.sidebar.file_uploader("Lokale CSV laden (optional)", type=["csv"], key="global_csv_upload")
    if uploaded is not None:
        raw = uploaded.getvalue()
        st.session_state["uploaded_csv_bytes"] = raw
        st.session_state["uploaded_csv_name"] = uploaded.name

    if st.sidebar.button("Daten neu laden"):
        st.cache_data.clear()
        st.session_state.pop("uploaded_csv_bytes", None)
        st.session_state.pop("uploaded_csv_name", None)
        st.rerun()

    if "uploaded_csv_bytes" in st.session_state:
        st.sidebar.caption(f"Aktiv: {st.session_state.get('uploaded_csv_name', 'Upload.csv')}")
        return load_csv_bytes(st.session_state["uploaded_csv_bytes"]), ip_map

    csv_path = find_data_file("domains_data.csv")
    if csv_path.exists():
        return load_csv(str(csv_path)), ip_map

    return None, ip_map


def show_no_data_hint() -> None:
    st.info(
        "Noch keine Daten geladen. Dieses Repository enthält bewusst keine Datenbank und keine CSV-Daten. "
        "Lege deine lokale `domains_data.csv` in `./data/domains_data.csv` ab oder lade sie links über den CSV-Upload hoch."
    )
