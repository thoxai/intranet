"""
Domainübersicht 2026 – Interaktives Streamlit-Dashboard
Liest ./domains_data.csv und ./domains_ip_cache.json aus demselben Verzeichnis.
"""

from __future__ import annotations

import io
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("INTRANET_DATA_DIR", str(BASE_DIR / "data")))


def find_data_file(filename: str) -> Path:
    in_data = DATA_DIR / filename
    if in_data.exists():
        return in_data
    return BASE_DIR / filename


CSV_FILE = find_data_file("domains_data.csv")
IP_CACHE_FILE = find_data_file("domains_ip_cache.json")

HOSTER_URLS = {
    "ALL-INKL.COM": "https://kasserver.com/",
    "ALL-INKL.COM (via NS)": "https://kasserver.com/",
    "IONOS SE": "https://login.ionos.de/",
    "IONOS SE (via NS)": "https://login.ionos.de/",
    "STRATO AG": "https://www.strato.de/",
    "STRATO AG (via NS)": "https://www.strato.de/",
    "Host Europe GmbH": "https://www.hosteurope.de/",
    "Microsoft": "https://admin.microsoft.com/",
    "Microsoft 365 (via NS)": "https://admin.microsoft.com/",
    "Microsoft, ALL-INKL.COM": "https://kasserver.com/",
    "DATEV": "https://www.datev.de/",
    "one.com (via NS)": "https://www.one.com/",
    "EICK.IT (via NS)": "https://www.eick.it/",
    "kundenserver24.com (via NS)": "https://www.kundenserver.de/",
    "GoDaddy / DomainControl (via NS)": "https://de.godaddy.com/",
}


def parse_ver_tuple(ver: Optional[str]) -> Optional[Tuple[int, ...]]:
    if not ver:
        return None
    m = re.search(r"(\d+(?:\.\d+){0,3})", str(ver))
    if not m:
        return None
    parts = [int(p) for p in m.group(1).split(".")]
    while len(parts) < 2:
        parts.append(0)
    return tuple(parts)


def eval_php(ver: str) -> Dict[str, str]:
    t = parse_ver_tuple(ver)
    if not t:
        return {"level": "unknown", "label": "Nicht exponiert", "note": "Im Hosting-Backend prüfen"}
    maj, min_ = t[0], t[1]
    if (maj, min_) >= (8, 3):
        note = "Aktiv/Security-Support" if (maj, min_) >= (8, 4) else "Security-Support bis 31.12.2027"
        return {"level": "ok", "label": f"Aktuell ({ver})", "note": note}
    if (maj, min_) == (8, 2):
        return {"level": "warn", "label": f"Bald EOL ({ver})", "note": "Security-Support endet am 31.12.2026"}
    return {"level": "err", "label": f"EOL ({ver})", "note": "Keine Sicherheitsupdates mehr – sofort updaten"}


def eval_mysql(raw: str) -> Dict[str, str]:
    s = (raw or "").strip()
    if not s or s == "-":
        return {
            "level": "unknown",
            "label": "Nicht exponiert",
            "note": "Datenbank-Version nicht öffentlich sichtbar (Backend prüfen)",
        }
    t = parse_ver_tuple(s)
    if not t:
        return {"level": "unknown", "label": f"{s} (Version verborgen)", "note": "Im Backend prüfen"}
    maj, min_ = t[0], t[1]
    if "mariadb" in s.lower():
        if (maj, min_) >= (11, 4) or (maj, min_) == (10, 11):
            return {"level": "ok", "label": f"Aktuell ({s})", "note": "MariaDB LTS / unterstützt"}
        if (maj, min_) >= (10, 6):
            return {"level": "warn", "label": f"Bald EOL ({s})", "note": "Upgrade auf 11.4 LTS prüfen"}
        return {"level": "err", "label": f"EOL ({s})", "note": "MariaDB nicht mehr unterstützt"}
    if (maj, min_) >= (8, 4):
        if (maj, min_) in ((8, 4), (9, 7)):
            return {"level": "ok", "label": f"Aktuell LTS ({s})", "note": "MySQL LTS unterstützt"}
        return {"level": "warn", "label": f"Innovation ({s})", "note": "Kein LTS – regelmäßig patchen / auf LTS wechseln"}
    if (maj, min_) == (8, 0):
        return {"level": "err", "label": f"EOL ({s})", "note": "MySQL 8.0 EOL seit April 2026 – auf 8.4 LTS wechseln"}
    return {"level": "err", "label": f"EOL ({s})", "note": "MySQL veraltet – keine Sicherheitsupdates"}


