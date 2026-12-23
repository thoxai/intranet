"""PostgreSQL-Schema, CSV-Migration, DB-Sync & Tabellen-Export (CSV/XLSX)."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from src.config import DATA_DIR
from src.db import get_connection

INVENTAR_CSV = DATA_DIR / "inventar_data.csv"
AUFGABEN_CSV = DATA_DIR / "aufgaben_data.csv"
DOMAINS_CSV = DATA_DIR / "domains_data.csv"

INVENTAR_DB_COLUMNS: List[str] = [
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
    "besitzer",
    "vorbesitzer",
    "uebergabe_datum",
    "besitzer_historie",
    "kaufdatum",
    "kaufpreis",
    "lieferant",
    "rechnungsnr",
    "garantie_bis",
    "hostname",
    "mac_adresse",
    "betriebssystem",
    "ram_speicher",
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
    "ip_adresse",
    "anschluss_art",
    "toner_modell",
    "zaehlerstand",
    "wartungsvertrag",
    "notizen",
    "aktualisiert_am",
]

AUFGABEN_DB_COLUMNS: List[str] = [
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

TABLE_META: Dict[str, Dict[str, str]] = {
    "inventar": {
        "label": "Inventar (Hardware, Software & Verträge)",
        "sheet": "Inventar",
        "csv": "inventar_data.csv",
    },
    "aufgaben": {
        "label": "Aufgabenliste",
        "sheet": "Aufgaben",
        "csv": "aufgaben_data.csv",
    },
    "domains": {
        "label": "Domains",
        "sheet": "Domains",
        "csv": "domains_data.csv",
    },
}

TABLE_NAMES: List[str] = list(TABLE_META.keys())


def _create_table_sql(table: str, pk: str, columns: List[str]) -> str:
    col_defs = []
    for c in columns:
        if c == pk:
            col_defs.append(f'"{c}" TEXT PRIMARY KEY')
        else:
            col_defs.append(f'"{c}" TEXT NOT NULL DEFAULT \'\'')
    return f'CREATE TABLE IF NOT EXISTS "{table}" (\n  ' + ",\n  ".join(col_defs) + "\n);"


def ensure_schema(connect_timeout: int = 5) -> None:
    """Legt alle benötigten PostgreSQL-Tabellen idempotent an."""
    inventar_sql = _create_table_sql("inventar", "geraete_id", INVENTAR_DB_COLUMNS)
    aufgaben_sql = _create_table_sql("aufgaben", "nr", AUFGABEN_DB_COLUMNS)
    domains_sql = """
        CREATE TABLE IF NOT EXISTS "domains" (
            id BIGSERIAL PRIMARY KEY,
            domain TEXT NOT NULL DEFAULT '',
            row_data JSONB NOT NULL DEFAULT '{}'::jsonb
        );
    """
    chunks_sql = """
        CREATE TABLE IF NOT EXISTS "dokument_chunks" (
            id BIGSERIAL PRIMARY KEY,
            doc_id TEXT NOT NULL,
            titel TEXT NOT NULL DEFAULT '',
            kategorie TEXT NOT NULL DEFAULT '',
            chunk_index INT NOT NULL DEFAULT 0,
            chunk_text TEXT NOT NULL DEFAULT '',
            embedding JSONB NOT NULL DEFAULT '[]'::jsonb,
            aktualisiert_am TEXT NOT NULL DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_dokument_chunks_doc_id ON "dokument_chunks" (doc_id);
    """
    with get_connection(connect_timeout=connect_timeout) as conn:
        with conn.cursor() as cur:
            cur.execute(inventar_sql)
            cur.execute(aufgaben_sql)
            cur.execute(domains_sql)
            cur.execute(chunks_sql)
        conn.commit()


def _clean_cell(val: Any) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    return str(val).replace("\xa0", " ").strip()


def _read_csv_safe(path: Any) -> Optional[pd.DataFrame]:
    if not path.exists():
        return None
    df = pd.read_csv(path, sep=";", dtype=str, encoding="utf-8-sig")
    df = df.fillna("")
    df.columns = [str(c).strip() for c in df.columns]
    for c in df.columns:
        df[c] = df[c].astype(str).str.replace("\xa0", " ", regex=False).str.strip()
    return df


# --- Inventar CRUD ---

def db_load_inventar() -> pd.DataFrame:
    ensure_schema()
    cols_sql = ", ".join(f'"{c}"' for c in INVENTAR_DB_COLUMNS)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f'SELECT {cols_sql} FROM "inventar" ORDER BY "kategorie", "geraete_id";')
            rows = cur.fetchall()
    return pd.DataFrame(rows, columns=INVENTAR_DB_COLUMNS, dtype=str).fillna("")


def db_replace_inventar(df: pd.DataFrame) -> None:
    """Ersetzt den Inhalt der Tabelle `inventar` atomar in einer Transaktion."""
    ensure_schema()
    cols_sql = ", ".join(f'"{c}"' for c in INVENTAR_DB_COLUMNS)
    placeholders = ", ".join(["%s"] * len(INVENTAR_DB_COLUMNS))
    records: List[Tuple[str, ...]] = []
    seen = set()
    for _, r in df.iterrows():
        gid = _clean_cell(r.get("geraete_id", ""))
        if not gid or gid.lower() in seen:
            continue
        seen.add(gid.lower())
        records.append(tuple(_clean_cell(r.get(c, "")) for c in INVENTAR_DB_COLUMNS))

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM "inventar";')
            if records:
                cur.executemany(
                    f'INSERT INTO "inventar" ({cols_sql}) VALUES ({placeholders});',
                    records,
                )
        conn.commit()


def db_upsert_inventar_rows(df: pd.DataFrame, overwrite: bool = False) -> int:
    ensure_schema()
    cols_sql = ", ".join(f'"{c}"' for c in INVENTAR_DB_COLUMNS)
    placeholders = ", ".join(["%s"] * len(INVENTAR_DB_COLUMNS))
    if overwrite:
        update_cols = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in INVENTAR_DB_COLUMNS if c != "geraete_id")
        conflict = f'ON CONFLICT ("geraete_id") DO UPDATE SET {update_cols}'
    else:
        conflict = 'ON CONFLICT ("geraete_id") DO NOTHING'

    records: List[Tuple[str, ...]] = []
    seen = set()
    for _, r in df.iterrows():
        gid = _clean_cell(r.get("geraete_id", ""))
        if not gid or gid.lower() in seen:
            continue
        seen.add(gid.lower())
        records.append(tuple(_clean_cell(r.get(c, "")) for c in INVENTAR_DB_COLUMNS))

    if not records:
        return 0
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                f'INSERT INTO "inventar" ({cols_sql}) VALUES ({placeholders}) {conflict};',
                records,
            )
            inserted = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
        conn.commit()
    return inserted


# --- Aufgaben CRUD ---

def db_load_aufgaben() -> pd.DataFrame:
    ensure_schema()
    cols_sql = ", ".join(f'"{c}"' for c in AUFGABEN_DB_COLUMNS)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f'SELECT {cols_sql} FROM "aufgaben";')
            rows = cur.fetchall()
    return pd.DataFrame(rows, columns=AUFGABEN_DB_COLUMNS, dtype=str).fillna("")


def db_replace_aufgaben(df: pd.DataFrame) -> None:
    """Ersetzt den Inhalt der Tabelle `aufgaben` atomar in einer Transaktion."""
    ensure_schema()
    cols_sql = ", ".join(f'"{c}"' for c in AUFGABEN_DB_COLUMNS)
    placeholders = ", ".join(["%s"] * len(AUFGABEN_DB_COLUMNS))
    records: List[Tuple[str, ...]] = []
    seen = set()
    for _, r in df.iterrows():
        nr = _clean_cell(r.get("nr", ""))
        if not nr or nr.lower() in seen:
            continue
        seen.add(nr.lower())
        records.append(tuple(_clean_cell(r.get(c, "")) for c in AUFGABEN_DB_COLUMNS))

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM "aufgaben";')
            if records:
                cur.executemany(
                    f'INSERT INTO "aufgaben" ({cols_sql}) VALUES ({placeholders});',
                    records,
                )
        conn.commit()


def db_upsert_aufgaben_rows(df: pd.DataFrame, overwrite: bool = False) -> int:
    ensure_schema()
    cols_sql = ", ".join(f'"{c}"' for c in AUFGABEN_DB_COLUMNS)
    placeholders = ", ".join(["%s"] * len(AUFGABEN_DB_COLUMNS))
    if overwrite:
        update_cols = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in AUFGABEN_DB_COLUMNS if c != "nr")
        conflict = f'ON CONFLICT ("nr") DO UPDATE SET {update_cols}'
    else:
        conflict = 'ON CONFLICT ("nr") DO NOTHING'

    records: List[Tuple[str, ...]] = []
    seen = set()
    for _, r in df.iterrows():
        nr = _clean_cell(r.get("nr", ""))
        if not nr or nr.lower() in seen:
            continue
        seen.add(nr.lower())
        records.append(tuple(_clean_cell(r.get(c, "")) for c in AUFGABEN_DB_COLUMNS))

    if not records:
        return 0
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                f'INSERT INTO "aufgaben" ({cols_sql}) VALUES ({placeholders}) {conflict};',
                records,
            )
            inserted = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
        conn.commit()
    return inserted


# --- Domains CRUD ---

def db_load_domains() -> pd.DataFrame:
    ensure_schema()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT row_data FROM "domains" ORDER BY id;')
            rows = cur.fetchall()
    if not rows:
        return pd.DataFrame()
    dicts = [r[0] if isinstance(r[0], dict) else json.loads(r[0]) for r in rows]
    df = pd.DataFrame(dicts).fillna("")
    for c in df.columns:
        df[c] = df[c].astype(str).str.replace("\xa0", " ", regex=False).str.strip()
    return df


def db_replace_domains(df: pd.DataFrame) -> None:
    """Ersetzt den Inhalt der Tabelle `domains` atomar in einer Transaktion."""
    ensure_schema()
    records: List[Tuple[str, str]] = []
    for _, r in df.iterrows():
        row_dict = {str(c): _clean_cell(r.get(c, "")) for c in df.columns if not str(c).startswith("_")}
        dom = row_dict.get("domain", "")
        records.append((dom, json.dumps(row_dict, ensure_ascii=False)))

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM "domains";')
            if records:
                cur.executemany(
                    'INSERT INTO "domains" (domain, row_data) VALUES (%s, %s::jsonb);',
                    records,
                )
        conn.commit()


# --- Dokumente-RAG CRUD ---

def db_replace_document_chunks(doc_id: str, rows: List[Dict[str, Any]]) -> None:
    """Ersetzt alle Chunks & Embeddings eines Dokuments atomar in PostgreSQL."""
    ensure_schema()
    records: List[Tuple[str, str, str, int, str, str, str]] = [
        (
            str(r.get("doc_id", doc_id)),
            str(r.get("titel", "")),
            str(r.get("kategorie", "")),
            int(r.get("chunk_index", 0)),
            str(r.get("chunk_text", "")),
            json.dumps(r.get("embedding", [])),
            str(r.get("aktualisiert_am", "")),
        )
        for r in rows
    ]
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM "dokument_chunks" WHERE doc_id = %s;', (doc_id,))
            if records:
                cur.executemany(
                    'INSERT INTO "dokument_chunks" '
                    '(doc_id, titel, kategorie, chunk_index, chunk_text, embedding, aktualisiert_am) '
                    'VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s);',
                    records,
                )
        conn.commit()


def db_delete_document_chunks(doc_id: str) -> None:
    ensure_schema()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('DELETE FROM "dokument_chunks" WHERE doc_id = %s;', (doc_id,))
        conn.commit()


def db_load_all_document_chunks() -> List[Dict[str, Any]]:
    ensure_schema()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                'SELECT doc_id, titel, kategorie, chunk_index, chunk_text, embedding, aktualisiert_am '
                'FROM "dokument_chunks" ORDER BY doc_id, chunk_index;'
            )
            rows = cur.fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        emb = r[5] if isinstance(r[5], list) else json.loads(r[5] or "[]")
        out.append(
            {
                "doc_id": r[0],
                "titel": r[1],
                "kategorie": r[2],
                "chunk_index": int(r[3]),
                "chunk_text": r[4],
                "embedding": emb,
                "aktualisiert_am": r[6],
            }
        )
    return out


def db_get_rag_stats() -> Dict[str, int]:
    ensure_schema()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT COUNT(DISTINCT doc_id), COUNT(*) FROM "dokument_chunks";')
            row = cur.fetchone()
    if not row:
        return {"docs": 0, "chunks": 0}
    return {"docs": int(row[0] or 0), "chunks": int(row[1] or 0)}


# --- Statistik, Migration & Backup-Sync ---

def get_table_counts() -> Dict[str, int]:
    ensure_schema()
    counts: Dict[str, int] = {}
    with get_connection() as conn:
        with conn.cursor() as cur:
            for tbl in TABLE_NAMES:
                cur.execute(f'SELECT COUNT(*) FROM "{tbl}";')
                row = cur.fetchone()
                counts[tbl] = int(row[0]) if row else 0
    return counts


def read_table_df(table_name: str) -> pd.DataFrame:
    if table_name == "inventar":
        return db_load_inventar()
    if table_name == "aufgaben":
        return db_load_aufgaben()
    if table_name == "domains":
        return db_load_domains()
    raise ValueError(f"Unbekannte Tabelle: {table_name}")


def migrate_csvs_to_db(overwrite: bool = False) -> Dict[str, Any]:
    """Legt Tabellen an und migriert alle vorhandenen CSV-Backups aus ./data/ nach PostgreSQL."""
    ensure_schema()
    counts_before = get_table_counts()
    result: Dict[str, Any] = {}

    inv_df = _read_csv_safe(INVENTAR_CSV)
    if inv_df is not None and not inv_df.empty:
        db_upsert_inventar_rows(inv_df, overwrite=overwrite)
        result["inventar"] = {"csv_rows": len(inv_df), "status": "migriert"}
    else:
        result["inventar"] = {"csv_rows": 0, "status": "keine CSV gefunden"}

    aufg_df = _read_csv_safe(AUFGABEN_CSV)
    if aufg_df is not None and not aufg_df.empty:
        db_upsert_aufgaben_rows(aufg_df, overwrite=overwrite)
        result["aufgaben"] = {"csv_rows": len(aufg_df), "status": "migriert"}
    else:
        result["aufgaben"] = {"csv_rows": 0, "status": "keine CSV gefunden"}

    dom_df = _read_csv_safe(DOMAINS_CSV)
    if dom_df is not None and not dom_df.empty:
        if overwrite or counts_before.get("domains", 0) == 0:
            db_replace_domains(dom_df)
            result["domains"] = {"csv_rows": len(dom_df), "status": "migriert"}
        else:
            result["domains"] = {"csv_rows": len(dom_df), "status": "übersprungen (DB nicht leer)"}
    else:
        result["domains"] = {"csv_rows": 0, "status": "keine CSV gefunden"}

    result["counts"] = get_table_counts()
    return result


def sync_db_to_csv_backups() -> Dict[str, int]:
    """Schreibt den aktuellen Stand aller PostgreSQL-Tabellen als Backup-CSVs nach ./data/."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    written: Dict[str, int] = {}

    inv_df = db_load_inventar()
    tmp = INVENTAR_CSV.with_suffix(".csv.tmp")
    inv_df.to_csv(tmp, sep=";", index=False, encoding="utf-8-sig")
    tmp.replace(INVENTAR_CSV)
    written["inventar"] = len(inv_df)

    aufg_df = db_load_aufgaben()
    if not aufg_df.empty or AUFGABEN_CSV.exists():
        tmp = AUFGABEN_CSV.with_suffix(".csv.tmp")
        aufg_df.to_csv(tmp, sep=";", index=False, encoding="utf-8-sig")
        tmp.replace(AUFGABEN_CSV)
    written["aufgaben"] = len(aufg_df)

    dom_df = db_load_domains()
    if not dom_df.empty or DOMAINS_CSV.exists():
        tmp = DOMAINS_CSV.with_suffix(".csv.tmp")
        dom_df.to_csv(tmp, sep=";", index=False, encoding="utf-8-sig")
        tmp.replace(DOMAINS_CSV)
    written["domains"] = len(dom_df)

    return written


# --- Export-Helfer (CSV / ZIP / XLSX) ---

def df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig")


def tables_to_csv_zip_bytes(tables: Dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for tbl, df in tables.items():
            filename = TABLE_META.get(tbl, {}).get("csv", f"{tbl}.csv")
            zf.writestr(filename, df_to_csv_bytes(df))
    return buf.getvalue()


def tables_to_xlsx_bytes(tables: Dict[str, pd.DataFrame]) -> bytes:
    from openpyxl.utils import get_column_letter

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for tbl, df in tables.items():
            sheet = TABLE_META.get(tbl, {}).get("sheet", tbl)[:31]
            safe_df = df if not df.empty else pd.DataFrame(columns=df.columns)
            safe_df.to_excel(writer, index=False, sheet_name=sheet)
            ws = writer.sheets[sheet]
            ws.freeze_panes = "A2"
            if ws.dimensions:
                ws.auto_filter.ref = ws.dimensions
            for idx, col_name in enumerate(safe_df.columns, start=1):
                max_len = len(str(col_name))
                for val in safe_df[col_name].head(200):
                    line_max = max((len(p) for p in str(val).splitlines()), default=0)
                    if line_max > max_len:
                        max_len = line_max
                ws.column_dimensions[get_column_letter(idx)].width = min(max_len + 3, 45)
    return buf.getvalue()


if __name__ == "__main__":
    print(json.dumps(migrate_csvs_to_db(overwrite=False), indent=2, ensure_ascii=False))
