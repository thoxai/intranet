"""Versions-Ampel (Grün / Gelb / Rot) für PHP, MySQL/MariaDB und CMS (Stand Dez. 2026)."""

import re
from typing import Dict, Optional, Tuple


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
