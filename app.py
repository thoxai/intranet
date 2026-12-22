"""
intranet – Startseite des lokalen Streamlit-Dashboards (http://127.0.0.1:8000/intranet).
Weitere Unterseiten einfach im Ordner ./pages/ anlegen (z. B. 3_NeueSeite.py).
"""

import streamlit as st

from src.data_loader import load_domain_context, show_no_data_hint


def main() -> None:
    st.set_page_config(page_title="intranet – Startseite", page_icon="🌐", layout="wide")
    st.title("intranet – Domainübersicht 2026")
    st.caption("Lokales Docker-Dashboard unter `http://127.0.0.1:8000/intranet`")

    df, ip_map = load_domain_context()

    st.markdown("### Unterseiten")
    c1, c2 = st.columns(2)
    with c1:
        st.page_link("pages/1_Domainuebersicht.py", label="Domainübersicht öffnen", icon="📋")
        st.caption("Filter, Register, Ampel-Bewertung und Wappalyzer-Detailansicht pro Domain.")
    with c2:
        st.page_link("pages/2_Statistik.py", label="Statistik öffnen", icon="📊")
        st.caption("Hosting-Anbieter, CMS-Verteilung, Versions-Warnungen und Server-IP-Cluster.")

    st.divider()

    if df is None:
        show_no_data_hint()
        return

    total = len(df)
    unique_count = df["domain"].str.lower().nunique()
    warn_err_cnt = int(df["_worst"].isin(["warn", "err"]).sum())
    k1, k2, k3 = st.columns(3)
    k1.metric("Geladene Einträge", total, f"{unique_count} eindeutige Domains")
    k2.metric("Versions-Warnungen", warn_err_cnt)
    k3.metric("IP-Cache Einträge", len(ip_map))


if __name__ == "__main__":
    main()
