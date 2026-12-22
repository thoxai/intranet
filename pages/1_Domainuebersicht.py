"""Unterseite 1: Interaktive Domainübersicht mit Filtern, Ampel-Status und Detailansicht."""

import json
from collections import defaultdict
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from src.data_loader import load_domain_context, parse_pipe_list, show_no_data_hint
from src.version_checks import eval_cms, eval_mysql, eval_php, status_badge_html


def main() -> None:
    st.set_page_config(page_title="Domainübersicht – intranet", page_icon="📋", layout="wide")
    st.title("Domainübersicht")

    df, _ = load_domain_context()
    if df is None:
        show_no_data_hint()
        return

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

    display = pd.DataFrame(
        {
            "Typ": filtered["typ"],
            "Firma": filtered["firma"],
            "Domain / Subdomain": filtered["domain"],
            "Status": filtered["status"],
            "Register": filtered["registrierung"],
            "CMS & Version": filtered["cms"],
            "Ampel": filtered["_worst"].map({"err": "🔴 Kritisch", "warn": "🟡 Warnung", "ok": "🟢 Aktuell", "unknown": "⚪ –"}),
            "Hoster": filtered["hoster"],
            "Admin Name": filtered["admin"],
            "Erreichbarkeit": filtered["erreichbarkeit"],
        }
    )

    def highlight_ampel(row: pd.Series) -> List[str]:
        amp = row.get("Ampel", "")
        if "Kritisch" in amp:
            return ["background-color: #fee2e2; color: #991b1b; font-weight: 600;" if c == "CMS & Version" else "" for c in row.index]
        if "Warnung" in amp:
            return ["background-color: #fef3c7; color: #92400e; font-weight: 600;" if c == "CMS & Version" else "" for c in row.index]
        return [""] * len(row.index)

    st.dataframe(
        display.style.apply(highlight_ampel, axis=1),
        width="stretch",
        hide_index=True,
        height=460,
    )

    export_cols = [c for c in df.columns if not c.startswith("_")]
    csv_bytes = filtered[export_cols].to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig")
    st.download_button(
        label="Gefilterte CSV herunterladen",
        data=csv_bytes,
        file_name="domains_export.csv",
        mime="text/csv",
    )

    st.divider()
    st.subheader("Detailansicht pro Domain (Wappalyzer-Stil)")

    if filtered.empty:
        st.info("Keine Einträge entsprechen den aktuellen Filtern.")
        return

    labels = [f"{r['domain']}  ({r['typ']} · {r['firma']})" for _, r in filtered.iterrows()]
    choice = st.selectbox("Domain für Details auswählen", labels)
    row = filtered.iloc[labels.index(choice)]

    cms_st = eval_cms(row.get("cms", ""), row.get("cms_version", ""))
    php_st = eval_php(row.get("php_version", ""))
    mysql_st = eval_mysql(row.get("mysql_version", ""))

    col_a, col_b = st.columns([2, 1])
    with col_a:
        st.markdown(f"### [{row['domain']}]({row['url']})")
        st.caption(f"{row['firma']} · Hoster: {row['hoster'] or '-'} · Register: {row['registrierung'] or '-'}")
    with col_b:
        st.markdown(f"**Erreichbarkeit:** `{row['erreichbarkeit'] or '-'}`")
        if row.get("http_status"):
            st.markdown(f"**HTTP-Status:** `{row['http_status']}` · Fallback: `{row.get('fallback_used') or 'none'}`")

    st.markdown("#### Versionsprüfung (Ampel)")
    v1, v2, v3 = st.columns(3)
    with v1:
        st.markdown("**PHP**")
        st.markdown(status_badge_html(php_st["label"], php_st["level"]), unsafe_allow_html=True)
        st.caption(php_st["note"])
    with v2:
        st.markdown("**MySQL / Datenbank**")
        st.markdown(status_badge_html(mysql_st["label"], mysql_st["level"]), unsafe_allow_html=True)
        st.caption(mysql_st["note"])
    with v3:
        cms_name = row["cms"] if row["cms"] not in ("", "-") else "CMS"
        st.markdown(f"**{cms_name}**")
        st.markdown(status_badge_html(cms_st["label"], cms_st["level"]), unsafe_allow_html=True)
        st.caption(cms_st["note"])

    wp_plugins = parse_pipe_list(row.get("wp_plugins", ""))
    wp_themes = parse_pipe_list(row.get("wp_themes", ""))
    other_plugins = parse_pipe_list(row.get("other_plugins", ""))
    if wp_plugins or wp_themes or other_plugins:
        st.markdown("#### Plugins & Themes (markiert)")
        if wp_plugins:
            st.markdown(f"**WordPress-Plugins ({len(wp_plugins)}):**")
            chips = " ".join(
                f'<span style="display:inline-block;background:#dbeafe;color:#1e40af;border:1px solid #bfdbfe;'
                f'padding:0.15rem 0.5rem;border-radius:6px;font-size:0.8rem;margin:0.15rem 0.15rem 0 0;">'
                f'{p["name"]}' + (f' <small>v{p["version"]}</small>' if p["version"] else "") + "</span>"
                for p in wp_plugins
            )
            st.markdown(chips, unsafe_allow_html=True)
        if wp_themes:
            st.markdown(f"**Themes ({len(wp_themes)}):**")
            chips = " ".join(
                f'<span style="display:inline-block;background:#f3e8ff;color:#6b21a8;border:1px solid #e9d5ff;'
                f'padding:0.15rem 0.5rem;border-radius:6px;font-size:0.8rem;margin:0.15rem 0.15rem 0 0;">'
                f'{t["name"]}' + (f' <small>v{t["version"]}</small>' if t["version"] else "") + "</span>"
                for t in wp_themes
            )
            st.markdown(chips, unsafe_allow_html=True)
        if other_plugins:
            st.markdown(f"**Andere Plugins / Erweiterungen ({len(other_plugins)}):**")
            chips = " ".join(
                f'<span style="display:inline-block;background:#fef3c7;color:#92400e;border:1px solid #fde68a;'
                f'padding:0.15rem 0.5rem;border-radius:6px;font-size:0.8rem;margin:0.15rem 0.15rem 0 0;">'
                f'{o["name"]}' + (f' <small>v{o["version"]}</small>' if o["version"] else "") + "</span>"
                for o in other_plugins
            )
            st.markdown(chips, unsafe_allow_html=True)

    if row.get("server_header") or row.get("x_powered_by") or row.get("final_url") or row.get("scan_error"):
        st.markdown("#### Live-Tech-Scan")
        if row.get("server_header"):
            st.write(f"**Server-Header:** `{row['server_header']}`")
        if row.get("x_powered_by"):
            st.write(f"**X-Powered-By:** `{row['x_powered_by']}`")
        if row.get("final_url"):
            st.write(f"**Ziel-URL:** `{row['final_url']}`")
        if row.get("scan_error"):
            st.error(row["scan_error"])

    tech_raw = row.get("technologies", "")
    if tech_raw:
        try:
            techs = json.loads(tech_raw)
        except Exception:
            techs = []
        if techs:
            st.markdown("#### Erkannte Technologien (Wappalyzer)")
            groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            for t in techs:
                cats = t.get("categories") or ["Sonstige"]
                for cat in cats:
                    groups[cat].append(t)
            for cat in sorted(groups.keys()):
                items = ", ".join(
                    f"{t['name']} ({', '.join(t['versions'])})" if t.get("versions") else t["name"]
                    for t in groups[cat]
                )
                st.markdown(f"- **{cat}:** {items}")


if __name__ == "__main__":
    main()
