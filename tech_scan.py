#!/usr/bin/env python3
"""
Automatisierter Tech-Scan (inkl. PHP-/MySQL-/CMS-Versionsprüfung mit
Ampel-Bewertung Grün/Gelb/Rot und Plugin-/Theme-Erkennung) für alle aktiven
Domains aus Domainuebersicht_2026_aktualisiert.xlsx (oder HTML-Fallback).

Speichert:
1. tech_scan_results.json
2. aktualisierte HTML-Übersicht domainuebersicht_2026_interaktiv_v3.html
"""

import argparse
import concurrent.futures
import json
import re
import socket
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests
import urllib3
from Wappalyzer import Wappalyzer, WebPage

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings("ignore", category=UserWarning)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.7",
}

# Bekannte / erwartete Plugin-Bezeichnungen (für hübsche Anzeige)
PLUGIN_DISPLAY_NAMES = {
    "all-in-one-wp-migration": "All-in-One WP Migration",
    "antispam-bee": "Antispam Bee",
    "complianz-gdpr": "Complianz GDPR",
    "complianz-gdpr-premium": "Complianz GDPR Premium",
    "contact-form-7": "Contact Form 7",
    "wordpress-seo": "Yoast SEO",
    "seo-by-rank-math": "Rank Math SEO",
    "elementor": "Elementor",
    "elementor-pro": "Elementor Pro",
    "wpforms-lite": "WPForms Lite",
    "wpforms": "WPForms",
    "woocommerce": "WooCommerce",
    "wordfence": "Wordfence Security",
    "wp-rocket": "WP Rocket",
    "borlabs-cookie": "Borlabs Cookie",
    "real-cookie-banner": "Real Cookie Banner",
    "divi-overlays": "Divi Overlays",
    "monarch": "Monarch",
    "bloom": "Bloom",
    "revslider": "Slider Revolution",
    "js_composer": "WPBakery Page Builder",
    "advanced-custom-fields": "Advanced Custom Fields (ACF)",
    "advanced-custom-fields-pro": "ACF Pro",
    "litespeed-cache": "LiteSpeed Cache",
    "w3-total-cache": "W3 Total Cache",
    "wp-super-cache": "WP Super Cache",
    "autoptimize": "Autoptimize",
    "duplicator": "Duplicator",
    "updraftplus": "UpdraftPlus",
    "classic-editor": "Classic Editor",
    "sitepress-multilingual-cms": "WPML",
    "polylang": "Polylang",
    "gravityforms": "Gravity Forms",
    "ninja-forms": "Ninja Forms",
    "jetpack": "Jetpack",
    "akismet": "Akismet",
    "smushit": "Smush",
    "wp-smushit": "Smush",
    "ewww-image-optimizer": "EWWW Image Optimizer",
    "redirection": "Redirection",
    "tablepress": "TablePress",
    "popup-maker": "Popup Maker",
    "ultimate-addons-for-gutenberg": "Spectra",
    "google-site-kit": "Site Kit by Google",
    "matomo": "Matomo",
    "cookie-law-info": "CookieYes",
    "gdpr-cookie-compliance": "GDPR Cookie Compliance",
    "better-wp-security": "Solid Security (iThemes)",
    "wp-mail-smtp": "WP Mail SMTP",
    "fluentform": "Fluent Forms",
    "happy-elementor-addons": "Happy Addons",
}


def parse_version_tuple(ver: Optional[str]) -> Optional[Tuple[int, ...]]:
    if not ver:
        return None
    m = re.search(r"(\d+(?:\.\d+){0,3})", str(ver))
    if not m:
        return None
    parts = [int(p) for p in m.group(1).split(".")]
    while len(parts) < 2:
        parts.append(0)
    return tuple(parts)


def evaluate_php(ver: Optional[str]) -> Dict[str, str]:
    """Bewertet PHP-Versionen (Stand: Dezember 2026, php.net)."""
    t = parse_version_tuple(ver)
    if not t:
        return {"level": "unknown", "label": "Nicht exponiert", "note": "Im Hosting-Backend prüfen"}
    maj, min_ = t[0], t[1]
    if (maj, min_) >= (8, 3):
        note = "Aktiv/Security-Support" if (maj, min_) >= (8, 4) else "Security-Support bis 31.12.2027"
        return {"level": "ok", "label": f"Aktuell ({ver})", "note": note}
    if (maj, min_) == (8, 2):
        return {"level": "warn", "label": f"Bald EOL ({ver})", "note": "Security-Support endet am 31.12.2026"}
    return {"level": "err", "label": f"EOL ({ver})", "note": "Keine Sicherheitsupdates mehr – sofort updaten"}