def eval_cms(cms: str, ver: str) -> Dict[str, str]:
    if not cms or cms in ("-", "Keine Inhalte"):
        return {"level": "unknown", "label": "-", "note": "Kein CMS erkannt"}
    if not ver:
        return {"level": "unknown", "label": "Version verborgen", "note": "Im CMS-Backend prüfen"}
    t = parse_ver_tuple(ver)
    if not t:
        return {"level": "unknown", "label": str(ver), "note": "Version nicht auswertbar"}
    maj, min_ = t[0], t[1]
    low = cms.lower()
    if "wordpress" in low:
        if (maj, min_) >= (7, 2):
            return {"level": "ok", "label": f"Aktuell ({ver})", "note": "WordPress 7.2 (Dez. 2026)"}
        if (maj, min_) >= (6, 9):
            return {"level": "warn", "label": f"Veraltet ({ver})", "note": "Aktuell ist WordPress 7.2 – Update empfohlen"}
        return {"level": "err", "label": f"Stark veraltet ({ver})", "note": "Aktuell ist WordPress 7.2 – dringendes Update"}
    if "joomla" in low:
        if maj >= 6:
            return {"level": "ok", "label": f"Aktuell ({ver})", "note": "Joomla 6.x unterstützt"}
        if maj == 5:
            return {"level": "warn", "label": f"Security-only ({ver})", "note": "Joomla 5.x Security-Support bis Okt. 2027"}
        return {"level": "err", "label": f"EOL ({ver})", "note": "Joomla 4.x/3.x nicht mehr unterstützt"}
    if "contao" in low:
        if (maj, min_) in ((5, 3), (5, 7)) or maj >= 6:
            return {"level": "ok", "label": f"Aktuell ({ver})", "note": "Contao LTS/aktueller Branch"}
        if maj == 5:
            return {"level": "warn", "label": f"Prüfen ({ver})", "note": "Auf Contao 5.3 LTS / 5.7 / 6.0 prüfen"}
        return {"level": "err", "label": f"EOL ({ver})", "note": "Contao 4.x nicht mehr unterstützt"}
    return {"level": "unknown", "label": str(ver), "note": "Bitte im Backend prüfen"}


def worst_level(cms_st: Dict[str, str], php_st: Dict[str, str], mysql_st: Dict[str, str]) -> str:
    levels = [cms_st.get("level"), php_st.get("level"), mysql_st.get("level")]
    if "err" in levels:
        return "err"
    if "warn" in levels:
        return "warn"
    if "ok" in levels:
        return "ok"
    return "unknown"


def parse_pipe_list(raw: str) -> List[Dict[str, str]]:
    s = (raw or "").strip()
    if not s or s == "-":
        return []
    items = []
    for part in s.split("|"):
        p = part.strip()
        if not p:
            continue
        m = re.match(r"^(.+?)\s*\(([^)]+)\)$", p)
        if m:
            items.append({"name": m.group(1).strip(), "version": m.group(2).strip()})
        else:
            items.append({"name": p, "version": ""})
    return items


@st.cache_data(ttl=60)
def load_csv(path_str: str) -> pd.DataFrame:
    df = pd.read_csv(path_str, sep=";", dtype=str, encoding="utf-8-sig").fillna("")
    for col in df.columns:
        df[col] = df[col].astype(str).str.replace("\xa0", " ", regex=False).str.strip()
    return df


@st.cache_data(ttl=300)
def load_ip_cache(path_str: str) -> Dict[str, str]:
    p = Path(path_str)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data.get("ips", {}) if isinstance(data, dict) else {}
    except Exception:
        return {}


