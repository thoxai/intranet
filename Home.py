"""
intranet – Startseite des lokalen Streamlit-Dashboards (http://127.0.0.1:8001/intranet).
Weitere Unterseiten einfach im Ordner ./pages/ anlegen (z. B. 3_NeueSeite.py).
"""

import streamlit as st

from src.config import FAVICON_PATH
from src.data_loader import load_domain_context, show_no_data_hint
from src.theme import apply_theme, render_header


def main() -> None:
    st.set_page_config(page_title="EVENTUS Intranet – Startseite", page_icon=str(FAVICON_PATH), layout="wide")

    # Datenbank-Health-Check: http://127.0.0.1:8001/intranet?health=db
    if st.query_params.get("health") == "db":
        from src.db import check_db_health

        st.json(check_db_health())
        return

    apply_theme()

    df, ip_map = load_domain_context()

    domains_cnt = len(df) if df is not None else 0

    try:
        from src.inventar_store import load_inventar_df

        inventar_cnt = len(load_inventar_df())
    except Exception:
        inventar_cnt = 0

    try:
        from src.dokumente_store import load_documents

        dokumente_cnt = len(load_documents())
    except Exception:
        dokumente_cnt = 0

    try:
        from src.aufgaben_store import load_aufgaben_df

        aufgaben_cnt = len(load_aufgaben_df())
    except Exception:
        aufgaben_cnt = 0

    pills = [
        ("Domains", domains_cnt),
        ("Inventar", inventar_cnt),
        ("Dokumente", dokumente_cnt),
        ("Aufgaben", aufgaben_cnt),
    ]

    render_header(
        "EVENTUS Intranet",
        "Lokales Intranet-Dashboard – wähle eine Unterseite in der Navigation oder unten aus",
        pills=pills,
    )

    r1_c1, r1_c2, r1_c3 = st.columns(3)
    with r1_c1:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>📋 Domainübersicht</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Filterbare Tabelle mit Register, Ampel-CMS-Status und Wappalyzer-Detailansicht pro Domain.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/1_Domainuebersicht.py", label="Domainübersicht öffnen", icon="📋")
    with r1_c2:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>📊 Statistik &amp; Übersicht</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Hosting-Anbieter, CMS-Verteilung, Versions-Warnungen und Server-IP-Cluster.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/2_Statistik.py", label="Statistik öffnen", icon="📊")
    with r1_c3:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>📁 Dokumente</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Datei-Ablage nach Kategorien (PDF, MD, DOCX, XLSX, PPTX, ZIP) mit Upload &amp; Download.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/6_Dokumente.py", label="Dokumente öffnen", icon="📁")

    st.write("")
    r2_c1, r2_c2, r2_c3 = st.columns(3)
    with r2_c1:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>💻 Hardware</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Notebooks, Smartphones, Drucker &amp; sonstige Hardware inkl. Seriennummer, Besitzer &amp; Vorbesitzer.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/3_Hardware.py", label="Hardware öffnen", icon="💻")
    with r2_c2:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>🧩 Software</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Programme, Hersteller, Einsatzzweck, Einsatzorte &amp; Lizenzhinweise.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/4_Software.py", label="Software öffnen", icon="🧩")
    with r2_c3:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>📱 Verträge</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Handyverträge, Tarife, Rufnummern, Monatspreise, Laufzeiten &amp; Smartphone-Zuordnung.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/5_Vertraege.py", label="Verträge öffnen", icon="📱")

    st.write("")
    r3_c1, r3_c2, r3_c3 = st.columns(3)
    with r3_c1:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>✅ Aufgabenliste</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Aufgaben filtern, anlegen, bearbeiten &amp; löschen inkl. Detailansicht per Klick auf den Namen.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/7_Aufgabenliste.py", label="Aufgabenliste öffnen", icon="✅")
    with r3_c2:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>⚙️ Einstellungen</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">PostgreSQL-Status, CSV-Migration, Backup-Sync &amp; Export (CSV / XLSX).</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/8_Einstellungen.py", label="Einstellungen öffnen", icon="⚙️")
    with r3_c3:
        st.markdown(
            '<div class="tpl-card-section">'
            "<h3>💬 KI-Assistent</h3>"
            '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Lokales Mistral (Ollama) mit schreibgeschütztem Zugriff auf die Projekttabellen.</p>'
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("pages/9_KI_Assistent.py", label="KI-Assistent öffnen", icon="💬")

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
