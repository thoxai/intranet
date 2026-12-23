"""Datenmodell, Persistenz (CSV) und Hilfsfunktionen für die Aufgabenliste."""

from __future__ import annotations

import hashlib
import io
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from src.config import DATA_DIR

AUFGABEN_CSV = DATA_DIR / "aufgaben_data.csv"

AUFGABEN_COLUMNS: List[str] = [
    "nr",
    "bereich",
    "unterbereich",
    "aufgabe",
    "zeithorizont",
    "status",
    "prioritaet",
    "quelle",
    "details",
    "aktualisiert_am",
]

COLUMN_LABELS: Dict[str, str] = {
    "nr": "Nr.",
    "bereich": "Bereich",
    "unterbereich": "Unterbereich",
    "aufgabe": "Aufgabe",
    "zeithorizont": "Zeithorizont",
    "status": "Status",
    "prioritaet": "Priorität",
    "quelle": "Quelle / Abgleich",
    "details": "Details & Anmerkungen",
    "aktualisiert_am": "Zuletzt aktualisiert",
}

PRIORITAET_OPTIONEN: List[str] = [
    "",
    "Hoch",
    "Mittel",
    "Niedrig",
]

STATUS_VORSCHLAEGE: List[str] = [
    "Offen",
    "Laufend",
    "In Bearbeitung",
    "Erledigt",
    "Zurückgestellt",
    "Offen / Klärung",
    "Abstimmung erfolgt noch",
    "Ab Jan 2027 (parallel)",
    "Direkt im Januar 2027 (laut Angebot)",
    "Direkt im Januar 2027 (und Rü)",
    "Parallel mit TOM",
    "Start noch unklar",
]

ZEITHORIZONT_VORSCHLAEGE: List[str] = [
    "Kurzfristig",
    "Kurzfristig / Laufend",
    "Laufend",
    "Laufend / Kurzfristig",
    "Mittelfristig",
    "Mittelfristig (2027)",
    "Langfristig",
    "Optional / Langfristig",
    "Unklar",
]

QUELLE_VORSCHLAEGE: List[str] = [
    "Neu (Intranet)",
    "Neu (Notiz)",
    "Nur Excel",
    "Abgeglichen (Excel + Notiz)",
]


def empty_aufgaben_df() -> pd.DataFrame:
    return pd.DataFrame(columns=AUFGABEN_COLUMNS)


def _nr_sort_key(val: str) -> Tuple[int, int, str]:
    s = str(val).strip()
    if s.isdigit():
        return (0, int(s), s)
    return (1, 0, s.lower())


def sort_aufgaben_df(df: pd.DataFrame) -> pd.DataFrame:
    """Sortiert Aufgaben numerisch nach Nr. (nicht-numerische IDs am Ende)."""
    if df.empty:
        return df.copy()
    out = df.copy()
    out["_sort_key"] = out["nr"].astype(str).map(_nr_sort_key)
    out = out.sort_values("_sort_key").drop(columns=["_sort_key"]).reset_index(drop=True)
    return out


def normalize_aufgaben_df(df: pd.DataFrame) -> pd.DataFrame:
    """Stellt sicher, dass alle erwarteten Spalten existieren und sauber als Strings vorliegen."""
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    for col in AUFGABEN_COLUMNS:
        if col not in out.columns:
            out[col] = ""
    extra_cols = [c for c in out.columns if c not in AUFGABEN_COLUMNS]
    out = out[AUFGABEN_COLUMNS + extra_cols].fillna("")
    for col in out.columns:
        out[col] = out[col].astype(str).str.replace("\xa0", " ", regex=False).str.strip()
    mask_keep = (out["nr"] != "") | (out["aufgabe"] != "")
    return sort_aufgaben_df(out.loc[mask_keep].reset_index(drop=True))


def next_aufgabe_nr(df: pd.DataFrame) -> str:
    """Liefert die nächste freie numerische Aufgaben-Nummer."""
    max_num = 0
    if df is not None and not df.empty and "nr" in df.columns:
        for val in df["nr"].astype(str):
            s = val.strip()
            if s.isdigit():
                max_num = max(max_num, int(s))
    return str(max_num + 1)


@st.cache_data(ttl=15)
def _load_aufgaben_from_db_cached() -> pd.DataFrame:
    from src.db_schema import db_load_aufgaben, db_upsert_aufgaben_rows

    df = db_load_aufgaben()
    if df.empty and AUFGABEN_CSV.exists():
        seed_df = pd.read_csv(AUFGABEN_CSV, sep=";", dtype=str, encoding="utf-8-sig")
        seed_norm = normalize_aufgaben_df(seed_df)
        if not seed_norm.empty:
            db_upsert_aufgaben_rows(seed_norm, overwrite=False)
            df = db_load_aufgaben()
    return normalize_aufgaben_df(df)