def status_badge_html(label: str, level: str) -> str:
    styles = {
        "ok": ("#dcfce7", "#166534"),
        "warn": ("#fef3c7", "#92400e"),
        "err": ("#fee2e2", "#991b1b"),
        "unknown": ("#f1f5f9", "#475569"),
    }
    bg, fg = styles.get(level, styles["unknown"])
    return (
        f'<span style="background:{bg};color:{fg};padding:0.18rem 0.55rem;'
        f'border-radius:999px;font-size:0.78rem;font-weight:600;white-space:nowrap;">'
        f"{label}</span>"
    )


def render_overview_page(df: pd.DataFrame) -> None:
    st.subheader("Domainübersicht")

    # Filter-Leiste
    with st.expander("Filter", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        q = c1.text_input("Suche", placeholder="Domain, Firma, CMS ...")
        typ_opts = ["Alle"] + sorted([v for v in df["typ"].unique() if v])
        sel_typ = c2.selectbox("Typ (Intern / Extern)", typ_opts)
        status_opts = ["Alle"] + sorted([v for v in df["status"].unique() if v])
        sel_status = c3.selectbox("Status", status_opts)
        reg_opts = ["Alle"] + sorted([v for v in df["registrierung"].unique() if v])
        sel_reg = c4.selectbox("Register", reg_opts)

        c5, c6, c7, c8 = st.columns(4)
        firma_opts = ["Alle"] + sorted([v for v in df["firma"].unique() if v])
        sel_firma = c5.selectbox("Firma", firma_opts)
        hoster_opts = ["Alle"] + sorted([v for v in df["hoster"].unique() if v])
        sel_hoster = c6.selectbox("Hoster", hoster_opts)
        admin_opts = ["Alle"] + sorted([v for v in df["admin"].unique() if v])
        sel_admin = c7.selectbox("Admin Name", admin_opts)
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

    # Tabelle für Anzeige vorbereiten (ohne PHP/MySQL- und Plugins-Spalte)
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

    # Export gefilterter CSV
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
    sel_idx = labels.index(choice)
    row = filtered.iloc[sel_idx]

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

    # Plugins & Themes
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

    # Scan-Header & Fehler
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

    # Wappalyzer-Technologien gruppiert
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


def render_stats_page(df: pd.DataFrame, ip_map: Dict[str, str]) -> None:
    st.subheader("Statistik & Übersicht 2026")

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

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Einträge gesamt", total, f"{unique_count} eindeutig")
    k2.metric("Intern / Extern", f"{intern_cnt} / {extern_cnt}", f"ALT: {alt_cnt}")
    k3.metric("Aktiv / Noch aktiv", active_cnt)
    k4.metric("Erreichbar (OK)", reach_ok, f"Fehler/DNS: {reach_err}", delta_color="off")
    k5.metric("Versions-Warnungen", warn_err_cnt)

    st.divider()
    c_left, c_right = st.columns(2)

    with c_left:
        st.markdown("### Hosting-Anbieter")
        hoster_counts = df["hoster"].replace("", "Unbekannt").value_counts()
        st.bar_chart(hoster_counts)
        for hoster, cnt in hoster_counts.items():
            pct = (cnt / total * 100) if total else 0
            url = HOSTER_URLS.get(hoster, "")
            doms = sorted(df.loc[df["hoster"].replace("", "Unbekannt") == hoster, "domain"].tolist())
            label = f"{hoster} — {cnt} ({pct:.1f}%)"
            with st.expander(label):
                if url:
                    st.markdown(f"[Zum Anbieter-Login]({url})")
                st.write(", ".join(f"`{d}`" for d in doms))

    with c_right:
        st.markdown("### CMS-Übersicht")
        cms_series = df["cms"].replace({"": "Kein CMS / Unbekannt", "-": "Kein CMS / Unbekannt"})
        cms_counts = cms_series.value_counts()
        st.bar_chart(cms_counts)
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

    # Versions-Warnungen & erkannte PHP-Versionen
    st.divider()
    st.markdown("### Versions-Warnungen & erkannte PHP-Versionen")
    issues: List[Dict[str, str]] = []
    for _, r in df.iterrows():
        php_ver = r.get("php_version", "")
        if php_ver:
            pst = eval_php(php_ver)
            issues.append(
                {
                    "Domain": r["domain"],
                    "Komponente": f"PHP {php_ver}",
                    "Status": {"ok": "🟢 Aktuell", "warn": "🟡 Bald EOL", "err": "🔴 EOL"}.get(pst["level"], "⚪ Unbekannt"),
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
                        "Status": "🔴 Kritisch" if cst["level"] == "err" else "🟡 Update empfohlen",
                        "Hinweis": cst["note"],
                    }
                )
    if issues:
        st.dataframe(pd.DataFrame(issues), width="stretch", hide_index=True)
    else:
        st.success("Keine Versions-Warnungen erkannt.")

    # Status & Erreichbarkeit
    st.divider()
    s1, s2 = st.columns(2)
    with s1:
        st.markdown("### Status-Verteilung")
        st.dataframe(
            df["status"].replace("", "-").value_counts().rename_axis("Status").reset_index(name="Anzahl"),
            width="stretch",
            hide_index=True,
        )
    with s2:
        st.markdown("### Erreichbarkeit")
        st.dataframe(
            df["erreichbarkeit"].replace("", "-").value_counts().rename_axis("Ergebnis").reset_index(name="Anzahl"),
            width="stretch",
            hide_index=True,
        )

    # IP-Cluster
    if ip_map:
        st.divider()
        st.markdown("### Wahrscheinliche gemeinsame Hosting-Pakete (nach Server-IP)")
        clusters: Dict[str, List[str]] = defaultdict(list)
        unique_doms = sorted(df["domain"].str.lower().unique())
        hoster_lookup = dict(zip(df["domain"].str.lower(), df["hoster"]))
        for dom in unique_doms:
            if dom in ip_map:
                clusters[ip_map[dom]].append(dom)

        cluster_rows = []
        for ip, doms in sorted(clusters.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            sample_hoster = hoster_lookup.get(doms[0], "-")
            cluster_rows.append(
                {
                    "Server-IP": ip,
                    "Domains": len(doms),
                    "Hoster (Beispiel)": sample_hoster,
                    "Zugeordnete Domains": ", ".join(sorted(doms)),
                }
            )
        st.dataframe(pd.DataFrame(cluster_rows), width="stretch", hide_index=True)


def main() -> None:
    st.set_page_config(page_title="Domainübersicht 2026", page_icon="🌐", layout="wide")
    st.title("Domainübersicht 2026")

    csv_path = find_data_file("domains_data.csv")
    ip_path = find_data_file("domains_ip_cache.json")

    uploaded = st.sidebar.file_uploader("Lokale CSV laden (optional)", type=["csv"])
    if uploaded is not None:
        df = pd.read_csv(io.BytesIO(uploaded.getvalue()), sep=";", dtype=str, encoding="utf-8-sig").fillna("")
        for col in df.columns:
            df[col] = df[col].astype(str).str.replace("\xa0", " ", regex=False).str.strip()
        ip_map = load_ip_cache(str(ip_path))
    elif csv_path.exists():
        df = load_csv(str(csv_path))
        ip_map = load_ip_cache(str(ip_path))
    else:
        st.info(
            "Noch keine Daten geladen. Dieses Repository enthält bewusst keine Datenbank und keine CSV-Daten. "
            "Lege deine lokale `domains_data.csv` in `./data/domains_data.csv` ab oder lade sie links über den CSV-Upload hoch."
        )
        return

    # Ampel-Status pro Zeile berechnen
    worsts = []
    for _, r in df.iterrows():
        worsts.append(
            worst_level(
                eval_cms(r.get("cms", ""), r.get("cms_version", "")),
                eval_php(r.get("php_version", "")),
                eval_mysql(r.get("mysql_version", "")),
            )
        )
    df["_worst"] = worsts

    page = st.sidebar.radio("Navigation", ["Domainübersicht", "Statistik"], index=0)
    if st.sidebar.button("Daten neu laden"):
        st.cache_data.clear()
        st.rerun()

    if page == "Domainübersicht":
        render_overview_page(df)
    else:
        render_stats_page(df, ip_map)


if __name__ == "__main__":
    main()