def evaluate_mysql(ver: Optional[str], detected_product: Optional[str] = None) -> Dict[str, str]:
    """Bewertet MySQL-/MariaDB-Versionen (Stand: Dezember 2026)."""
    if not ver:
        if detected_product:
            return {
                "level": "unknown",
                "label": f"{detected_product} (Version verborgen)",
                "note": "Nicht über HTTP exponiert – im Backend prüfen",
            }
        return {
            "level": "unknown",
            "label": "Nicht exponiert",
            "note": "Datenbank-Version nicht öffentlich sichtbar (Backend prüfen)",
        }
    t = parse_version_tuple(ver)
    if not t:
        return {"level": "unknown", "label": str(ver), "note": "Version nicht auswertbar"}
    maj, min_ = t[0], t[1]
    if detected_product and "mariadb" in detected_product.lower():
        if (maj, min_) >= (11, 4) or (maj, min_) == (10, 11):
            return {"level": "ok", "label": f"Aktuell ({ver})", "note": "MariaDB LTS / unterstützt"}
        if (maj, min_) >= (10, 6):
            return {"level": "warn", "label": f"Bald EOL ({ver})", "note": "Upgrade auf 11.4 LTS prüfen"}
        return {"level": "err", "label": f"EOL ({ver})", "note": "MariaDB nicht mehr unterstützt"}
    # Oracle MySQL
    if (maj, min_) >= (8, 4):
        if (maj, min_) in ((8, 4), (9, 7)):
            return {"level": "ok", "label": f"Aktuell LTS ({ver})", "note": "MySQL LTS unterstützt"}
        return {"level": "warn", "label": f"Innovation ({ver})", "note": "Kein LTS – regelmäßig patchen / auf LTS wechseln"}
    if (maj, min_) == (8, 0):
        return {"level": "err", "label": f"EOL ({ver})", "note": "MySQL 8.0 EOL seit April 2026 – auf 8.4 LTS wechseln"}
    return {"level": "err", "label": f"EOL ({ver})", "note": "MySQL veraltet – keine Sicherheitsupdates"}


def evaluate_cms(cms: Optional[str], ver: Optional[str]) -> Dict[str, str]:
    """Bewertet CMS-Versionen (Stand: Dezember 2026)."""
    if not cms or cms in ("-", "Keine Inhalte"):
        return {"level": "unknown", "label": "-", "note": "Kein CMS erkannt"}
    if not ver:
        return {"level": "unknown", "label": "Version verborgen", "note": "Im CMS-Backend prüfen"}
    t = parse_version_tuple(ver)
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


def load_html_data(html_path: Path) -> Tuple[str, List[Dict[str, Any]], re.Match]:
    text = html_path.read_text(encoding="utf-8")
    match = re.search(r"(const\s+DATA\s*=\s*)(\[.*?\])(\s*;)", text, re.S)
    if not match:
        raise ValueError(f"Konnte 'const DATA = [...];' in {html_path} nicht finden.")
    data = json.loads(match.group(2))
    return text, data, match


def load_active_domains_from_excel(xlsx_path: Path) -> List[str]:
    """Liest alle aktiven Domains inkl. Subdomains aus Domainuebersicht_2026_aktualisiert.xlsx."""
    xl = pd.ExcelFile(xlsx_path, engine="openpyxl")
    domains: List[str] = []
    seen = set()

    for sheet in xl.sheet_names:
        df = pd.read_excel(xlsx_path, sheet_name=sheet, engine="openpyxl")
        if df.empty:
            continue

        col_map = {str(c).strip().lower(): c for c in df.columns}
        subdomain_col = col_map.get("subdomain")
        domain_col = col_map.get("domain") or col_map.get("domain / subdomain") or col_map.get("url")
        status_col = None
        for lk, orig in col_map.items():
            if "status" in lk:
                status_col = orig
                break

        if not domain_col and not subdomain_col:
            continue

        for _, row in df.iterrows():
            status = str(row.get(status_col, "")).strip().upper() if status_col else "AKTIV"
            if status_col and "AKTIV" not in status:
                continue

            raw_sub = str(row.get(subdomain_col, "")).replace("\xa0", " ").strip() if subdomain_col else ""
            raw_dom = str(row.get(domain_col, "")).replace("\xa0", " ").strip() if domain_col else ""
            if raw_sub and raw_sub.lower() != "nan" and raw_sub != "-":
                raw_target = raw_sub
            else:
                raw_target = raw_dom

            if not raw_target or raw_target.lower() == "nan" or raw_target == "-":
                continue

            clean = re.sub(r"^https?://", "", raw_target, flags=re.I).split("/")[0].strip().lower()
            if clean and clean not in seen:
                seen.add(clean)
                domains.append(clean)

    return domains


def load_active_domains_from_html(data: List[Dict[str, Any]]) -> List[str]:
    domains: List[str] = []
    seen = set()
    for row in data:
        status = str(row.get("status", "")).upper()
        if "AKTIV" not in status:
            continue
        d = str(row.get("domain", "")).strip().lower()
        if d and d not in seen:
            seen.add(d)
            domains.append(d)
    return domains


def classify_error(exc: Exception) -> str:
    msg = str(exc)
    low = msg.lower()
    if isinstance(exc, requests.exceptions.SSLError) or "ssl" in low or "certificate" in low:
        return "SSL/TLS"
    if isinstance(exc, requests.exceptions.Timeout) or "timed out" in low or "timeout" in low:
        return "Timeout"
    if (
        isinstance(exc, socket.gaierror)
        or "name or service not known" in low
        or "nodename nor servname" in low
        or "temporary failure in name resolution" in low
        or "failed to resolve" in low
        or "getaddrinfo failed" in low
    ):
        return "DNS"
    if isinstance(exc, requests.exceptions.ConnectionError):
        return "Verbindung"
    return type(exc).__name__


