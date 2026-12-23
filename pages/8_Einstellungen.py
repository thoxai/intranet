"""Unterseite 8: Einstellungen (PostgreSQL-Status, Migration, Backup-Sync & Export CSV/XLSX)."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List

import pandas as pd
import streamlit as st

from src.config import FAVICON_PATH
from src.data_loader import XLSX_MIME
from src.db import check_db_health
from src.db_schema import (
    TABLE_META,
    TABLE_NAMES,
    df_to_csv_bytes,
    get_table_counts,
    migrate_csvs_to_db,
    read_table_df,
    sync_db_to_csv_backups,
    tables_to_csv_zip_bytes,
    tables_to_xlsx_bytes,
)
from src.theme import apply_theme, render_header


def main() -> None:
    st.set_page_config(page_title="Einstellungen – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    render_header(
        "Einstellungen",
        "PostgreSQL-Status, CSV-Migration, Backup-Sync & Export der Datenbank-Tabellen (CSV / XLSX)",
    )

    # 1. Datenbank-Status
    health = check_db_health()
    db_ok = bool(health.get("ok"))

    st.markdown('<div class="tpl-card-section"><h3>🗄️ PostgreSQL-Status</h3></div>', unsafe_allow_html=True)
    if not db_ok:
        st.error(f"PostgreSQL nicht erreichbar: `{health.get('error', 'Unbekannter Fehler')}`")
        st.info("Prüfe die `.env` (`DATABASE_URL`) und ob der Container `thedev-postgres-1` läuft.")
        return

    counts = get_table_counts()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Verbindung", "Aktiv")
    k2.metric("Inventar (DB)", counts.get("inventar", 0))
    k3.metric("Aufgaben (DB)", counts.get("aufgaben", 0))
    k4.metric("Domains (DB)", counts.get("domains", 0))
    if health.get("version"):
        st.caption(f"Server: `{health['version']}`")

    # 2. Export (CSV & XLSX) mit Tabellen-Auswahl oder alle Tabellen
    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>📤 Datenbank exportieren</h3></div>', unsafe_allow_html=True)

    export_all = st.checkbox("Alle Tabellen exportieren", value=True, key="set_export_all")
    if export_all:
        selected_tables: List[str] = list(TABLE_NAMES)
    else:
        selected_tables = st.multiselect(
            "Tabellen auswählen",
            options=TABLE_NAMES,
            default=[TABLE_NAMES[0]],
            format_func=lambda t: f"{TABLE_META[t]['label']} ({counts.get(t, 0)} Zeilen)",
            key="set_export_sel",
        )

    if not selected_tables:
        st.warning("Bitte mindestens eine Tabelle auswählen.")
    else:
        tables_data: Dict[str, pd.DataFrame] = {tbl: read_table_df(tbl) for tbl in selected_tables}
        stamp = datetime.now().strftime("%Y%m%d_%H%M")

        if len(selected_tables) == 1:
            only_tbl = selected_tables[0]
            csv_data = df_to_csv_bytes(tables_data[only_tbl])
            csv_filename = f"{only_tbl}_{stamp}.csv"
            csv_mime = "text/csv"
            xlsx_filename = f"{only_tbl}_{stamp}.xlsx"
        else:
            csv_data = tables_to_csv_zip_bytes(tables_data)
            csv_filename = f"intranet_db_export_{stamp}.zip"
            csv_mime = "application/zip"
            xlsx_filename = f"intranet_db_export_{stamp}.xlsx"

        xlsx_data = tables_to_xlsx_bytes(tables_data)

        b_csv, b_xlsx = st.columns(2)
        with b_csv:
            st.download_button(
                label="⬇️ Als CSV exportieren" if len(selected_tables) == 1 else "⬇️ Als CSV exportieren (ZIP)",
                data=csv_data,
                file_name=csv_filename,
                mime=csv_mime,
                type="primary",
                width="stretch",
                key="btn_export_csv",
            )
        with b_xlsx:
            st.download_button(
                label="⬇️ Als XLSX exportieren",
                data=xlsx_data,
                file_name=xlsx_filename,
                mime=XLSX_MIME,
                type="primary",
                width="stretch",
                key="btn_export_xlsx",
            )

        summary = ", ".join(f"**{TABLE_META[t]['sheet']}** ({len(tables_data[t])})" for t in selected_tables)
        st.caption(f"Ausgewählt: {summary}")

    # 3. Migration & CSV-Backup-Sync
    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>🔄 Migration &amp; Backup-CSVs</h3></div>', unsafe_allow_html=True)
    m1, m2 = st.columns(2)
    with m1:
        if st.button("📥 CSV-Backups nach PostgreSQL migrieren", width="stretch", key="btn_migrate_csv"):
            try:
                res = migrate_csvs_to_db(overwrite=False)
                st.cache_data.clear()
                st.success(
                    f"Migration abgeschlossen – DB-Stand: "
                    f"Inventar **{res['counts']['inventar']}**, "
                    f"Aufgaben **{res['counts']['aufgaben']}**, "
                    f"Domains **{res['counts']['domains']}**."
                )
            except Exception as exc:
                st.error(f"Migration fehlgeschlagen: {exc}")
    with m2:
        if st.button("💾 Backup-CSVs aus PostgreSQL aktualisieren", width="stretch", key="btn_sync_csv"):
            try:
                written = sync_db_to_csv_backups()
                st.success(
                    f"Backup-CSVs in `data/` aktualisiert: "
                    f"Inventar **{written['inventar']}**, "
                    f"Aufgaben **{written['aufgaben']}**, "
                    f"Domains **{written['domains']}**."
                )
            except Exception as exc:
                st.error(f"Backup-Sync fehlgeschlagen: {exc}")


if __name__ == "__main__":
    main()
