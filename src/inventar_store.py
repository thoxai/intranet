"""Datenmodell, Persistenz (CSV) und Hilfsfunktionen für die IT-Inventarliste."""

from __future__ import annotations

import hashlib
import io
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from src.config import DATA_DIR

INVENTAR_CSV = DATA_DIR / "inventar_data.csv"

KATEGORIEN: List[str] = [
    "Notebook",
    "Smartphone",
    "Handyvertrag",
    "Drucker",
    "Sonstige Hardware",
    "Software",
]

KATEGORIE_PREFIX: Dict[str, str] = {
    "Notebook": "NB",
    "Smartphone": "SP",
    "Handyvertrag": "HV",
    "Drucker": "DR",
    "Sonstige Hardware": "HW",
    "Software": "SW",
}

STATUS_OPTIONEN: List[str] = [
    "Im Einsatz",
    "Lager / Frei",
    "In Reparatur",
    "Defekt",
    "Ausgemustert",
    "Gekündigt",
]

ANSCHLUSS_OPTIONEN: List[str] = [
    "",
    "Netzwerk (LAN)",
    "WLAN",
    "USB",
    "Netzwerk (LAN) / WLAN",
]

INVENTAR_COLUMNS: List[str] = [
    # Stammdaten (alle Kategorien)
    "geraete_id",
    "kategorie",
    "status",
    "bezeichnung",
    "hersteller",
    "modell",
    "seriennummer",
    "firma",
    "abteilung",
    "standort",
    # Besitz & Übergabe
    "besitzer",
    "vorbesitzer",
    "uebergabe_datum",
    "besitzer_historie",
    # Kauf / Vertrag / Garantie
    "kaufdatum",
    "kaufpreis",
    "lieferant",
    "rechnungsnr",
    "garantie_bis",
    # Technik: Notebook / Sonstige Hardware
    "hostname",
    "mac_adresse",
    "betriebssystem",
    "ram_speicher",
    # Technik: Smartphone & Handyvertrag
    "imei",
    "rufnummer",
    "vertrags_id",
    "anbieter",
    "tarif",
    "sim_karten_nr",
    "datenvolumen",
    "monatspreis",
    "vertragsende",
    "kuendigungsfrist",
    "geraet_verknuepft",
    # Technik: Drucker
    "ip_adresse",
    "anschluss_art",
    "toner_modell",
    "zaehlerstand",
    "wartungsvertrag",
    # Allgemein
    "notizen",
    "aktualisiert_am",
]

# Empfohlene Pflicht-/Wichtigkeitsfelder für die Vollständigkeitsprüfung
COMMON_REQUIRED: List[Tuple[str, str]] = [
    ("geraete_id", "Seriennummer"),
    ("kategorie", "Kategorie"),
    ("status", "Status"),
    ("hersteller", "Hersteller"),
    ("modell", "Modell"),
    ("besitzer", "Besitzer"),
    ("standort", "Standort"),
]

CATEGORY_REQUIRED: Dict[str, List[Tuple[str, str]]] = {
    "Notebook": [
        ("seriennummer", "ID"),
        ("kaufdatum", "Kaufdatum"),
        ("garantie_bis", "Garantie bis"),
        ("hostname", "Hostname"),
    ],
    "Smartphone": [
        ("seriennummer", "ID"),
        ("imei", "IMEI"),
        ("kaufdatum", "Kaufdatum"),
        ("garantie_bis", "Garantie bis"),
    ],
    "Handyvertrag": [
        ("rufnummer", "Rufnummer"),
        ("anbieter", "Anbieter"),
        ("tarif", "Tarif"),
        ("monatspreis", "Monatspreis"),
        ("vertragsende", "Vertragsende"),
        ("kuendigungsfrist", "Kündigungsfrist"),
    ],
    "Drucker": [
        ("seriennummer", "ID"),
        ("ip_adresse", "IP-Adresse"),
        ("toner_modell", "Toner-Modell"),
    ],
    "Sonstige Hardware": [
        ("seriennummer", "ID"),
        ("kaufdatum", "Kaufdatum"),
    ],
}

