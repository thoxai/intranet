"""Laden, dauerhaftes Speichern und Aufbereiten lokaler CSV-/Cache-Daten."""

import hashlib
import io
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from src.config import DATA_DIR, find_data_file
from src.version_checks import eval_cms, eval_mysql, eval_php, worst_level

PERSISTED_CSV = DATA_DIR / "domains_data.csv"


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
def load_csv(path_str: str, mtime: float) -> pd.DataFrame:
    """Liest die CSV und nutzt mtime als Cache-Schlüssel, damit Updates sofort greifen."""
    _ = mtime
    df = pd.read_csv(path_str, sep=";", dtype=str, encoding="utf-8-sig")
    return _normalize_df(df)


def _save_uploaded_csv(raw_bytes: bytes) -> None:
    """Validiert und speichert die hochgeladene CSV dauerhaft unter data/domains_data.csv."""
    # Kurze Validierung, damit keine kaputte Datei eine gültige CSV überschreibt
    test_df = pd.read_csv(io.BytesIO(raw_bytes), sep=";", dtype=str, encoding="utf-8-sig")
    if test_df.empty or "domain" not in {str(c).strip().lower() for c in test_df.columns}:
        raise ValueError("CSV ist leer oder enthält keine Spalte 'domain' (Semikolon-getrennt erwartet).")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = PERSISTED_CSV.with_suffix(".csv.tmp")
    tmp_path.write_bytes(raw_bytes)
    tmp_path.replace(PERSISTED_CSV)
    st.cache_data.clear()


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
    1. Hochgeladene CSV wird dauerhaft in ./data/domains_data.csv gespeichert
       (bleibt erhalten, bis sie manuell gelöscht oder neu hochgeladen wird).
    2. Falls ./data/domains_data.csv existiert, wird sie automatisch geladen.
    """
    ip_path = find_data_file("domains_ip_cache.json")
    ip_map = load_ip_cache(str(ip_path))

    uploaded = st.sidebar.file_uploader(
        "CSV hochladen / aktualisieren",
        type=["csv"],
        key="global_csv_upload",
    )
    if uploaded is not None:
        raw = uploaded.getvalue()
        digest = hashlib.sha256(raw).hexdigest()
        if st.session_state.get("last_saved_csv_hash") != digest:
            try:
                _save_uploaded_csv(raw)
                st.session_state["last_saved_csv_hash"] = digest
                st.sidebar.success("Dauerhaft gespeichert in data/domains_data.csv")
            except Exception as exc:
                st.sidebar.error(f"Speichern fehlgeschlagen: {exc}")

    csv_path = PERSISTED_CSV if PERSISTED_CSV.exists() else find_data_file("domains_data.csv")
    if csv_path.exists():
        mtime = csv_path.stat().st_mtime
        ts = datetime.fromtimestamp(mtime).strftime("%d.%m.%Y %H:%M")
        st.sidebar.caption(f"Aktiv: `data/{csv_path.name}` (Stand: {ts})")

    if st.sidebar.button("Neu laden", width="stretch"):
        st.cache_data.clear()
        st.rerun()

    if csv_path.exists():
        return load_csv(str(csv_path), csv_path.stat().st_mtime), ip_map

    return None, ip_map


def show_no_data_hint() -> None:
    st.info(
        "Noch keine Daten vorhanden. Lade eine `domains_data.csv` links in der Seitenleiste hoch – "
        "sie wird dauerhaft in `./data/domains_data.csv` gespeichert, bis du sie manuell löschst oder aktualisierst."
    )


XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def df_to_xlsx_bytes(df: pd.DataFrame, sheet_name: str = "Export") -> bytes:
    """Exportiert ein DataFrame als sauber formatierte XLSX-Datei (Bytes)."""
    from openpyxl.utils import get_column_letter

    buf = io.BytesIO()
    safe_sheet = (sheet_name or "Export")[:31]
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=safe_sheet)
        ws = writer.sheets[safe_sheet]
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for idx, col_name in enumerate(df.columns, start=1):
            max_len = len(str(col_name))
            for val in df[col_name].head(200):
                line_max = max((len(p) for p in str(val).splitlines()), default=0)
                if line_max > max_len:
                    max_len = line_max
            ws.column_dimensions[get_column_letter(idx)].width = min(max_len + 3, 45)
    return buf.getvalue()