def fetch_with_fallback(domain: str, timeout: int = 12) -> Dict[str, Any]:
    attempts = [
        ("https", f"https://{domain}", True, "none"),
        ("https_insecure", f"https://{domain}", False, "ssl_unverified"),
        ("http", f"http://{domain}", False, "http"),
    ]

    last_err: Optional[str] = None
    last_err_kind: Optional[str] = None
    ssl_valid: Optional[bool] = None
    saw_ssl_error = False

    session = requests.Session()
    session.headers.update(HEADERS)

    for step, url, verify, fallback_label in attempts:
        if step == "https_insecure" and not saw_ssl_error:
            continue
        if step == "http" and last_err_kind == "DNS":
            continue

        try:
            resp = session.get(url, timeout=timeout, verify=verify, allow_redirects=True)
            if step == "https":
                ssl_valid = True
            elif step == "https_insecure":
                ssl_valid = False
            elif step == "http":
                ssl_valid = False if saw_ssl_error else None

            return {
                "ok": True,
                "session": session,
                "response": resp,
                "requested_url": url,
                "final_url": resp.url,
                "http_status": resp.status_code,
                "ssl_valid": ssl_valid,
                "fallback_used": fallback_label,
                "error": None,
                "error_kind": None,
            }
        except Exception as exc:
            kind = classify_error(exc)
            if kind == "SSL/TLS":
                saw_ssl_error = True
                ssl_valid = False
            last_err = f"{kind}: {str(exc)[:220]}"
            last_err_kind = kind

    return {
        "ok": False,
        "session": None,
        "response": None,
        "requested_url": f"https://{domain}",
        "final_url": None,
        "http_status": None,
        "ssl_valid": ssl_valid,
        "fallback_used": "failed",
        "error": last_err,
        "error_kind": last_err_kind or "Unbekannt",
    }


def merge_tech(tech_map: Dict[str, Dict[str, Any]], name: str, category: str, version: str = "", source: str = "header/meta"):
    key = name.lower()
    if key not in tech_map:
        tech_map[key] = {
            "name": name,
            "categories": [category] if category else [],
            "versions": [version] if version else [],
            "source": source,
        }
    else:
        entry = tech_map[key]
        if category and category not in entry["categories"]:
            entry["categories"].append(category)
        if version and version not in entry["versions"]:
            entry["versions"].append(version)


def detect_wp_plugins_and_themes(html: str) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
    """Erkennt WordPress-Plugins und -Themes anhand von wp-content-Pfaden im HTML."""
    plugins: Dict[str, Dict[str, str]] = {}
    themes: Dict[str, Dict[str, str]] = {}

    if not html:
        return [], []

    # wp-content/plugins/<slug>/...?ver=X.Y.Z
    for m in re.finditer(r"/wp-content/plugins/([A-Za-z0-9._-]+)/[^\"'\s<>)]*", html, flags=re.I):
        slug = m.group(1).lower()
        if slug in ("cache", "uploads"):
            continue
        url_part = m.group(0)
        vm = re.search(r"[?&]ver=([0-9][0-9A-Za-z._-]*)", url_part)
        ver = vm.group(1) if vm else ""
        if slug not in plugins:
            plugins[slug] = {
                "slug": slug,
                "name": PLUGIN_DISPLAY_NAMES.get(slug, slug.replace("-", " ").title()),
                "version": ver,
                "type": "wordpress-plugin",
            }
        elif ver and not plugins[slug]["version"]:
            plugins[slug]["version"] = ver

    # wp-content/themes/<slug>/...?ver=X.Y.Z
    for m in re.finditer(r"/wp-content/themes/([A-Za-z0-9._-]+)/[^\"'\s<>)]*", html, flags=re.I):
        slug = m.group(1).lower()
        url_part = m.group(0)
        vm = re.search(r"[?&]ver=([0-9][0-9A-Za-z._-]*)", url_part)
        ver = vm.group(1) if vm else ""
        if slug not in themes:
            themes[slug] = {
                "slug": slug,
                "name": slug.replace("-", " ").title() if slug != "divi" else "Divi (Elegant Themes)",
                "version": ver,
                "type": "wordpress-theme",
            }
        elif ver and not themes[slug]["version"]:
            themes[slug]["version"] = ver

    return sorted(plugins.values(), key=lambda x: x["name"].lower()), sorted(themes.values(), key=lambda x: x["name"].lower())


def detect_cms_version_exact(
    cms_name: Optional[str],
    html: str,
    final_url: str,
    session: Optional[requests.Session],
    verify: bool,
) -> Optional[str]:
    """Extrahiert möglichst exakt die CMS-Version (meta generator, wp-includes, /feed/)."""
    if not cms_name:
        return None
    low_cms = cms_name.lower()

    # 1) Meta generator tag
    gen_match = re.search(
        r'<meta[^>]+name=["\']generator["\'][^>]+content=["\']([^"\']+)["\']',
        html or "",
        flags=re.I,
    )
    if gen_match:
        gen = gen_match.group(1).strip()
        vm = re.search(r"(\d+\.\d+(?:\.\d+)?)", gen)
        if vm and (low_cms in gen.lower() or "wordpress" in gen.lower() or "joomla" in gen.lower() or "contao" in gen.lower()):
            return vm.group(1)

    if "wordpress" in low_cms:
        # 2) wp-includes asset version (zuverlässiger als allgemeine ?ver= Params!)
        for pattern in (
            r"/wp-includes/css/dist/block-library/style(?:\.min)?\.css\?ver=([0-9]+\.[0-9]+(?:\.[0-9]+)?)",
            r"/wp-includes/js/wp-emoji-release\.min\.js\?ver=([0-9]+\.[0-9]+(?:\.[0-9]+)?)",
            r"/wp-includes/js/wp-embed\.min\.js\?ver=([0-9]+\.[0-9]+(?:\.[0-9]+)?)",
        ):
            m = re.search(pattern, html or "", flags=re.I)
            if m:
                return m.group(1)

        # 3) /feed/ prüfen (RSS <generator>https://wordpress.org/?v=X.Y.Z</generator>)
        if session and final_url:
            try:
                base = re.match(r"https?://[^/]+", final_url)
                if base:
                    fr = session.get(base.group(0) + "/feed/", timeout=5, verify=verify, allow_redirects=True)
                    if fr.status_code == 200 and fr.text:
                        gm = re.search(r"<generator>[^<]*wordpress\.org/\?v=([0-9]+\.[0-9]+(?:\.[0-9]+)?)", fr.text, flags=re.I)
                        if gm:
                            return gm.group(1)
            except Exception:
                pass

    return None


