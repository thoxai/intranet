"""Zentrale Pfade und Konstanten für das Intranet-Projekt."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("INTRANET_DATA_DIR", str(BASE_DIR / "data")))
FAVICON_PATH = Path(__file__).resolve().parent / "assets" / "favicon.png"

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


def find_data_file(filename: str) -> Path:
    """Sucht zuerst in INTRANET_DATA_DIR (Standard: ./data), sonst im Projektroot."""
    in_data = DATA_DIR / filename
    if in_data.exists():
        return in_data
    return BASE_DIR / filename
