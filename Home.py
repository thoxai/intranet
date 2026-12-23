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

    def _render_home_card(href: str, title: str, desc: str) -> None:
        st.markdown(
            f'<a class="tpl-home-card-link" href="{href}" target="_self">'
            '<div class="tpl-card-section">'
            f"<h3>{title}</h3>"
            f'<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">{desc}</p>'
            "</div>"
            "</a>",
            unsafe_allow_html=True,
        )

    r1_c1, r1_c2, r1_c3 = st.columns(3)
    with r1_c1:
        _render_home_card(
            "/intranet/Domainuebersicht",
            "📋 Domainübersicht",
            "Filterbare Tabelle mit Register, Ampel-CMS-Status und Wappalyzer-Detailansicht pro Domain.",
        )
    with r1_c2:
        _render_home_card(
            "/intranet/Statistik",
            "📊 Statistik &amp; Übersicht",
            "Hosting-Anbieter, CMS-Verteilung, Versions-Warnungen und Server-IP-Cluster.",
        )
    with r1_c3:
        _render_home_card(
            "/intranet/Dokumente",
            "📁 Dokumente",
            "Datei-Ablage nach Kategorien (PDF, MD, DOCX, XLSX, PPTX, ZIP) mit Upload &amp; Download.",
        )

    r2_c1, r2_c2, r2_c3 = st.columns(3)
    with r2_c1:
        _render_home_card(
            "/intranet/Hardware",
            "💻 Hardware",
            "Notebooks, Smartphones, Drucker &amp; sonstige Hardware inkl. Seriennummer, Besitzer &amp; Vorbesitzer.",
        )
    with r2_c2:
        _render_home_card(
            "/intranet/Software",
            "🧩 Software",
            "Programme, Hersteller, Einsatzzweck, Einsatzorte &amp; Lizenzhinweise.",
        )
    with r2_c3:
        _render_home_card(
            "/intranet/Vertraege",
            "📱 Verträge",
            "Handyverträge, Tarife, Rufnummern, Monatspreise, Laufzeiten &amp; Smartphone-Zuordnung.",
        )

    r3_c1, r3_c2, r3_c3 = st.columns(3)
    with r3_c1:
        _render_home_card(
            "/intranet/Aufgabenliste",
            "✅ Aufgabenliste",
            "Aufgaben filtern, anlegen, bearbeiten &amp; löschen inkl. Detailansicht per Klick auf den Namen.",
        )
    with r3_c2:
        _render_home_card(
            "/intranet/Einstellungen",
            "⚙️ Einstellungen",
            "PostgreSQL-Status, CSV-Migration, Backup-Sync &amp; Export (CSV / XLSX).",
        )
    with r3_c3:
        _render_home_card(
            "/intranet/KI_Assistent",
            "💬 KI-Assistent",
            "Lokales Gemma / Mistral (Ollama) mit Zugriff auf Projektdaten und Dokumente (RAG).",
        )

    if df is None:
        st.write("")
        show_no_data_hint()
        return


if __name__ == "__main__":
    main()