def _load_aufgaben_from_csv() -> pd.DataFrame:
    if not AUFGABEN_CSV.exists():
        return empty_aufgaben_df()
    df = pd.read_csv(AUFGABEN_CSV, sep=";", dtype=str, encoding="utf-8-sig")
    return normalize_aufgaben_df(df)


def load_aufgaben_df() -> pd.DataFrame:
    """Lädt Aufgaben primär aus PostgreSQL (Backup/Fallback: data/aufgaben_data.csv)."""
    try:
        return _load_aufgaben_from_db_cached().copy()
    except Exception as db_exc:
        st.warning(f"PostgreSQL nicht erreichbar – lese Backup-CSV (`{db_exc}`).")
        try:
            return _load_aufgaben_from_csv()
        except Exception as csv_exc:
            st.error(f"Fehler beim Lesen von `data/aufgaben_data.csv`: {csv_exc}")
            return empty_aufgaben_df()


def save_aufgaben_df(df: pd.DataFrame) -> None:
    """Speichert die Aufgabenliste in PostgreSQL und aktualisiert zusätzlich das CSV-Backup."""
    from src.db_schema import db_replace_aufgaben

    norm = normalize_aufgaben_df(df)
    db_replace_aufgaben(norm)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = AUFGABEN_CSV.with_suffix(".csv.tmp")
    norm.to_csv(tmp_path, sep=";", index=False, encoding="utf-8-sig")
    tmp_path.replace(AUFGABEN_CSV)
    st.cache_data.clear()


def upsert_aufgabe(
    df: pd.DataFrame,
    record: Dict[str, str],
    original_nr: Optional[str] = None,
) -> Tuple[pd.DataFrame, str]:
    """Legt eine Aufgabe neu an oder aktualisiert eine bestehende."""
    out = normalize_aufgaben_df(df)
    nr = str(record.get("nr", "")).strip()
    aufgabe = str(record.get("aufgabe", "")).strip()
    if not nr:
        raise ValueError("Die Aufgaben-Nummer darf nicht leer sein.")
    if not aufgabe:
        raise ValueError("Der Aufgaben-Name darf nicht leer sein.")

    existing_nrs = {v.lower(): v for v in out["nr"].astype(str) if v.strip()}
    if original_nr is None:
        if nr.lower() in existing_nrs:
            raise ValueError(f"Die Aufgaben-Nummer '{nr}' existiert bereits.")
    else:
        if nr.lower() != original_nr.strip().lower() and nr.lower() in existing_nrs:
            raise ValueError(f"Die Aufgaben-Nummer '{nr}' ist bereits vergeben.")

    clean_rec = {c: str(record.get(c, "")).strip() for c in AUFGABEN_COLUMNS}
    clean_rec["nr"] = nr
    clean_rec["aufgabe"] = aufgabe
    clean_rec["aktualisiert_am"] = datetime.now().strftime("%Y-%m-%d %H:%M")

    if original_nr is not None:
        matches = out.index[out["nr"].str.lower() == original_nr.strip().lower()].tolist()
        if not matches:
            raise ValueError(f"Aufgabe Nr. '{original_nr}' wurde nicht gefunden.")
        idx = matches[0]
        for c in AUFGABEN_COLUMNS:
            out.at[idx, c] = clean_rec[c]
    else:
        new_row = pd.DataFrame([clean_rec], columns=AUFGABEN_COLUMNS)
        out = pd.concat([out, new_row], ignore_index=True)

    save_aufgaben_df(out)
    return sort_aufgaben_df(out), nr


def delete_aufgabe(df: pd.DataFrame, nr: str) -> pd.DataFrame:
    """Löscht eine Aufgabe anhand ihrer Nummer aus der CSV."""
    out = normalize_aufgaben_df(df)
    out = out.loc[out["nr"].str.lower() != str(nr).strip().lower()].reset_index(drop=True)
    save_aufgaben_df(out)
    return out


