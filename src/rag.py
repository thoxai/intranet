"""Lokales RAG (Retrieval-Augmented Generation) mit Ollama-Embeddings & PostgreSQL (JSONB)."""

from __future__ import annotations

import io
import math
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

DEFAULT_EMBED_MODEL = "nomic-embed-text"
DEFAULT_EMBED_URL = "http://host.docker.internal:11434/api/embeddings"
FALLBACK_EMBED_URL = "http://localhost:11434/api/embeddings"

SUPPORTED_RAG_EXTS: Tuple[str, ...] = (".pdf", ".md", ".docx", ".xlsx", ".pptx")


def get_embed_config() -> Tuple[List[str], str]:
    """Liefert (kandidaten_urls, embedding_modell) aus Umgebungsvariablen."""
    model = os.getenv("OLLAMA_EMBED_MODEL", DEFAULT_EMBED_MODEL).strip() or DEFAULT_EMBED_MODEL
    explicit_embed = os.getenv("OLLAMA_EMBED_URL", "").strip()
    env_gen = os.getenv("OLLAMA_URL", "").strip()

    urls: List[str] = []
    if explicit_embed:
        urls.append(explicit_embed)
    if env_gen:
        derived = re.sub(r"/api/generate/?$", "/api/embeddings", env_gen.rstrip("/"))
        if derived != env_gen.rstrip("/") and derived not in urls:
            urls.append(derived)
    for fallback in (DEFAULT_EMBED_URL, FALLBACK_EMBED_URL):
        if fallback not in urls:
            urls.append(fallback)
    return urls, model


def extract_text_from_bytes(filename: str, data_bytes: bytes) -> str:
    """Extrahiert Klartext aus MD, PDF, DOCX, XLSX und PPTX."""
    ext = Path(str(filename)).suffix.lower()
    if not data_bytes or ext not in SUPPORTED_RAG_EXTS:
        return ""

    if ext == ".md":
        return data_bytes.decode("utf-8", errors="replace").strip()

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data_bytes))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        return "\n\n".join(p for p in pages if p)

    if ext == ".docx":
        from docx import Document

        doc = Document(io.BytesIO(data_bytes))
        parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_txt:
                    parts.append(row_txt)
        return "\n".join(parts)

    if ext == ".xlsx":
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(data_bytes), read_only=True, data_only=True)
        parts: List[str] = []
        try:
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                parts.append(f"Blatt: {sheet_name}")
                for row in ws.iter_rows(values_only=True):
                    vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                    if vals:
                        parts.append(" | ".join(vals))
        finally:
            wb.close()
        return "\n".join(parts)

    if ext == ".pptx":
        from pptx import Presentation

        prs = Presentation(io.BytesIO(data_bytes))
        parts = []
        for idx, slide in enumerate(prs.slides, start=1):
            slide_texts: List[str] = []
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False) and shape.text_frame:
                    t = shape.text_frame.text.strip()
                    if t:
                        slide_texts.append(t)
                if getattr(shape, "has_table", False) and shape.table:
                    for row in shape.table.rows:
                        r_txt = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                        if r_txt:
                            slide_texts.append(r_txt)
            if slide_texts:
                parts.append(f"Folie {idx}:\n" + "\n".join(slide_texts))
        return "\n\n".join(parts)

    return ""