def detect_db_leak(headers: Dict[str, str], html: str) -> Tuple[Optional[str], Optional[str]]:
    """Sucht nach exponierten MySQL-/MariaDB-Versionsangaben in Headern/HTML."""
    blob = " ".join(f"{k}: {v}" for k, v in headers.items()) + "\n" + (html[:20000] if html else "")
    for pat, prod in (
        (r"MariaDB[/\s-]?(\d+\.\d+\.\d+)", "MariaDB"),
        (r"MySQL[/\s-]?(\d+\.\d+\.\d+)", "MySQL"),
    ):
        m = re.search(pat, blob, flags=re.I)
        if m:
            return prod, m.group(1)
    return None, None


def format_reachability(fetch_res: Dict[str, Any]) -> str:
    if not fetch_res["ok"]:
        return f"FEHLER ({fetch_res['error_kind']})"
    code = fetch_res["http_status"]
    fb = fetch_res["fallback_used"]
    if 200 <= code < 400:
        if fb == "ssl_unverified":
            return f"OK ({code}, SSL-Fallback)"
        if fb == "http":
            return f"OK ({code}, HTTP-Fallback)"
        return f"OK ({code})"
    if code == 405:
        return f"HINWEIS ({code})"
    return f"FEHLER ({code})"


def scan_domain(domain: str, wappalyzer: Wappalyzer, timeout: int = 12) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fetch_res = fetch_with_fallback(domain, timeout=timeout)

    result: Dict[str, Any] = {
        "domain": domain,
        "scan_timestamp": ts,
        "requested_url": fetch_res["requested_url"],
        "final_url": fetch_res["final_url"],
        "http_status": fetch_res["http_status"],
        "ssl_valid": fetch_res["ssl_valid"],
        "fallback_used": fetch_res["fallback_used"],
        "erreichbarkeit_scan": format_reachability(fetch_res),
        "error": fetch_res["error"],
        "error_kind": fetch_res["error_kind"],
        "server_header": None,
        "x_powered_by": None,
        "php_version_detected": None,
        "php_status": evaluate_php(None),
        "mysql_product": None,
        "mysql_version_detected": None,
        "mysql_status": evaluate_mysql(None),
        "cms_detected": None,
        "cms_version_detected": None,
        "cms_status": evaluate_cms(None, None),
        "wp_plugins": [],
        "wp_themes": [],
        "other_plugins": [],
        "technologies": [],
    }

    if not fetch_res["ok"] or fetch_res["response"] is None:
        return result

    resp: requests.Response = fetch_res["response"]
    session: Optional[requests.Session] = fetch_res.get("session")
    verify_flag = fetch_res["fallback_used"] == "none"
    headers = {str(k): str(v) for k, v in resp.headers.items()}
    low_headers = {k.lower(): v for k, v in headers.items()}
    result["server_header"] = low_headers.get("server")
    result["x_powered_by"] = low_headers.get("x-powered-by")

    html = resp.text or ""
    tech_map: Dict[str, Dict[str, Any]] = {}

    try:
        webpage = WebPage(resp.url, html, headers)
        raw = wappalyzer.analyze_with_versions_and_categories(webpage)
        for name, info in sorted(raw.items(), key=lambda kv: kv[0].lower()):
            cats = info.get("categories") or []
            vers = info.get("versions") or []
            tech_map[name.lower()] = {
                "name": name,
                "categories": list(cats),
                "versions": list(vers),
                "source": "wappalyzer",
            }
    except Exception as exc:
        result["error"] = f"Wappalyzer-Analysefehler: {exc}"

    # Server & X-Powered-By IMMER in tech_map zusammenführen (nicht überspringen!)
    server = low_headers.get("server", "").strip()
    if server:
        m = re.match(r"([A-Za-z0-9._-]+)(?:/([0-9][A-Za-z0-9._-]*))?", server)
        if m:
            merge_tech(tech_map, m.group(1), "Web servers", m.group(2) or "", "header")

    x_powered = low_headers.get("x-powered-by", "").strip()
    php_ver: Optional[str] = None
    if x_powered:
        m_php = re.search(r"PHP/([0-9]+(?:\.[0-9]+)+)", x_powered, flags=re.I)
        if m_php:
            php_ver = m_php.group(1)
            merge_tech(tech_map, "PHP", "Programming languages", php_ver, "header")
        elif "plesk" in x_powered.lower():
            merge_tech(tech_map, "Plesk", "Web servers", "", "header")

    if not php_ver and "php" in tech_map and tech_map["php"]["versions"]:
        php_ver = tech_map["php"]["versions"][0]

    result["php_version_detected"] = php_ver
    result["php_status"] = evaluate_php(php_ver)

    # MySQL / MariaDB Version (falls überhaupt öffentlich exponiert)
    db_prod, db_ver = detect_db_leak(headers, html)
    if not db_prod:
        if "mariadb" in tech_map:
            db_prod = "MariaDB"
            db_ver = tech_map["mariadb"]["versions"][0] if tech_map["mariadb"]["versions"] else None
        elif "mysql" in tech_map:
            db_prod = "MySQL"
            db_ver = tech_map["mysql"]["versions"][0] if tech_map["mysql"]["versions"] else None
    else:
        merge_tech(tech_map, db_prod, "Databases", db_ver or "", "header/body")

    result["mysql_product"] = db_prod
    result["mysql_version_detected"] = db_ver
    result["mysql_status"] = evaluate_mysql(db_ver, db_prod)

    # CMS-Erkennung & exakte Version
    cms_detected = None
    for cand in ("wordpress", "contao", "joomla", "typo3", "drupal"):
        if cand in tech_map:
            cms_detected = tech_map[cand]["name"]
            break
    if not cms_detected and "/wp-content/" in html.lower():
        cms_detected = "WordPress"
        merge_tech(tech_map, "WordPress", "CMS", "", "html")

    cms_ver = detect_cms_version_exact(cms_detected, html, resp.url, session, verify_flag)
    if cms_detected and cms_ver:
        merge_tech(tech_map, cms_detected, "CMS", cms_ver, "meta/feed")
        # Entferne unzuverlässige Mehrfach-Versionen nur im CMS-Status
    elif cms_detected and cms_detected.lower() in tech_map and len(tech_map[cms_detected.lower()]["versions"]) == 1:
        cms_ver = tech_map[cms_detected.lower()]["versions"][0]

    result["cms_detected"] = cms_detected
    result["cms_version_detected"] = cms_ver
    result["cms_status"] = evaluate_cms(cms_detected, cms_ver)

    # WordPress Plugins & Themes
    wp_plugins, wp_themes = detect_wp_plugins_and_themes(html)
    result["wp_plugins"] = wp_plugins
    result["wp_themes"] = wp_themes

    # Andere Plugins / Erweiterungen aus Wappalyzer markieren
    plugin_cats = {"wordpress plugins", "ecommerce", "analytics", "tag managers", "cookie compliance", "widgets", "marketing automation", "live chat"}
    other_plugins: List[Dict[str, Any]] = []
    wp_slug_names = {p["name"].lower() for p in wp_plugins}
    for entry in tech_map.values():
        low_cats = {c.lower() for c in entry.get("categories", [])}
        if low_cats & plugin_cats and entry["name"].lower() not in wp_slug_names:
            other_plugins.append(
                {
                    "name": entry["name"],
                    "categories": entry["categories"],
                    "versions": entry["versions"],
                    "type": "other-plugin",
                }
            )
    result["other_plugins"] = sorted(other_plugins, key=lambda x: x["name"].lower())

    result["technologies"] = sorted(tech_map.values(), key=lambda x: x["name"].lower())
    return result


