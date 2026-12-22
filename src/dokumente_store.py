"""Datei-Ablage (PDF, MD, DOCX, XLSX, PPTX, ZIP) mit Kategorien & automatischer Titel-Erkennung."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.config import BASE_DIR

DOKUMENTE_DIR = BASE_DIR / "dokumente"
INDEX_FILE = DOKUMENTE_DIR / "index.json"

ALLOWED_EXTS: Tuple[str, ...] = (".pdf", ".md", ".docx", ".xlsx", ".pptx", ".zip")
ALLOWED_TYPES: List[str] = ["pdf", "md", "docx", "xlsx", "pptx", "zip"]

MIME_MAP: Dict[str, str] = {
    ".pdf": "application/pdf",
    ".md": "text/markdown",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".zip": "application/zip",
}

DEFAULT_KATEGORIEN: List[str] = [
    "KI-Richtlinien und Schulungen",
    "IT & Hardware",
    "Software & Lizenzen",
    "Verträge & Mobilfunk",
    "Rechnungen & Finanzen",
    "Domains & Web",
    "Richtlinien & Datenschutz",
    "Anleitungen & Doku",
    "Sonstiges",
]

# Schlüsselwörter (kleingeschrieben) zur automatischen Kategorie-Erkennung anhand des Dateinamens / Titels
CATEGORY_KEYWORDS: Dict[str, List[str]] = {
    "KI-Richtlinien und Schulungen": [
        "ki",
        "ai",
        "chatgpt",
        "copilot",
        "gemini",
        "claude",
        "llm",
        "prompt",
        "ki-richtlinie",
        "ki-richtlinien",
        "ai-policy",
        "eu-ai-act",
        "schulung",
        "schulungen",
        "training",
        "workshop",
        "webinar",
        "kurs",
        "weiterbildung",
        "elearning",
        "e-learning",
        "unterweisung",
        "leitfaden ki",
    ],
    "IT & Hardware": [
        "hardware",
        "inventar",
        "notebook",
        "laptop",
        "thinkpad",
        "lenovo",
        "smartphone",
        "galaxy",
        "iphone",
        "drucker",
        "printer",
        "netzplan",
        "netzwerk",
        "infrastruktur",
        "switch",
        "router",
        "wlan",
        "wifi",
        "server",
        "powershell",
        "pc",
        "monitor",
        "dock",
        "mac",
        "bios",
    ],
    "Software & Lizenzen": [
        "software",
        "lizenz",
        "license",
        "docker",
        "github",
        "vscode",
        "adobe",
        "windows",
        "office",
        "microsoft",
        "enpass",
        "pdf24",
        "app",
        "update",
        "version",
        "install",
    ],
    "Verträge & Mobilfunk": [
        "vertrag",
        "verträge",
        "vertraege",
        "handyvertrag",
        "handy",
        "mobilfunk",
        "mobil",
        "tarif",
        "telekom",
        "vodafone",
        "o2",
        "sim",
        "kuendigung",
        "kündigung",
        "wartung",
        "sla",
        "rahmenvertrag",
        "leasing",
        "miete",
    ],
    "Rechnungen & Finanzen": [
        "rechnung",
        "invoice",
        "angebot",
        "beleg",
        "quittung",
        "kosten",
        "budget",
        "steuer",
        "lohn",
        "gehalt",
        "konto",
        "bank",
        "zahlung",
        "gutschrift",
        "bestellung",
    ],
    "Domains & Web": [
        "domain",
        "dns",
        "hosting",
        "hoster",
        "ssl",
        "zertifikat",
        "website",
        "webseite",
        "cms",
        "wordpress",
        "php",
        "mysql",
        "wappalyzer",
        "seo",
        "intranet",
    ],
    "Richtlinien & Datenschutz": [
        "dsgvo",
        "datenschutz",
        "richtlinie",
        "policy",
        "agb",
        "compliance",
        "sicherheit",
        "security",
        "avv",
        "tom",
        "verschwiegenheit",
        "nda",
        "notfall",
        "backup",
    ],
    "Anleitungen & Doku": [
        "anleitung",
        "doku",
        "dokumentation",
        "handbuch",
        "guide",
        "howto",
        "how-to",
        "setup",
        "hilfe",
        "faq",
        "readme",
        "protokoll",
        "notiz",
        "checkliste",
        "leitfaden",
        "konzept",
        "uebersicht",
        "übersicht",
    ],
}


def sanitize_filename(filename: str) -> str:
    """Entfernt Pfadbestandteile und unsichere Zeichen aus einem Dateinamen."""
    base = Path(str(filename).replace("\\", "/")).name.strip()
    if not base:
        return "dokument"
    stem = Path(base).stem
    ext = Path(base).suffix.lower()
    # Erlaubt Buchstaben (inkl. Umlaute), Ziffern, Punkt, Bindestrich, Unterstrich, Leerzeichen
    clean_stem = re.sub(r"[^\w\s.\-äöüÄÖÜß()]", "_", stem).strip(" .")
    clean_stem = re.sub(r"\s+", " ", clean_stem) or "dokument"
    return f"{clean_stem}{ext}"


def category_to_dirname(category: str) -> str:
    """Wandelt einen Kategorienamen in einen sicheren Unterordnernamen um."""
    s = category.strip().lower()
    s = s.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s or "sonstiges"


def detect_category_from_title(filename: str, extra_categories: Optional[List[str]] = None) -> str:
    """Erkennt die passendste Kategorie anhand des Dateinamens / Titels."""
    raw = str(filename or "").lower()
    stem = Path(raw).stem
    # Trennzeichen vereinheitlichen
    norm = re.sub(r"[_\-.,;:/\\()\[\]]+", " ", stem)
    tokens = set(norm.split())

    # Prüfe zuerst benutzerdefinierte Kategorien auf direkten Namenstreffer
    if extra_categories:
        for cat in extra_categories:
            if cat not in DEFAULT_KATEGORIEN:
                cat_norm = re.sub(r"[^a-z0-9äöüß]+", " ", cat.lower()).strip()
                if cat_norm and (cat_norm in norm or cat_norm in tokens):
                    return cat

    best_cat = "Sonstiges"
    best_score = 0
    for cat, keywords in CATEGORY_KEYWORDS.items():
        score = 0
        for kw in keywords:
            if kw in tokens:
                score += 3
            elif len(kw) >= 4 and kw in norm:
                score += 1
        if score > best_score:
            best_score = score
            best_cat = cat

    return best_cat


def format_file_size(num_bytes: int) -> str:
    size = float(max(num_bytes, 0))
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}".replace(".", ",")
        size /= 1024
    return f"{num_bytes} B"


def get_mime_type(ext: str) -> str:
    return MIME_MAP.get(ext.lower(), "application/octet-stream")


def _write_index(records: List[Dict[str, Any]]) -> None:
    DOKUMENTE_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = INDEX_FILE.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(INDEX_FILE)


def load_documents() -> List[Dict[str, Any]]:
    """Lädt den Dokumenten-Index und bereinigt nicht mehr vorhandene Dateien."""
    DOKUMENTE_DIR.mkdir(parents=True, exist_ok=True)
    records: List[Dict[str, Any]] = []
    if INDEX_FILE.exists():
        try:
            raw = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                records = [r for r in raw if isinstance(r, dict)]
        except Exception:
            records = []

    valid: List[Dict[str, Any]] = []
    dirty = False
    for r in records:
        rel_path = str(r.get("rel_path", "")).strip()
        if not rel_path:
            dirty = True
            continue
        full_path = (DOKUMENTE_DIR / rel_path).resolve()
        try:
            full_path.relative_to(DOKUMENTE_DIR.resolve())
        except ValueError:
            dirty = True
            continue
        if full_path.exists() and full_path.is_file():
            valid.append(r)
        else:
            dirty = True

    if dirty:
        _write_index(valid)

    return sorted(valid, key=lambda x: (str(x.get("kategorie", "")), str(x.get("titel", "")).lower()))


def get_all_categories(records: List[Dict[str, Any]]) -> List[str]:
    cats = list(DEFAULT_KATEGORIEN)
    for r in records:
        c = str(r.get("kategorie", "")).strip()
        if c and c not in cats:
            cats.append(c)
    return cats


def save_uploaded_document(
    filename: str,
    data_bytes: bytes,
    category: str,
    description: str = "",
) -> Dict[str, Any]:
    """Speichert eine hochgeladene Datei validiert unter data/dokumente/<kategorie>/."""
    if not data_bytes:
        raise ValueError("Die Datei ist leer.")

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise ValueError(
            f"Dateiformat '{ext or '(ohne Endung)'}' wird nicht unterstützt. Erlaubt: PDF, MD, DOCX, XLSX, PPTX, ZIP."
        )

    cat_clean = (category or "").strip() or "Sonstiges"
    cat_dir_name = category_to_dirname(cat_clean)
    target_dir = DOKUMENTE_DIR / cat_dir_name
    target_dir.mkdir(parents=True, exist_ok=True)

    # Kollisionsschutz: falls Dateiname im Ordner schon existiert, Zeitstempel anhängen
    target_path = target_dir / safe_name
    if target_path.exists():
        stem = Path(safe_name).stem
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_path = target_dir / f"{stem}_{stamp}{ext}"

    tmp_path = target_path.with_suffix(target_path.suffix + ".tmp")
    tmp_path.write_bytes(data_bytes)
    tmp_path.replace(target_path)

    rel_path = target_path.relative_to(DOKUMENTE_DIR).as_posix()
    record: Dict[str, Any] = {
        "id": uuid.uuid4().hex[:10],
        "titel": safe_name,
        "dateiname": target_path.name,
        "ext": ext,
        "kategorie": cat_clean,
        "beschreibung": description.strip(),
        "groesse": len(data_bytes),
        "rel_path": rel_path,
        "hochgeladen_am": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }

    records = load_documents()
    records.append(record)
    _write_index(records)
    return record


def read_document_bytes(record: Dict[str, Any]) -> Optional[bytes]:
    rel_path = str(record.get("rel_path", "")).strip()
    if not rel_path:
        return None
    full_path = (DOKUMENTE_DIR / rel_path).resolve()
    try:
        full_path.relative_to(DOKUMENTE_DIR.resolve())
    except ValueError:
        return None
    if not full_path.exists() or not full_path.is_file():
        return None
    return full_path.read_bytes()


def delete_document(doc_id: str) -> bool:
    records = load_documents()
    target = next((r for r in records if r.get("id") == doc_id), None)
    if target is None:
        return False

    rel_path = str(target.get("rel_path", "")).strip()
    if rel_path:
        full_path = (DOKUMENTE_DIR / rel_path).resolve()
        try:
            full_path.relative_to(DOKUMENTE_DIR.resolve())
            full_path.unlink(missing_ok=True)
        except ValueError:
            pass

    remaining = [r for r in records if r.get("id") != doc_id]
    _write_index(remaining)
    return True