COLUMN_LABELS: Dict[str, str] = {
    "geraete_id": "Seriennummer",
    "kategorie": "Kategorie",
    "status": "Status",
    "bezeichnung": "Bezeichnung / Alias",
    "hersteller": "Hersteller",
    "modell": "Modell",
    "seriennummer": "ID",
    "firma": "Firma",
    "abteilung": "Abteilung",
    "standort": "Standort / Raum",
    "besitzer": "Aktueller Besitzer",
    "vorbesitzer": "Vorbesitzer",
    "uebergabe_datum": "Übergabedatum",
    "besitzer_historie": "Besitzer-Historie",
    "kaufdatum": "Kauf- / Vertragsbeginn",
    "kaufpreis": "Kaufpreis (EUR)",
    "lieferant": "Lieferant / Händler",
    "rechnungsnr": "Rechnungs- / Kunden-Nr.",
    "garantie_bis": "Garantie bis",
    "hostname": "Hostname",
    "mac_adresse": "MAC-Adresse",
    "betriebssystem": "Betriebssystem",
    "ram_speicher": "RAM / Speicher",
    "imei": "IMEI",
    "rufnummer": "Rufnummer",
    "vertrags_id": "Verknüpfter Vertrag (ID)",
    "anbieter": "Mobilfunkanbieter",
    "tarif": "Tarifname",
    "sim_karten_nr": "SIM-Karten-Nr. (ICCID)",
    "datenvolumen": "Datenvolumen",
    "monatspreis": "Monatspreis (EUR)",
    "vertragsende": "Vertragsende",
    "kuendigungsfrist": "Kündigungsfrist",
    "geraet_verknuepft": "Verknüpftes Gerät (ID)",
    "ip_adresse": "IP-Adresse",
    "anschluss_art": "Anschlussart",
    "toner_modell": "Toner- / Tintenmodell",
    "zaehlerstand": "Zählerstand (Seiten)",
    "wartungsvertrag": "Wartungsvertrag",
    "notizen": "Notizen",
    "aktualisiert_am": "Zuletzt aktualisiert",
}


def empty_inventar_df() -> pd.DataFrame:
    return pd.DataFrame(columns=INVENTAR_COLUMNS)


def normalize_inventar_df(df: pd.DataFrame) -> pd.DataFrame:
    """Stellt sicher, dass alle erwarteten Spalten existieren und sauber als Strings vorliegen."""
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    for col in INVENTAR_COLUMNS:
        if col not in out.columns:
            out[col] = ""
    extra_cols = [c for c in out.columns if c not in INVENTAR_COLUMNS]
    out = out[INVENTAR_COLUMNS + extra_cols].fillna("")
    for col in out.columns:
        out[col] = out[col].astype(str).str.replace("\xa0", " ", regex=False).str.strip()
    # Entferne komplett leere Zeilen ohne Geräte-ID und Kategorie
    mask_keep = (out["geraete_id"] != "") | (out["kategorie"] != "") | (out["modell"] != "")
    return out.loc[mask_keep].reset_index(drop=True)


def parse_date_safe(raw: Any) -> Optional[date]:
    s = str("" if raw is None else raw).strip()
    if not s or s == "-":
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def format_date_de(raw: Any) -> str:
    d = parse_date_safe(raw)
    if d is None:
        return str("" if raw is None else raw).strip()
    return d.strftime("%d.%m.%Y")


def parse_euro(raw: Any) -> float:
    s = str("" if raw is None else raw).strip()
    if not s:
        return 0.0
    cleaned = re.sub(r"[^0-9,.\-]", "", s)
    if not cleaned:
        return 0.0
    # Deutsches Format: 1.234,56 -> 1234.56
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def format_euro(value: float) -> str:
    return f"{value:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def parse_history(raw: Any) -> List[Dict[str, str]]:
    s = str("" if raw is None else raw).strip()
    if not s:
        return []
    try:
        data = json.loads(s)
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
    except Exception:
        pass
    return []


def append_history(raw_history: str, old_owner: str, new_owner: str, datum_str: str, notiz: str = "") -> str:
    entries = parse_history(raw_history)
    entries.append(
        {
            "datum": datum_str,
            "von": old_owner.strip() or "—",
            "an": new_owner.strip() or "—",
            "notiz": notiz.strip(),
        }
    )
    return json.dumps(entries, ensure_ascii=False)