def build_updated_html(
    html_text: str,
    data: List[Dict[str, Any]],
    match: re.Match,
    scan_map: Dict[str, Dict[str, Any]],
    scan_date_label: str,
) -> str:
    for row in data:
        dom = str(row.get("domain", "")).strip().lower()
        if dom in scan_map:
            s = scan_map[dom]
            row["tech_scan"] = s
            row["erreichbarkeit"] = s["erreichbarkeit_scan"]
            if s.get("php_version_detected"):
                row["php_version"] = s["php_version_detected"]
            if s.get("cms_version_detected"):
                row["cms_version"] = s["cms_version_detected"]

    new_data_json = json.dumps(data, ensure_ascii=False)
    updated = html_text[: match.start()] + match.group(1) + new_data_json + match.group(3) + html_text[match.end() :]

    extra_css = """
        .modal { max-width: 620px; max-height: 90vh; display: flex; flex-direction: column; }
        .modal-body { overflow-y: auto; }
        .tech-pill-count {
            font-size: 0.68rem;
            background: rgba(15, 118, 110, 0.14);
            color: var(--accent);
            border-radius: 999px;
            padding: 0.05rem 0.38rem;
            margin-left: 0.15rem;
            font-weight: 700;
        }
        .cms-btn.scan-only {
            background: #f1f5f9;
            color: #334155;
            border-color: #cbd5e1;
        }
        .cms-btn.scan-only:hover {
            background: var(--navy);
            color: #fff;
        }
        .cms-btn.cms-warn {
            background: var(--warn-bg);
            color: var(--warn-text);
            border-color: #fcd34d;
        }
        .cms-btn.cms-warn:hover {
            background: #f59e0b;
            color: #fff;
            border-color: #f59e0b;
        }
        .cms-btn.cms-err {
            background: var(--err-bg);
            color: var(--err-text);
            border-color: #fca5a5;
        }
        .cms-btn.cms-err:hover {
            background: #dc2626;
            color: #fff;
            border-color: #dc2626;
        }
        .cms-btn.cms-warn .tech-pill-count,
        .cms-btn.cms-err .tech-pill-count {
            background: rgba(0, 0, 0, 0.08);
            color: inherit;
        }
        .b-neutral { background: var(--grey-bg); color: var(--grey-text); }
        .b-plugin { background: #dbeafe; color: #1e40af; }
        .b-other-plugin { background: #fef3c7; color: #92400e; }
        .b-theme { background: #f3e8ff; color: #6b21a8; }
        .ver-stack { display: flex; flex-direction: column; gap: 0.22rem; align-items: flex-start; }
        .ver-note { font-size: 0.72rem; color: var(--muted); }
        .ver-row-wrap { display: flex; flex-direction: column; gap: 0.1rem; }
        .scan-meta-url {
            font-size: 0.76rem;
            color: var(--muted);
            word-break: break-all;
            margin-top: 0.15rem;
        }
        .scan-error-box {
            background: var(--err-bg);
            color: var(--err-text);
            border-radius: 6px;
            padding: 0.55rem 0.7rem;
            font-size: 0.79rem;
            margin-top: 0.45rem;
            word-break: break-word;
        }
        .tech-empty {
            font-size: 0.82rem;
            color: var(--muted);
            font-style: italic;
            padding: 0.25rem 0;
        }
        .plugin-chip-list {
            display: flex;
            flex-wrap: wrap;
            gap: 0.32rem;
            margin-top: 0.25rem;
        }
        .plugin-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.25rem;
            padding: 0.18rem 0.5rem;
            border-radius: 6px;
            font-size: 0.75rem;
            font-weight: 600;
        }
        .plugin-chip.wp { background: #dbeafe; color: #1e40af; border: 1px solid #bfdbfe; }
        .plugin-chip.other { background: #fef3c7; color: #92400e; border: 1px solid #fde68a; }
        .plugin-chip.theme { background: #f3e8ff; color: #6b21a8; border: 1px solid #e9d5ff; }
        .plugin-chip .pver { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.69rem; opacity: 0.85; }
"""
    updated = updated.replace("</style>", extra_css + "    </style>", 1)

    updated = updated.replace(
        "<th>CMS &amp; Tech</th>\n                    <th>Hoster</th>",
        "<th>CMS &amp; Version</th>\n                    <th>Hoster</th>",
    )
    updated = updated.replace("Registrierung (NS)", "Register")
    updated = updated.replace("<span>Datenstand: 12/2026</span>", f"<span>Datenstand: {scan_date_label}</span>")

    old_cms_cell = """function cmsCell(r, idx) {
    if (!r.cms || r.cms === "-" || r.cms === "Keine Inhalte") {
        return `<span class="dash">-</span>`;
    }
    return `<button class="cms-btn" onclick="openTechModal(${idx})" title="Technologie-Details anzeigen">&#9432; ${r.cms}</button>`;
}"""

    new_cms_cell = """function escapeHtml(str) {
    return String(str ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function levelBadge(statusObj, fallbackText) {
    if (!statusObj) return `<span class="badge b-neutral">${escapeHtml(fallbackText || "-")}</span>`;
    const cls = statusObj.level === "ok" ? "b-ok" : statusObj.level === "warn" ? "b-warn" : statusObj.level === "err" ? "b-err" : "b-neutral";
    return `<span class="badge ${cls}" title="${escapeHtml(statusObj.note || "")}">${escapeHtml(statusObj.label || "-")}</span>`;
}

function cmsCell(r, idx) {
    const scan = r.tech_scan;
    const techCount = scan && Array.isArray(scan.technologies) ? scan.technologies.length : 0;
    const hasCms = r.cms && r.cms !== "-" && r.cms !== "Keine Inhalte";
    const cmsLabel = hasCms ? r.cms : (scan && scan.cms_detected ? scan.cms_detected : "");
    const cmsSt = scan && scan.cms_status ? scan.cms_status : null;
    const phpSt = scan && scan.php_status ? scan.php_status : null;
    const mysqlSt = scan && scan.mysql_status ? scan.mysql_status : null;
    const checks = [
        { name: cmsLabel || "CMS", st: cmsSt },
        { name: "PHP", st: phpSt },
        { name: "MySQL", st: mysqlSt }
    ];
    let worstLevel = "";
    const tipParts = [];
    checks.forEach(c => {
        if (!c.st || !c.st.level || c.st.level === "unknown") return;
        if (c.st.level === "err") worstLevel = "err";
        else if (c.st.level === "warn" && worstLevel !== "err") worstLevel = "warn";
        if (c.st.label && c.st.label !== "-") {
            tipParts.push(`${c.name}: ${c.st.label}`);
        }
    });
    const stateCls = worstLevel === "err" ? " cms-err" : worstLevel === "warn" ? " cms-warn" : "";
    const tip = tipParts.length
        ? tipParts.join(" | ")
        : "Wappalyzer- & Versions-Details anzeigen";
    if (!cmsLabel && !scan) {
        return `<span class="dash">-</span>`;
    }
    if (cmsLabel) {
        return `<button class="cms-btn${stateCls}" onclick="openTechModal(${idx})" title="${escapeHtml(tip)}">${escapeHtml(cmsLabel)}</button>`;
    }
    const label = techCount ? `${techCount} Tech` : "Scan-Info";
    return `<button class="cms-btn scan-only${stateCls}" onclick="openTechModal(${idx})" title="${escapeHtml(tip)}">${label}</button>`;
}"""

    if old_cms_cell in updated:
        updated = updated.replace(old_cms_cell, new_cms_cell, 1)

    old_modal_fn = re.search(r"function openTechModal\(idx\)\s*\{.*?\n\}", updated, re.S)
    new_modal_fn = """function openTechModal(idx) {
    const r = window._CURRENT_FILTERED[idx];
    if (!r) return;
    const scan = r.tech_scan || null;
    document.getElementById("m-domain").textContent = r.domain;
    document.getElementById("m-firma").textContent = r.firma;
    document.getElementById("m-link").href = (scan && scan.final_url) ? scan.final_url : r.url;

    let versionHealthHtml = "";
    if (scan) {
        const phpSt = scan.php_status || { level: "unknown", label: "Nicht exponiert", note: "" };
        const mysqlSt = scan.mysql_status || { level: "unknown", label: "Nicht exponiert", note: "" };
        const cmsSt = scan.cms_status || { level: "unknown", label: "Version verborgen", note: "" };
        const cmsName = scan.cms_detected || (r.cms && r.cms !== "-" ? r.cms : "CMS");
        versionHealthHtml = `
            <div class="tech-group">
                <div class="tech-group-title">Versionsprüfung (Ampel: Grün / Gelb / Rot)</div>
                <div class="tech-row">
                    <div class="ver-row-wrap"><span class="tech-name">PHP</span><span class="ver-note">${escapeHtml(phpSt.note || "")}</span></div>
                    ${levelBadge(phpSt)}
                </div>
                <div class="tech-row">
                    <div class="ver-row-wrap"><span class="tech-name">MySQL / Datenbank</span><span class="ver-note">${escapeHtml(mysqlSt.note || "")}</span></div>
                    ${levelBadge(mysqlSt)}
                </div>
                <div class="tech-row">
                    <div class="ver-row-wrap"><span class="tech-name">${escapeHtml(cmsName)}</span><span class="ver-note">${escapeHtml(cmsSt.note || "")}</span></div>
                    ${levelBadge(cmsSt)}
                </div>
            </div>
        `;
    }

    let pluginsHtml = "";
    if (scan) {
        const wpPlugins = scan.wp_plugins || [];
        const wpThemes = scan.wp_themes || [];
        const otherPlugins = scan.other_plugins || [];
        if (wpPlugins.length || wpThemes.length || otherPlugins.length) {
            const wpChips = wpPlugins.map(p =>
                `<span class="plugin-chip wp">${escapeHtml(p.name)}${p.version ? ` <span class="pver">v${escapeHtml(p.version)}</span>` : ""}</span>`
            ).join("");
            const themeChips = wpThemes.map(t =>
                `<span class="plugin-chip theme">Theme: ${escapeHtml(t.name)}${t.version ? ` <span class="pver">v${escapeHtml(t.version)}</span>` : ""}</span>`
            ).join("");
            const otherChips = otherPlugins.map(p =>
                `<span class="plugin-chip other">${escapeHtml(p.name)}${(p.versions && p.versions.length) ? ` <span class="pver">v${escapeHtml(p.versions.join(", "))}</span>` : ""}</span>`
            ).join("");
            pluginsHtml = `
                <div class="tech-group">
                    <div class="tech-group-title">Plugins &amp; Themes (markiert)</div>
                    ${wpPlugins.length ? `<div class="ver-note" style="margin-top:0.2rem"><strong>WordPress-Plugins (${wpPlugins.length}):</strong></div><div class="plugin-chip-list">${wpChips}</div>` : ""}
                    ${wpThemes.length ? `<div class="ver-note" style="margin-top:0.5rem"><strong>Themes (${wpThemes.length}):</strong></div><div class="plugin-chip-list">${themeChips}</div>` : ""}
                    ${otherPlugins.length ? `<div class="ver-note" style="margin-top:0.5rem"><strong>Andere Plugins / Erweiterungen (${otherPlugins.length}):</strong></div><div class="plugin-chip-list">${otherChips}</div>` : ""}
                </div>
            `;
        }
    }

    let wappalyzerHtml = "";
    if (scan && Array.isArray(scan.technologies) && scan.technologies.length > 0) {
        const groups = {};
        scan.technologies.forEach(t => {
            const cats = (t.categories && t.categories.length) ? t.categories : ["Sonstige"];
            cats.forEach(cat => {
                if (!groups[cat]) groups[cat] = [];
                groups[cat].push(t);
            });
        });
        wappalyzerHtml = Object.keys(groups).sort((a, b) => a.localeCompare(b, "de")).map(cat => {
            const rows = groups[cat].map(t => {
                const ver = (t.versions && t.versions.length) ? t.versions.join(", ") : "erkannt";
                return `<div class="tech-row"><span class="tech-name">${escapeHtml(t.name)}</span><span class="tech-ver">${escapeHtml(ver)}</span></div>`;
            }).join("");
            return `<div class="tech-group"><div class="tech-group-title">${escapeHtml(cat)}</div>${rows}</div>`;
        }).join("");
    } else if (scan) {
        wappalyzerHtml = `<div class="tech-group"><div class="tech-group-title">Wappalyzer-Erkennung</div><div class="tech-empty">Keine Technologien automatisch erkannt.</div></div>`;
    }

    let scanInfoHtml = "";
    if (scan) {
        const fallbackLabel = {
            "none": "HTTPS (SSL gültig)",
            "ssl_unverified": "HTTPS (SSL-Fallback / verify=False)",
            "http": "HTTP-Fallback (kein HTTPS)",
            "failed": "Nicht erreichbar"
        }[scan.fallback_used] || scan.fallback_used || "-";
        const statusText = scan.http_status != null ? `HTTP ${scan.http_status}` : "Kein HTTP-Status";
        const errBox = scan.error ? `<div class="scan-error-box">${escapeHtml(scan.error)}</div>` : "";
        const finalUrlHtml = scan.final_url ? `<div class="scan-meta-url">Ziel-URL: ${escapeHtml(scan.final_url)}</div>` : "";
        scanInfoHtml = `
            <div class="tech-group">
                <div class="tech-group-title">Live-Tech-Scan</div>
                <div class="tech-row">
                    <span class="tech-name">HTTP-Status</span>
                    <span class="tech-ver">${escapeHtml(statusText)}</span>
                </div>
                <div class="tech-row">
                    <span class="tech-name">Verbindung / Fallback</span>
                    <span class="tech-ver">${escapeHtml(fallbackLabel)}</span>
                </div>
                ${scan.server_header ? `<div class="tech-row"><span class="tech-name">Server-Header</span><span class="tech-ver">${escapeHtml(scan.server_header)}</span></div>` : ""}
                ${scan.x_powered_by ? `<div class="tech-row"><span class="tech-name">X-Powered-By</span><span class="tech-ver">${escapeHtml(scan.x_powered_by)}</span></div>` : ""}
                ${finalUrlHtml}
                ${errBox}
            </div>
        `;
    }

    const body = `
        ${versionHealthHtml}
        ${pluginsHtml}
        ${scanInfoHtml}
        ${wappalyzerHtml}
        <div class="tech-group">
            <div class="tech-group-title">Bestandsdaten (Übersicht)</div>
            <div class="tech-row">
                <span class="tech-name">Hoster</span>
                <span class="tech-ver">${escapeHtml(r.hoster || "-")}</span>
            </div>
            <div class="tech-row">
                <span class="tech-name">Erreichbarkeit</span>
                <span>${reachBadge(r.erreichbarkeit)}</span>
            </div>
            <div class="tech-row">
                <span class="tech-name">Register</span>
                <span>${regBadge(r.registrierung)}</span>
            </div>
        </div>
    `;
    document.getElementById("m-body").innerHTML = body;
    document.getElementById("tech-modal").classList.add("open");
}"""

    if old_modal_fn:
        updated = updated[: old_modal_fn.start()] + new_modal_fn + updated[old_modal_fn.end() :]

    return updated


