"""
intranet – Startseite des lokalen Streamlit-Dashboards (http://127.0.0.1:8000/intranet).
Weitere Unterseiten einfach im Ordner ./pages/ anlegen (z. B. 3_NeueSeite.py).
"""

import streamlit as st

from src.config import FAVICON_PATH
from src.data_loader import load_domain_context, show_no_data_hint
from src.theme import apply_theme, render_header


def main() -> None:
    st.set_page_config(page_title="EVENTUS Intranet – Startseite", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    df, ip_map = load_domain_context()

    pills = None
    if df is not None:
        total = len(df)
        intern = int((df["typ"] == "Intern").sum())
        extern = int((df["typ"] == "Extern").sum())
        reg = int((df["registrierung"] == "REGISTRIERT").sum())
        err = int((df["erreichbarkeit"].str.contains("FEHLER", na=False) | (df["registrierung"] == "DNS-SERVERFEHLER")).sum())
        pills = [
            ("Gesamt", total),
            ("Intern", intern),
            ("Extern", extern),
            ("NS aktiv", reg),
            ("Fehler", err),
        ]

    render_header(
        "Domainübersicht 2026",
        "Lokales Intranet-Dashboard – wähle eine Unterseite in der Navigation oder unten aus",
        pills=pills,
    )

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>📋 Domainübersicht</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Filterbare Tabelle mit Register, Ampel-CMS-Status und Wappalyzer-Detailansicht pro Domain.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/1_Domainuebersicht.py", label="Domainübersicht öffnen", icon="📋")
    with c2:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>📊 Statistik &amp; Übersicht</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Hosting-Anbieter, CMS-Verteilung, Versions-Warnungen und Server-IP-Cluster.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/2_Statistik.py", label="Statistik öffnen", icon="📊")
    with c3:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>💻 IT-Inventarliste</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Notebooks, Smartphones, Handyverträge, Drucker &amp; Hardware inkl. Seriennummer, Besitzer &amp; Vorbesitzer.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/3_Inventarliste.py", label="Inventarliste öffnen", icon="💻")
    with c4:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>📁 Dokumente</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Datei-Ablage nach Kategorien (PDF, MD, DOCX, XLSX, PPTX, ZIP) mit Upload &amp; Download.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/4_Dokumente.py", label="Dokumente öffnen", icon="📁")
    with c5:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>✅ Aufgabenliste</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Aufgaben filtern, anlegen, bearbeiten &amp; löschen inkl. Detailansicht per Klick auf den Namen.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/5_Aufgabenliste.py", label="Aufgabenliste öffnen", icon="✅")

    if df is None:
        st.write("")
        show_no_data_hint()
        return

    st.write("")
    k1, k2, k3 = st.columns(3)
    k1.metric("Eindeutige Domains", df["domain"].str.lower().nunique())
    k2.metric("Versions-Warnungen", int(df["_worst"].isin(["warn", "err"]).sum()))
    k3.metric("IP-Cache Einträge", len(ip_map))


if __name__ == "__main__":
    main()