def next_geraete_id(df: pd.DataFrame, kategorie: str) -> str:
    """Erzeugt die nächste freie eindeutige Geräte-ID (z. B. NB-0001, SP-0001)."""
    prefix = KATEGORIE_PREFIX.get(kategorie, "HW")
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$", re.IGNORECASE)
    max_num = 0
    if df is not None and not df.empty and "geraete_id" in df.columns:
        for val in df["geraete_id"].astype(str):
            m = pattern.match(val.strip())
            if m:
                max_num = max(max_num, int(m.group(1)))
    return f"{prefix}-{max_num + 1:04d}"


def get_missing_fields(row: Any) -> List[str]:
    """Liefert eine Liste fehlender empfohlener Felder (Label) für einen Eintrag."""
    kat = str(row.get("kategorie", "")).strip()
    status = str(row.get("status", "")).strip()
    missing: List[str] = []

    for col, label in COMMON_REQUIRED:
        # Bei Geräten im Lager / Ausgemustert oder Software ist ein fehlender Besitzer normal
        if col == "besitzer" and (
            status in ("Lager / Frei", "Defekt", "Ausgemustert", "Gekündigt") or kat == "Software"
        ):
            continue
        # Bei Handyverträgen sind Hersteller/Modell/Standort optional
        if kat == "Handyvertrag" and col in ("hersteller", "modell", "standort"):
            continue
        if not str(row.get(col, "")).strip():
            missing.append(label)

    if kat == "Software" and not str(row.get("bezeichnung", "")).strip():
        missing.append("Einsatzzweck")

    for col, label in CATEGORY_REQUIRED.get(kat, []):
        if not str(row.get(col, "")).strip():
            missing.append(label)

    return missing


def days_until_expiry(row: Any) -> Optional[int]:
    """Berechnet Tage bis Garantieende (Hardware) oder Vertragsende (Handyvertrag)."""
    kat = str(row.get("kategorie", "")).strip()
    target_raw = row.get("vertragsende", "") if kat == "Handyvertrag" else row.get("garantie_bis", "")
    d = parse_date_safe(target_raw)
    if d is None:
        return None
    return (d - date.today()).days


@st.cache_data(ttl=15)
def _load_inventar_from_db_cached() -> pd.DataFrame:
    from src.db_schema import db_load_inventar, db_upsert_inventar_rows

    df = db_load_inventar()
    if df.empty and INVENTAR_CSV.exists():
        seed_df = pd.read_csv(INVENTAR_CSV, sep=";", dtype=str, encoding="utf-8-sig")
        seed_norm = normalize_inventar_df(seed_df)
        if not seed_norm.empty:
            db_upsert_inventar_rows(seed_norm, overwrite=False)
            df = db_load_inventar()
    return normalize_inventar_df(df)


def _load_inventar_from_csv() -> pd.DataFrame:
    if not INVENTAR_CSV.exists():
        return empty_inventar_df()
    df = pd.read_csv(INVENTAR_CSV, sep=";", dtype=str, encoding="utf-8-sig")
    return normalize_inventar_df(df)


def load_inventar_df() -> pd.DataFrame:
    """Lädt Inventardaten primär aus PostgreSQL (Backup/Fallback: data/inventar_data.csv)."""
    try:
        return _load_inventar_from_db_cached().copy()
    except Exception as db_exc:
        st.warning(f"PostgreSQL nicht erreichbar – lese Backup-CSV (`{db_exc}`).")
        try:
            return _load_inventar_from_csv()
        except Exception as csv_exc:
            st.error(f"Fehler beim Lesen von `data/inventar_data.csv`: {csv_exc}")
            return empty_inventar_df()


def save_inventar_df(df: pd.DataFrame) -> None:
    """Speichert das Inventar in PostgreSQL und aktualisiert zusätzlich das CSV-Backup."""
    from src.db_schema import db_replace_inventar

    norm = normalize_inventar_df(df)
    db_replace_inventar(norm)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = INVENTAR_CSV.with_suffix(".csv.tmp")
    norm.to_csv(tmp_path, sep=";", index=False, encoding="utf-8-sig")
    tmp_path.replace(INVENTAR_CSV)
    st.cache_data.clear()