def main():
    parser = argparse.ArgumentParser(description="Automatisierter Wappalyzer-Tech-Scan mit Versions-Ampel & Plugin-Erkennung")
    parser.add_argument("--xlsx", default="upload/58b672ec-cb23-46b0-9593-8d89d1aede19/Domainuebersicht_2026_aktualisiert.xlsx", help="Pfad zur Excel-Datei")
    parser.add_argument("--html", default="upload/14fa2886-e677-4b5a-b4c7-48ccab1e2c6d/domainuebersicht_2026_interaktiv_v3(1).html", help="Pfad zur Eingabe-HTML")
    parser.add_argument("--out-json", default="tech_scan_results.json", help="Pfad zur Ausgabe-JSON")
    parser.add_argument("--out-html", default="domainuebersicht_2026_interaktiv_v3.html", help="Pfad zur aktualisierten HTML")
    parser.add_argument("--workers", type=int, default=8, help="Anzahl paralleler Threads")
    parser.add_argument("--timeout", type=int, default=12, help="HTTP-Timeout in Sekunden")
    args = parser.parse_args()

    html_path = Path(args.html)
    if not html_path.exists():
        raise FileNotFoundError(f"HTML-Datei nicht gefunden: {html_path}")
    html_text, data, match = load_html_data(html_path)

    xlsx_path = Path(args.xlsx)
    if xlsx_path.exists():
        source = f"Excel ({xlsx_path})"
        active_domains = load_active_domains_from_excel(xlsx_path)
    else:
        source = f"HTML-Fallback ({html_path})"
        active_domains = load_active_domains_from_html(data)

    print(f"Quelle: {source}")
    print(f"Aktive eindeutige Domains zum Scannen: {len(active_domains)}")

    print("Initialisiere Wappalyzer ...")
    wappalyzer = Wappalyzer.latest()

    results: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        future_map = {pool.submit(scan_domain, d, wappalyzer, args.timeout): d for d in active_domains}
        for i, fut in enumerate(concurrent.futures.as_completed(future_map), 1):
            d = future_map[fut]
            try:
                res = fut.result()
            except Exception as exc:
                res = {
                    "domain": d,
                    "scan_timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "http_status": None,
                    "fallback_used": "failed",
                    "erreichbarkeit_scan": f"FEHLER ({type(exc).__name__})",
                    "error": str(exc),
                    "php_status": evaluate_php(None),
                    "mysql_status": evaluate_mysql(None),
                    "cms_status": evaluate_cms(None, None),
                    "wp_plugins": [],
                    "wp_themes": [],
                    "other_plugins": [],
                    "technologies": [],
                }
            results.append(res)
            php_info = res.get("php_version_detected") or "-"
            cms_info = f"{res.get('cms_detected') or '-'} {res.get('cms_version_detected') or ''}".strip()
            wp_n = len(res.get("wp_plugins", []))
            oth_n = len(res.get("other_plugins", []))
            print(f"[{i:2d}/{len(active_domains)}] {d:<50s} | {res['erreichbarkeit_scan']:<22s} | PHP:{php_info:<7s} | CMS:{cms_info:<16s} | P:{wp_n}/{oth_n}")

    results.sort(key=lambda r: r["domain"])
    scan_map = {r["domain"]: r for r in results}

    now = datetime.now(timezone.utc)
    payload = {
        "source": source,
        "scan_timestamp": now.isoformat(timespec="seconds"),
        "lifecycle_reference_date": "2026-12-21",
        "total_domains_scanned": len(results),
        "reachable_count": sum(1 for r in results if r.get("http_status") is not None),
        "error_count": sum(1 for r in results if r.get("http_status") is None),
        "domains": scan_map,
    }

    out_json = Path(args.out_json)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"JSON gespeichert: {out_json} ({out_json.stat().st_size} Bytes)")

    updated_html = build_updated_html(html_text, data, match, scan_map, now.strftime("%d.%m.%Y"))
    out_html = Path(args.out_html)
    out_html.write_text(updated_html, encoding="utf-8")
    print(f"HTML gespeichert: {out_html} ({out_html.stat().st_size} Bytes)")


if __name__ == "__main__":
    main()