def _import_uploaded_csv(raw_bytes: bytes, replace: bool = False) -> Tuple[int, int]:
    """Importiert eine hochgeladene CSV und liefert (importiert, gesamt)."""
    imported = pd.read_csv(io.BytesIO(raw_bytes), sep=";", dtype=str, encoding="utf-8-sig")
    cols_lower = {str(c).strip().lower() for c in imported.columns}
    if "aufgabe" not in cols_lower and "nr" not in cols_lower:
        raise ValueError(
            "CSV benötigt mindestens die Spalte 'aufgabe' oder 'nr' (Semikolon-getrennt, UTF-8)."
        )
    imported_norm = normalize_aufgaben_df(imported)
    if imported_norm.empty:
        raise ValueError("Die hochgeladene CSV enthält keine verwertbaren Zeilen.")

    if replace:
        save_aufgaben_df(imported_norm)
        return len(imported_norm), len(imported_norm)

    current = load_aufgaben_df()
    by_nr: Dict[str, Dict[str, str]] = {}
    for _, r in current.iterrows():
        key = str(r["nr"]).strip()
        if key:
            by_nr[key.lower()] = {c: str(r.get(c, "")) for c in AUFGABEN_COLUMNS}

    touched = 0
    for _, r in imported_norm.iterrows():
        key = str(r["nr"]).strip()
        if not key:
            temp_df = pd.DataFrame(list(by_nr.values())) if by_nr else empty_aufgaben_df()
            key = next_aufgabe_nr(temp_df)
        rec = {c: str(r.get(c, "")) for c in AUFGABEN_COLUMNS}
        rec["nr"] = key
        if not rec.get("aktualisiert_am"):
            rec["aktualisiert_am"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        by_nr[key.lower()] = rec
        touched += 1

    merged = pd.DataFrame(list(by_nr.values()), columns=AUFGABEN_COLUMNS)
    save_aufgaben_df(merged)
    return touched, len(merged)


def build_aufgaben_template_csv() -> bytes:
    """Erstellt eine CSV-Vorlage inkl. Spaltenköpfen und Beispielzeile."""
    example = {
        "nr": "1",
        "bereich": "IT & Geräte",
        "unterbereich": "Bestandsaufnahme",
        "aufgabe": "Beispielaufgabe",
        "zeithorizont": "Kurzfristig",
        "status": "Offen",
        "prioritaet": "Mittel",
        "quelle": "Neu (Intranet)",
        "details": "Beispielbeschreibung – bitte ersetzen oder löschen",
        "aktualisiert_am": "",
    }
    df = pd.DataFrame([example], columns=AUFGABEN_COLUMNS)
    return df.to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig")


def render_aufgaben_sidebar() -> pd.DataFrame:
    """Seitenleisten-Steuerung für die Aufgabenliste (Import, Vorlage, Neu laden)."""
    st.sidebar.markdown("---")
    st.sidebar.markdown("**Aufgaben-CSV verwalten**")

    uploaded = st.sidebar.file_uploader(
        "Aufgaben-CSV importieren",
        type=["csv"],
        key="aufgaben_csv_upload",
        help="Semikolon-getrennte UTF-8-CSV. Bestehende Nummern werden aktualisiert, neue ergänzt.",
    )
    replace_mode = st.sidebar.checkbox("Bestehende Aufgaben ersetzen", value=False, key="aufg_replace_mode")
    if uploaded is not None:
        raw = uploaded.getvalue()
        digest = hashlib.sha256(raw).hexdigest() + ("_rep" if replace_mode else "_mrg")
        if st.session_state.get("last_aufgaben_csv_hash") != digest:
            try:
                touched, total = _import_uploaded_csv(raw, replace=replace_mode)
                st.session_state["last_aufgaben_csv_hash"] = digest
                st.sidebar.success(f"{touched} Zeile(n) importiert (Gesamt: {total}).")
            except Exception as exc:
                st.sidebar.error(f"Import fehlgeschlagen: {exc}")

    if AUFGABEN_CSV.exists():
        mtime = AUFGABEN_CSV.stat().st_mtime
        ts = datetime.fromtimestamp(mtime).strftime("%d.%m.%Y %H:%M")
        st.sidebar.caption(f"Aktiv: `data/{AUFGABEN_CSV.name}` (Stand: {ts})")
    else:
        st.sidebar.caption("Noch keine `data/aufgaben_data.csv` gespeichert.")

    st.sidebar.download_button(
        "Vorlage-CSV herunterladen",
        data=build_aufgaben_template_csv(),
        file_name="aufgaben_vorlage.csv",
        mime="text/csv",
        width="stretch",
    )

    if st.sidebar.button("Neu laden", key="aufg_reload_btn", width="stretch"):
        st.cache_data.clear()
        st.rerun()

    return load_aufgaben_df()
