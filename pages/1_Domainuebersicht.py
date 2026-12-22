"""Unterseite 1: Interaktive Domainübersicht im Design der HTML-Vorlage."""

import pandas as pd
import streamlit as st

from src.config import FAVICON_PATH
from src.data_loader import XLSX_MIME, df_to_xlsx_bytes, load_domain_context, show_no_data_hint
from src.theme import apply_theme, render_domain_table, render_header


def main() -> None:
    st.set_page_config(page_title="Domainübersicht – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    df, _ = load_domain_context()
    if df is None:
        render_header("Domainübersicht 2026", "Interaktive Filteransicht – noch keine CSV-Daten geladen")
        show_no_data_hint()
        return

    header_slot = st.container()

    with st.expander("Filter", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        q = c1.text_input("Suche", placeholder="Domain, Firma, CMS ...")
        sel_typ = c2.selectbox("Typ (Intern / Extern)", ["Alle"] + sorted([v for v in df["typ"].unique() if v]))
        sel_status = c3.selectbox("Status", ["Alle"] + sorted([v for v in df["status"].unique() if v]))
        sel_reg = c4.selectbox("Register", ["Alle"] + sorted([v for v in df["registrierung"].unique() if v]))

        c5, c6, c7, c8 = st.columns(4)
        sel_firma = c5.selectbox("Firma", ["Alle"] + sorted([v for v in df["firma"].unique() if v]))
        sel_hoster = c6.selectbox("Hoster", ["Alle"] + sorted([v for v in df["hoster"].unique() if v]))
        sel_admin = c7.selectbox("Admin Name", ["Alle"] + sorted([v for v in df["admin"].unique() if v]))
        only_warn = c8.checkbox("Nur Warnungen / EOL", value=False)

    mask = pd.Series(True, index=df.index)
    if sel_typ != "Alle":
        mask &= df["typ"] == sel_typ
    if sel_status != "Alle":
        mask &= df["status"] == sel_status
    if sel_reg != "Alle":
        mask &= df["registrierung"] == sel_reg
    if sel_firma != "Alle":
        mask &= df["firma"] == sel_firma
    if sel_hoster != "Alle":
        mask &= df["hoster"] == sel_hoster
    if sel_admin != "Alle":
        mask &= df["admin"] == sel_admin
    if only_warn:
        mask &= df["_worst"].isin(["warn", "err"])
    if q.strip():
        needle = q.strip().lower()
        hay = (
            df["firma"]
            + " "
            + df["domain"]
            + " "
            + df["hauptdomain"]
            + " "
            + df["cms"]
            + " "
            + df["hoster"]
            + " "
            + df["admin"]
        ).str.lower()
        mask &= hay.str.contains(needle, regex=False)

    filtered = df[mask].copy()

    # Header-Banner mit live gefilterten Stat-Pills OBEN über dem Filter-Kasten
    pills = [
        ("Angezeigt", len(filtered)),
        ("Intern", int((filtered["typ"] == "Intern").sum())),
        ("Extern", int((filtered["typ"] == "Extern").sum())),
        ("NS aktiv", int((filtered["registrierung"] == "REGISTRIERT").sum())),
        ("Fehler", int((filtered["erreichbarkeit"].str.contains("FEHLER", na=False) | (filtered["registrierung"] == "DNS-SERVERFEHLER")).sum())),
    ]
    with header_slot:
        render_header(
            "Domainübersicht 2026",
            "Interaktive Filteransicht – Klick auf ein CMS öffnet die Technologie-Detailansicht",
            pills=pills,
        )

    # Gestylte HTML-Tabelle exakt im Vorlagen-Design (Klick auf CMS öffnet Modal-Popup)
    render_domain_table(filtered)

    export_cols = [c for c in df.columns if not c.startswith("_")]
    xlsx_bytes = df_to_xlsx_bytes(filtered[export_cols], sheet_name="Domains")
    st.download_button(
        label="Gefilterte Liste als XLSX exportieren",
        data=xlsx_bytes,
        file_name="domains_export.xlsx",
        mime=XLSX_MIME,
    )


if __name__ == "__main__":
    main()