def chunk_text(text: str, chunk_size: int = 750, overlap: int = 120) -> List[str]:
    """Zerlegt Text in überlappende Abschnitte ohne Wörter unnötig abzuschneiden."""
    cleaned = re.sub(r"\r\n?", "\n", text or "")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: List[str] = []
    start = 0
    total = len(cleaned)
    while start < total:
        end = min(start + chunk_size, total)
        if end < total:
            # Bevorzuge Absatz-, Zeilen- oder Leerzeichen-Grenze
            cut = cleaned.rfind("\n\n", start + chunk_size // 2, end)
            if cut == -1:
                cut = cleaned.rfind("\n", start + chunk_size // 2, end)
            if cut == -1:
                cut = cleaned.rfind(" ", start + chunk_size // 2, end)
            if cut > start:
                end = cut
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= total:
            break
        start = max(end - overlap, start + 1)
    return chunks


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Berechnet die Kosinus-Ähnlichkeit zweier Vektoren (ohne numpy)."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def embed_text(text: str, model_override: Optional[str] = None, timeout: float = 60.0) -> List[float]:
    """Berechnet ein Embedding über die lokale Ollama-API (`/api/embeddings`)."""
    urls, default_model = get_embed_config()
    model = (model_override or default_model).strip() or DEFAULT_EMBED_MODEL
    payload = {"model": model, "prompt": text}
    last_err = "Keine Ollama-Embedding-URL erreichbar."

    for url in urls:
        try:
            res = requests.post(url, json=payload, timeout=timeout)
            res.raise_for_status()
            data = res.json()
            emb = data.get("embedding")
            if isinstance(emb, list) and emb:
                return [float(v) for v in emb]
            last_err = f"Leeres Embedding von `{url}` (Modell `{model}`)."
        except requests.exceptions.ConnectionError as exc:
            last_err = f"Verbindung zu `{url}` fehlgeschlagen ({exc})."
        except Exception as exc:
            last_err = f"Fehler bei `{url}`: {exc}"

    raise RuntimeError(
        f"{last_err}\n"
        f"Bitte prüfen, ob das Embedding-Modell geladen ist (`ollama pull {model}`)."
    )


def index_document(record: Dict[str, Any], data_bytes: bytes) -> int:
    """Extrahiert, chunked und embedded ein Dokument und speichert die Chunks in PostgreSQL."""
    from src.db_schema import db_replace_document_chunks

    doc_id = str(record.get("id", "")).strip()
    titel = str(record.get("titel", "")).strip()
    kategorie = str(record.get("kategorie", "")).strip()
    ext = Path(titel or str(record.get("dateiname", ""))).suffix.lower()
    if not doc_id or ext not in SUPPORTED_RAG_EXTS:
        return 0

    text = extract_text_from_bytes(titel or str(record.get("dateiname", "")), data_bytes)
    chunks = chunk_text(text)
    if not chunks:
        db_replace_document_chunks(doc_id, [])
        return 0

    now_ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    rows: List[Dict[str, Any]] = []
    for idx, ch in enumerate(chunks):
        emb = embed_text(ch)
        rows.append(
            {
                "doc_id": doc_id,
                "titel": titel,
                "kategorie": kategorie,
                "chunk_index": idx,
                "chunk_text": ch,
                "embedding": emb,
                "aktualisiert_am": now_ts,
            }
        )

    db_replace_document_chunks(doc_id, rows)
    return len(rows)


def reindex_all_documents() -> Dict[str, Any]:
    """Indexiert alle unterstützten Dokumente aus dokumente/ neu."""
    from src.dokumente_store import load_documents, read_document_bytes

    docs = load_documents()
    indexed_docs = 0
    total_chunks = 0
    skipped = 0
    errors: List[str] = []

    for rec in docs:
        ext = str(rec.get("ext", "")).lower()
        if ext not in SUPPORTED_RAG_EXTS:
            skipped += 1
            continue
        data = read_document_bytes(rec)
        if not data:
            skipped += 1
            continue
        try:
            count = index_document(rec, data)
            if count > 0:
                indexed_docs += 1
                total_chunks += count
            else:
                skipped += 1
        except Exception as exc:
            errors.append(f"{rec.get('titel', '?')}: {exc}")

    return {
        "indexed_docs": indexed_docs,
        "total_chunks": total_chunks,
        "skipped": skipped,
        "errors": errors,
    }


def search_documents(
    query: str,
    top_k: int = 4,
    min_score: float = 0.25,
) -> List[Dict[str, Any]]:
    """Sucht die semantisch passendsten Textabschnitte aus PostgreSQL (`dokument_chunks`)."""
    from src.db_schema import db_load_all_document_chunks

    chunks = db_load_all_document_chunks()
    if not chunks:
        return []

    query_emb = embed_text(query)
    scored: List[Dict[str, Any]] = []
    for ch in chunks:
        emb = ch.get("embedding") or []
        score = cosine_similarity(query_emb, emb)
        if score >= min_score:
            scored.append(
                {
                    "doc_id": ch.get("doc_id", ""),
                    "titel": ch.get("titel", ""),
                    "kategorie": ch.get("kategorie", ""),
                    "chunk_index": ch.get("chunk_index", 0),
                    "chunk_text": ch.get("chunk_text", ""),
                    "score": round(score, 4),
                }
            )

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
