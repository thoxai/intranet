"""Unterseite 2: Statistik im Design der HTML-Vorlage."""

from collections import defaultdict
from typing import Dict, List

import pandas as pd
import streamlit as st

from src.config import FAVICON_PATH, HOSTER_URLS
from src.data_loader import load_domain_context, show_no_data_hint
from src.theme import apply_theme, render_header
from src.version_checks import eval_cms, eval_php


def main() -> None:
    st.set_page_config(page_title="Statistik – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    df, ip_map = load_domain_context()
    if df is None:
        render_header("Statistik & Übersicht 2026", "Hosting-Anbieter, CMS-Verteilung & IP-Cluster")
        show_no_data_hint()
        return

    total = len(df)
    unique_count = df["domain"].str.lower().nunique()
    intern_cnt = int((df["typ"] == "Intern").sum())
    extern_cnt = int((df["typ"] == "Extern").sum())
    alt_cnt = int((df["typ"] == "ALT").sum())
    active_cnt = int(df["status"].isin(["AKTIV", "NOCH AKTIV"]).sum())
    reach_ok = int(df["erreichbarkeit"].str.startswith("OK").sum())
    reach_err = int(
        (df["erreichbarkeit"].str.contains("FEHLER", na=False) | (df["registrierung"] == "DNS-SERVERFEHLER")).sum()
    )
    warn_err_cnt = int(df["_worst"].isin(["warn", "err"]).sum())

    render_header(
        "Statistik & Übersicht 2026",
        "Hosting-Anbieter, CMS-Verteilung, Versions-Warnungen & gemeinsame Server-IPs",
        pills=[
            ("Einträge", total),
            ("Eindeutig", unique_count),
            ("Aktiv", active_cnt),
            ("OK", reach_ok),
            ("Warnungen", warn_err_cnt),
        ],
    )

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Einträge gesamt", total, f"{unique_count} eindeutig")
    k2.metric("Intern / Extern", f"{intern_cnt} / {extern_cnt}", f"ALT: {alt_cnt}")
    k3.metric("Aktiv / Noch aktiv", active_cnt)
    k4.metric("Erreichbar (OK)", reach_ok, f"Fehler/DNS: {reach_err}", delta_color="off")
    k5.metric("Versions-Warnungen", warn_err_cnt)

    st.write("")
    c_left, c_right = st.columns(2)

    with c_left:
        st.markdown('<div class="tpl-card-section"><h3>Hosting-Anbieter</h3></div>', unsafe_allow_html=True)
        hoster_counts = df["hoster"].replace("", "Unbekannt").value_counts()
        st.bar_chart(hoster_counts, color="#0f2942")
        for hoster, cnt in hoster_counts.items():
            pct = (cnt / total * 100) if total else 0
            url = HOSTER_URLS.get(hoster, "")
            doms = sorted(df.loc[df["hoster"].replace("", "Unbekannt") == hoster, "domain"].tolist())
            with st.expander(f"{hoster} — {cnt} ({pct:.1f}%)"):
                if url:
                    st.markdown(f"[Zum Anbieter-Login]({url})")
                st.write(", ".join(f"`{d}`" for d in doms))

    with c_right:
        st.markdown('<div class="tpl-card-section"><h3>CMS-Übersicht</h3></div>', unsafe_allow_html=True)
        cms_series = df["cms"].replace({"": "Kein CMS / Unbekannt", "-": "Kein CMS / Unbekannt"})
        cms_counts = cms_series.value_counts()
        st.bar_chart(cms_counts, color="#0f766e")
        for cms_name, cnt in cms_counts.items():
            pct = (cnt / total * 100) if total else 0
            sub = df.loc[cms_series == cms_name]
            with st.expander(f"{cms_name} — {cnt} ({pct:.1f}%)"):
                tags = []
                for _, r in sub.sort_values("domain").iterrows():
                    ver = r.get("cms_version", "")
                    txt = f"{r['domain']} ({ver})" if ver else r["domain"]
                    tags.append(f"`{txt}`")
                st.write(", ".join(tags))

    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>Versions-Warnungen &amp; erkannte PHP-Versionen</h3></div>', unsafe_allow_html=True)
    issues: List[Dict[str, str]] = []
    for _, r in df.iterrows():
        php_ver = r.get("php_version", "")
        if php_ver:
            pst = eval_php(php_ver)
            issues.append(
                {
                    "Domain": r["domain"],
                    "Komponente": f"PHP {php_ver}",
                    "Status": {"ok": "Aktuell", "warn": "Bald EOL", "err": "EOL"}.get(pst["level"], "Unbekannt"),
                    "Hinweis": pst["note"],
                }
            )
        cms_ver = r.get("cms_version", "")
        if cms_ver:
            cst = eval_cms(r.get("cms", ""), cms_ver)
            if cst["level"] in ("warn", "err"):
                issues.append(
                    {
                        "Domain": r["domain"],
                        "Komponente": f"{r['cms']} {cms_ver}",
                        "Status": "Kritisch" if cst["level"] == "err" else "Update empfohlen",
                        "Hinweis": cst["note"],
                    }
                )
    if issues:
        st.dataframe(pd.DataFrame(issues), width="stretch", hide_index=True)
    else:
        st.success("Keine Versions-Warnungen erkannt.")

    st.write("")
    s1, s2 = st.columns(2)
    with s1:
        st.markdown('<div class="tpl-card-section"><h3>Status-Verteilung</h3></div>', unsafe_allow_html=True)
        st.dataframe(
            df["status"].replace("", "-").value_counts().rename_axis("Status").reset_index(name="Anzahl"),
            width="stretch",
            hide_index=True,
        )
    with s2:
        st.markdown('<div class="tpl-card-section"><h3>Erreichbarkeit</h3></div>', unsafe_allow_html=True)
        st.dataframe(
            df["erreichbarkeit"].replace("", "-").value_counts().rename_axis("Ergebnis").reset_index(name="Anzahl"),
            width="stretch",
            hide_index=True,
        )

    if ip_map:
        st.write("")
        st.markdown('<div class="tpl-card-section"><h3>Wahrscheinliche gemeinsame Hosting-Pakete (nach Server-IP)</h3></div>', unsafe_allow_html=True)
        clusters: Dict[str, List[str]] = defaultdict(list)
        unique_doms = sorted(df["domain"].str.lower().unique())
        hoster_lookup = dict(zip(df["domain"].str.lower(), df["hoster"]))
        for dom in unique_doms:
            if dom in ip_map:
                clusters[ip_map[dom]].append(dom)

        cluster_rows = [
            {
                "Server-IP": ip,
                "Domains": len(doms),
                "Hoster (Beispiel)": hoster_lookup.get(doms[0], "-"),
                "Zugeordnete Domains": ", ".join(sorted(doms)),
            }
            for ip, doms in sorted(clusters.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        ]
        st.dataframe(pd.DataFrame(cluster_rows), width="stretch", hide_index=True)


if __name__ == "__main__":
    main()