def _import_uploaded_csv(raw_bytes: bytes, replace: bool = False) -> Tuple[int, int]:
    """Importiert eine hochgeladene CSV und liefert (neu/aktualisiert, gesamt)."""
    imported = pd.read_csv(io.BytesIO(raw_bytes), sep=";", dtype=str, encoding="utf-8-sig")
    cols_lower = {str(c).strip().lower() for c in imported.columns}
    if "geraete_id" not in cols_lower and "kategorie" not in cols_lower:
        raise ValueError(
            "CSV benötigt mindestens die Spalte 'geraete_id' oder 'kategorie' (Semikolon-getrennt, UTF-8)."
        )
    imported_norm = normalize_inventar_df(imported)
    if imported_norm.empty:
        raise ValueError("Die hochgeladene CSV enthält keine verwertbaren Zeilen.")

    if replace:
        save_inventar_df(imported_norm)
        return len(imported_norm), len(imported_norm)

    current = load_inventar_df()
    by_id: Dict[str, Dict[str, str]] = {}
    for _, r in current.iterrows():
        gid = r["geraete_id"].strip()
        if gid:
            by_id[gid.lower()] = {c: str(r.get(c, "")) for c in current.columns}

    touched = 0
    for _, r in imported_norm.iterrows():
        gid = r["geraete_id"].strip()
        if not gid:
            temp_df = pd.DataFrame(list(by_id.values())) if by_id else empty_inventar_df()
            gid = next_geraete_id(temp_df, r.get("kategorie", "Sonstige Hardware"))
        rec = {c: str(r.get(c, "")) for c in INVENTAR_COLUMNS}
        rec["geraete_id"] = gid
        if not rec.get("aktualisiert_am"):
            rec["aktualisiert_am"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        by_id[gid.lower()] = rec
        touched += 1

    merged = pd.DataFrame(list(by_id.values()))
    save_inventar_df(merged)
    return touched, len(merged)


def upsert_inventar_item(
    df: pd.DataFrame,
    record: Dict[str, str],
    original_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, str]:
    """Legt einen Eintrag neu an oder aktualisiert ihn inkl. automatischem Vorbesitzer-Tracking."""
    out = normalize_inventar_df(df)
    gid = record.get("geraete_id", "").strip()
    if not gid:
        raise ValueError("Die Seriennummer darf nicht leer sein.")

    existing_ids_lower = {v.lower(): v for v in out["geraete_id"].astype(str) if v.strip()}
    if original_id is None:
        if gid.lower() in existing_ids_lower:
            raise ValueError(f"Die Seriennummer '{gid}' existiert bereits. Bitte eine eindeutige Nummer wählen.")
    else:
        if gid.lower() != original_id.lower() and gid.lower() in existing_ids_lower:
            raise ValueError(f"Die Seriennummer '{gid}' ist bereits vergeben.")

    clean_rec = {c: str(record.get(c, "")).strip() for c in INVENTAR_COLUMNS}
    clean_rec["geraete_id"] = gid
    clean_rec["aktualisiert_am"] = datetime.now().strftime("%Y-%m-%d %H:%M")

    if original_id is not None:
        matches = out.index[out["geraete_id"].str.lower() == original_id.lower()].tolist()
        if not matches:
            raise ValueError(f"Eintrag '{original_id}' wurde nicht gefunden.")
        idx = matches[0]
        old_owner = str(out.at[idx, "besitzer"]).strip()
        new_owner = clean_rec["besitzer"]
        old_hist = str(out.at[idx, "besitzer_historie"]).strip()
        # Besitzerwechsel automatisch als Vorbesitzer & Historie sichern
        if old_owner and new_owner != old_owner:
            if not clean_rec["vorbesitzer"] or clean_rec["vorbesitzer"] == str(out.at[idx, "vorbesitzer"]).strip():
                clean_rec["vorbesitzer"] = old_owner
            uebergabe = clean_rec["uebergabe_datum"] or date.today().isoformat()
            clean_rec["uebergabe_datum"] = uebergabe
            clean_rec["besitzer_historie"] = append_history(old_hist, old_owner, new_owner, uebergabe, "Bearbeitung")
        elif not clean_rec["besitzer_historie"]:
            clean_rec["besitzer_historie"] = old_hist

        for c in INVENTAR_COLUMNS:
            out.at[idx, c] = clean_rec[c]
    else:
        if clean_rec["besitzer"] and not clean_rec["besitzer_historie"]:
            uebergabe = clean_rec["uebergabe_datum"] or date.today().isoformat()
            clean_rec["uebergabe_datum"] = uebergabe
            clean_rec["besitzer_historie"] = append_history(
                "",
                clean_rec["vorbesitzer"],
                clean_rec["besitzer"],
                uebergabe,
                "Ersterfassung",
            )
        new_row = pd.DataFrame([clean_rec], columns=INVENTAR_COLUMNS)
        out = pd.concat([out, new_row], ignore_index=True)

    save_inventar_df(out)
    return out, gid


def transfer_inventar_owner(
    df: pd.DataFrame,
    geraete_id: str,
    new_owner: str,
    uebergabe_datum: str,
    new_standort: str = "",
    new_status: str = "",
    notiz: str = "",
) -> pd.DataFrame:
    """Führt einen sauberen Besitzerwechsel durch (alter Besitzer -> Vorbesitzer + Historie)."""
    out = normalize_inventar_df(df)
    matches = out.index[out["geraete_id"].str.lower() == geraete_id.strip().lower()].tolist()
    if not matches:
        raise ValueError(f"Seriennummer '{geraete_id}' nicht gefunden.")
    idx = matches[0]
    old_owner = str(out.at[idx, "besitzer"]).strip()
    new_owner_clean = new_owner.strip()

    if old_owner:
        out.at[idx, "vorbesitzer"] = old_owner
    out.at[idx, "besitzer"] = new_owner_clean
    out.at[idx, "uebergabe_datum"] = uebergabe_datum.strip() or date.today().isoformat()
    if new_standort.strip():
        out.at[idx, "standort"] = new_standort.strip()
    if new_status.strip():
        out.at[idx, "status"] = new_status.strip()
    out.at[idx, "besitzer_historie"] = append_history(
        str(out.at[idx, "besitzer_historie"]),
        old_owner,
        new_owner_clean,
        str(out.at[idx, "uebergabe_datum"]),
        notiz.strip() or "Übergabe",
    )
    out.at[idx, "aktualisiert_am"] = datetime.now().strftime("%Y-%m-%d %H:%M")

    save_inventar_df(out)
    return out


def delete_inventar_item(df: pd.DataFrame, geraete_id: str) -> pd.DataFrame:
    out = normalize_inventar_df(df)
    out = out.loc[out["geraete_id"].str.lower() != geraete_id.strip().lower()].reset_index(drop=True)
    save_inventar_df(out)
    return out


def build_template_csv() -> bytes:
    """Erstellt eine CSV-Vorlage inkl. Spaltenköpfen und je einem anonymisierten Beispiel."""
    examples = [
        {
            "geraete_id": "NB-0001",
            "kategorie": "Notebook",
            "status": "Im Einsatz",
            "bezeichnung": "Arbeitslaptop Entwicklung",
            "hersteller": "Lenovo",
            "modell": "ThinkPad T14 Gen 4",
            "seriennummer": "SN-BEISPIEL-001",
            "standort": "Büro EG",
            "besitzer": "Max Mustermann",
            "vorbesitzer": "Erika Musterfrau",
            "uebergabe_datum": "2026-01-15",
            "kaufdatum": "2024-06-01",
            "kaufpreis": "1499,00",
            "garantie_bis": "2027-06-01",
            "hostname": "EVT-NB-001",
            "betriebssystem": "Windows 11 Pro",
            "ram_speicher": "16 GB / 512 GB SSD",
            "notizen": "Beispielzeile – bitte ersetzen oder löschen",
        },
        {
            "geraete_id": "SP-0001",
            "kategorie": "Smartphone",
            "status": "Im Einsatz",
            "bezeichnung": "Diensthandy Vertrieb",
            "hersteller": "Apple",
            "modell": "iPhone 15",
            "seriennummer": "SN-BEISPIEL-002",
            "standort": "Mobil",
            "besitzer": "Max Mustermann",
            "imei": "000000000000000",
            "rufnummer": "+49 170 0000000",
            "vertrags_id": "HV-0001",
            "kaufdatum": "2025-02-01",
            "garantie_bis": "2027-02-01",
            "notizen": "Beispielzeile",
        },
        {
            "geraete_id": "HV-0001",
            "kategorie": "Handyvertrag",
            "status": "Im Einsatz",
            "bezeichnung": "Mobilfunkvertrag Vertrieb",
            "besitzer": "Max Mustermann",
            "rufnummer": "+49 170 0000000",
            "anbieter": "Telekom",
            "tarif": "Business Mobil M",
            "datenvolumen": "40 GB",
            "monatspreis": "39,95",
            "kaufdatum": "2025-02-01",
            "vertragsende": "2027-02-01",
            "kuendigungsfrist": "1 Monat",
            "geraet_verknuepft": "SP-0001",
            "notizen": "Beispielzeile",
        },
        {
            "geraete_id": "DR-0001",
            "kategorie": "Drucker",
            "status": "Im Einsatz",
            "bezeichnung": "Empfangsdrucker EG",
            "hersteller": "HP",
            "modell": "LaserJet Pro M404dn",
            "seriennummer": "SN-BEISPIEL-003",
            "standort": "Empfang EG",
            "besitzer": "Allgemein / Team",
            "ip_adresse": "192.168.1.50",
            "anschluss_art": "Netzwerk (LAN)",
            "toner_modell": "HP 59X",
            "notizen": "Beispielzeile",
        },
    ]
    rows = []
    for ex in examples:
        row = {c: ex.get(c, "") for c in INVENTAR_COLUMNS}
        rows.append(row)
    df = pd.DataFrame(rows, columns=INVENTAR_COLUMNS)
    return df.to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig")


def render_inventar_sidebar() -> pd.DataFrame:
    """Seitenleisten-Steuerung für die Inventarliste (Import, Vorlage, Neu laden, Löschen)."""
    st.sidebar.markdown("---")
    st.sidebar.markdown("**Inventar-CSV verwalten**")

    uploaded = st.sidebar.file_uploader(
        "Inventar-CSV importieren",
        type=["csv"],
        key="inventar_csv_upload",
        help="Semikolon-getrennte UTF-8-CSV. Bestehende Seriennummern werden aktualisiert, neue ergänzt.",
    )
    replace_mode = st.sidebar.checkbox("Bestehendes Inventar ersetzen", value=False, key="inv_replace_mode")
    if uploaded is not None:
        raw = uploaded.getvalue()
        digest = hashlib.sha256(raw).hexdigest() + ("_rep" if replace_mode else "_mrg")
        if st.session_state.get("last_inventar_csv_hash") != digest:
            try:
                touched, total = _import_uploaded_csv(raw, replace=replace_mode)
                st.session_state["last_inventar_csv_hash"] = digest
                st.sidebar.success(f"{touched} Zeile(n) importiert (Gesamt: {total}).")
            except Exception as exc:
                st.sidebar.error(f"Import fehlgeschlagen: {exc}")

    if INVENTAR_CSV.exists():
        mtime = INVENTAR_CSV.stat().st_mtime
        ts = datetime.fromtimestamp(mtime).strftime("%d.%m.%Y %H:%M")
        st.sidebar.caption(f"Aktiv: `data/{INVENTAR_CSV.name}` (Stand: {ts})")
    else:
        st.sidebar.caption("Noch keine `data/inventar_data.csv` gespeichert.")

    st.sidebar.download_button(
        "Vorlage-CSV herunterladen",
        data=build_template_csv(),
        file_name="inventar_vorlage.csv",
        mime="text/csv",
        width="stretch",
    )

    if st.sidebar.button("Neu laden", key="inv_reload_btn", width="stretch"):
        st.cache_data.clear()
        st.rerun()

    return load_inventar_df()
