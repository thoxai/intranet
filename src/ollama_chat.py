"""Lokaler KI-Chat (Mistral via Ollama) in der Seitenleiste mit schreibgeschütztem Projekt-DB-Zugriff."""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Tuple

import requests
import streamlit as st

# Ausschließlich Tabellen, die zu diesem Intranet-Projekt gehören (Whitelist!)
ALLOWED_PROJECT_TABLES: Tuple[str, ...] = ("inventar", "aufgaben", "domains")

DEFAULT_OLLAMA_URL = "http://host.docker.internal:11434/api/generate"
FALLBACK_OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_OLLAMA_MODEL = "mistral"

MAX_CONTEXT_CHARS = 7000
MAX_MATCH_ROWS = 20

# Stoppwörter für die einfache Schlüsselwort-Suche in den Projekttabellen
_STOPWORDS = {
    "der", "die", "das", "ein", "eine", "einen", "einem", "einer",
    "und", "oder", "ist", "sind", "war", "wie", "was", "wer", "wo",
    "wann", "welche", "welcher", "welches", "gibt", "es", "mir", "ich",
    "wir", "uns", "auf", "in", "im", "von", "für", "mit", "zu", "zum",
    "zur", "alle", "alles", "bitte", "zeige", "liste", "sag", "sage",
    "habe", "haben", "hat", "noch", "nicht", "kein", "keine", "dem",
    "den", "des", "bei", "aus", "nach", "über", "mehr", "wenig", "viele",
}


def get_ollama_config() -> Tuple[List[str], str]:
    """Liefert (kandidaten_urls, modellname) aus Umgebungsvariablen."""
    env_url = os.getenv("OLLAMA_URL", "").strip()
    model = os.getenv("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL).strip() or DEFAULT_OLLAMA_MODEL
    urls: List[str] = []
    if env_url:
        urls.append(env_url)
    for fallback in (DEFAULT_OLLAMA_URL, FALLBACK_OLLAMA_URL):
        if fallback not in urls:
            urls.append(fallback)
    return urls, model


def _extract_keywords(question: str) -> List[str]:
    words = re.findall(r"[a-zA-Z0-9äöüÄÖÜß\-_]+", question.lower())
    return [w for w in words if len(w) >= 2 and w not in _STOPWORDS]


def _format_inventar_row(r: Any) -> str:
    gid = str(r.get("geraete_id", "")).strip()
    kat = str(r.get("kategorie", "")).strip()
    status = str(r.get("status", "")).strip()
    bes = str(r.get("besitzer", "")).strip()
    vorbes = str(r.get("vorbesitzer", "")).strip()
    if kat == "Handyvertrag":
        info = f"{r.get('anbieter', '')} {r.get('tarif', '')} {r.get('rufnummer', '')}".strip()
        extra = f"Preis:{r.get('monatspreis', '')} Ende:{r.get('vertragsende', '')} Gerät:{r.get('geraet_verknuepft', '')}"
    elif kat == "Software":
        info = f"{r.get('hersteller', '')} {r.get('modell', '')} ({r.get('bezeichnung', '')})".strip()
        extra = f"Ort:{r.get('standort', '')}"
    else:
        info = f"{r.get('hersteller', '')} {r.get('modell', '')} {r.get('bezeichnung', '')}".strip()
        extra = f"Ort:{r.get('standort', '')} S/N-ID:{r.get('seriennummer', '')} RAM:{r.get('ram_speicher', '')} OS:{r.get('betriebssystem', '')} Garantie:{r.get('garantie_bis', '')}"
    return f"- [{kat}] {gid} | {info} | Status:{status} | Besitzer:{bes or '-'} | Vorbesitzer:{vorbes or '-'} | {extra}".strip()


def _format_aufgabe_row(r: Any) -> str:
    return (
        f"- #{r.get('nr', '')} | {r.get('aufgabe', '')} | Bereich:{r.get('bereich', '')}/{r.get('unterbereich', '')} "
        f"| Status:{r.get('status', '')} | Prio:{r.get('prioritaet', '')} | Details:{str(r.get('details', ''))[:120]}"
    ).strip()


def _format_domain_row(r: Any) -> str:
    return (
        f"- {r.get('domain', '')} | Typ:{r.get('typ', '')} | Firma:{r.get('firma', '')} "
        f"| Status:{r.get('status', '')} | CMS:{r.get('cms', '')} | Hoster:{r.get('hoster', '')} | Erreichbarkeit:{r.get('erreichbarkeit', '')}"
    ).strip()


def build_project_db_context(question: str) -> Tuple[str, List[str]]:
    """
    Liest ausschließlich die diesem Projekt zugeordneten PostgreSQL-Tabellen
    (`inventar`, `aufgaben`, `domains`) schreibgeschützt aus und baut einen
    kompakten Text-Kontext passend zur Nutzerfrage.
    """
    from src.db_schema import db_load_aufgaben, db_load_domains, db_load_inventar

    keywords = _extract_keywords(question)
    q_low = question.lower()
    sections: List[str] = []
    used_tables: List[str] = []

    # --- 1. Tabelle: inventar ---
    try:
        inv_df = db_load_inventar()
        used_tables.append("inventar")
        if inv_df.empty:
            sections.append("TABELLE inventar: (leer)")
        else:
            kat_counts = inv_df["kategorie"].value_counts().to_dict()
            kat_summary = ", ".join(f"{k}: {v}" for k, v in kat_counts.items())
            lines = [f"TABELLE inventar (Gesamt: {len(inv_df)} | {kat_summary}):"]

            wants_all_hw = any(w in q_low for w in ("notebook", "laptop", "smartphone", "handy", "drucker", "hardware", "gerät", "geraet", "inventar"))
            wants_all_sw = any(w in q_low for w in ("software", "programm", "lizenz", "app"))
            wants_all_vt = any(w in q_low for w in ("vertrag", "verträge", "vertraege", "tarif", "mobilfunk", "sim", "rufnummer", "preis"))

            matched = []
            for _, r in inv_df.iterrows():
                hay = " ".join(str(v) for v in r.values).lower()
                hit = any(kw in hay for kw in keywords) if keywords else False
                if hit:
                    matched.append(r)

            if matched:
                lines.append("Passende Einträge:")
                for r in matched[:MAX_MATCH_ROWS]:
                    lines.append(_format_inventar_row(r))
            else:
                if wants_all_vt:
                    for _, r in inv_df[inv_df["kategorie"] == "Handyvertrag"].head(MAX_MATCH_ROWS).iterrows():
                        lines.append(_format_inventar_row(r))
                if wants_all_hw:
                    for _, r in inv_df[inv_df["kategorie"] != "Software"].head(MAX_MATCH_ROWS).iterrows():
                        lines.append(_format_inventar_row(r))
                if wants_all_sw:
                    for _, r in inv_df[inv_df["kategorie"] == "Software"].head(MAX_MATCH_ROWS).iterrows():
                        lines.append(_format_inventar_row(r))
            sections.append("\n".join(lines))
    except Exception as exc:
        sections.append(f"TABELLE inventar: nicht lesbar ({exc})")

    # --- 2. Tabelle: aufgaben ---
    try:
        aufg_df = db_load_aufgaben()
        used_tables.append("aufgaben")
        if aufg_df.empty:
            sections.append("TABELLE aufgaben: (leer)")
        else:
            st_counts = aufg_df["status"].replace("", "Unbekannt").value_counts().to_dict()
            st_summary = ", ".join(f"{k}: {v}" for k, v in st_counts.items())
            lines = [f"TABELLE aufgaben (Gesamt: {len(aufg_df)} | {st_summary}):"]

            wants_tasks = any(w in q_low for w in ("aufgabe", "todo", "to-do", "offen", "bearbeitung", "priorität", "prioritaet", "erledigt", "projekt"))
            matched = []
            for _, r in aufg_df.iterrows():
                hay = " ".join(str(v) for v in r.values).lower()
                if keywords and any(kw in hay for kw in keywords):
                    matched.append(r)

            if matched:
                lines.append("Passende Aufgaben:")
                for r in matched[:MAX_MATCH_ROWS]:
                    lines.append(_format_aufgabe_row(r))
            elif wants_tasks:
                for _, r in aufg_df.head(MAX_MATCH_ROWS).iterrows():
                    lines.append(_format_aufgabe_row(r))
            sections.append("\n".join(lines))
    except Exception as exc:
        sections.append(f"TABELLE aufgaben: nicht lesbar ({exc})")

    # --- 3. Tabelle: domains ---
    try:
        dom_df = db_load_domains()
        used_tables.append("domains")
        if dom_df.empty:
            sections.append("TABELLE domains: (leer)")
        else:
            lines = [f"TABELLE domains (Gesamt: {len(dom_df)}):"]
            wants_domains = any(w in q_low for w in ("domain", "web", "cms", "wordpress", "hoster", "hosting", "php", "fehler", "dns"))
            matched = []
            for _, r in dom_df.iterrows():
                hay = " ".join(str(v) for v in r.values).lower()
                if keywords and any(kw in hay for kw in keywords):
                    matched.append(r)
            if matched:
                lines.append("Passende Domains:")
                for r in matched[:MAX_MATCH_ROWS]:
                    lines.append(_format_domain_row(r))
            elif wants_domains:
                for _, r in dom_df.head(MAX_MATCH_ROWS).iterrows():
                    lines.append(_format_domain_row(r))
            sections.append("\n".join(lines))
    except Exception as exc:
        sections.append(f"TABELLE domains: nicht lesbar ({exc})")

    context_text = "\n\n".join(sections)
    if len(context_text) > MAX_CONTEXT_CHARS:
        context_text = context_text[:MAX_CONTEXT_CHARS] + "\n... (gekürzt)"
    return context_text, used_tables


AVAILABLE_MODELS: List[str] = ["gemma3:4b", "mistral"]
MODEL_LABELS: Dict[str, str] = {
    "gemma3:4b": "Gemma",
    "mistral": "Mistral",
}


def ask_ollama(
    question: str,
    use_db: bool = True,
    use_docs: bool = False,
    model_override: str | None = None,
) -> Tuple[str, List[str], List[str]]:
    """Sendet die Anfrage (optional inkl. Projekt-DB- & Dokument-RAG-Kontext) an lokales Ollama."""
    urls, default_model = get_ollama_config()
    model = (model_override or default_model).strip() or DEFAULT_OLLAMA_MODEL
    used_tables: List[str] = []
    used_docs: List[str] = []
    context_blocks: List[str] = []

    if use_db:
        db_context, used_tables = build_project_db_context(question)
        context_blocks.append(
            f"--- PROJEKTDATEN (Tabellen: {', '.join(ALLOWED_PROJECT_TABLES)}) ---\n"
            f"{db_context}\n--- ENDE PROJEKTDATEN ---"
        )

    if use_docs:
        from src.rag import search_documents

        hits = search_documents(question, top_k=4)
        if hits:
            doc_lines: List[str] = []
            for idx, hit in enumerate(hits, start=1):
                titel = str(hit.get("titel", "Unbekannt")).strip()
                kategorie = str(hit.get("kategorie", "")).strip()
                score = hit.get("score", 0.0)
                snippet = str(hit.get("chunk_text", "")).strip()
                header = f"[{idx}] {titel}"
                if kategorie:
                    header += f" (Kategorie: {kategorie}, Relevanz: {score:.2f})"
                doc_lines.append(f"{header}\n{snippet}")
                if titel and titel not in used_docs:
                    used_docs.append(titel)
            context_blocks.append(
                "--- DOKUMENTEN-AUSZÜGE ---\n"
                + "\n\n".join(doc_lines)
                + "\n--- ENDE DOKUMENTEN-AUSZÜGE ---"
            )
        else:
            context_blocks.append(
                "--- DOKUMENTEN-AUSZÜGE ---\n"
                "Keine passenden Textabschnitte im Suchindex gefunden.\n"
                "--- ENDE DOKUMENTEN-AUSZÜGE ---"
            )

    if context_blocks:
        full_prompt = (
            "Du bist ein hilfreicher Assistent im EVENTUS-Intranet. "
            "Antworte präzise und auf Deutsch. "
            "Nutze ausschließlich die folgenden schreibgeschützten Projektdaten "
            "und/oder Dokumenten-Auszüge. Erfinde keine Angaben, die nicht darin stehen. "
            "Wenn du dich auf ein Dokument beziehst, nenne kurz seinen Titel.\n\n"
            + "\n\n".join(context_blocks)
            + f"\n\nFrage: {question}"
        )
    else:
        full_prompt = question

    payload: Dict[str, Any] = {
        "model": model,
        "prompt": full_prompt,
        "stream": False,
    }

    last_err: str = "Keine Ollama-URL erreichbar."
    for url in urls:
        try:
            res = requests.post(url, json=payload, timeout=120.0)
            res.raise_for_status()
            data = res.json()
            label = MODEL_LABELS.get(model, model)
            return (
                str(data.get("response", "")).strip() or f"(Leere Antwort von {label}.)",
                used_tables,
                used_docs,
            )
        except requests.exceptions.ConnectionError as exc:
            last_err = f"Verbindung zu `{url}` fehlgeschlagen ({exc})."
        except requests.exceptions.Timeout:
            last_err = f"Zeitüberschreitung bei `{url}` (Timeout 120s)."
        except Exception as exc:
            last_err = f"Fehler bei `{url}`: {exc}"

    raise RuntimeError(
        f"{last_err}\n\n"
        f"Prüfe, ob Ollama lokal läuft und das Modell `{model}` geladen ist (`ollama pull {model}`)."
    )


USER_FACE_SVG = (
    '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<circle cx="12" cy="8.2" r="3.8" fill="#ffffff"/>'
    '<path d="M5 19.6c0-3.4 3.1-5.8 7-5.8s7 2.4 7 5.8c0 .5-.4.9-.9.9H5.9c-.5 0-.9-.4-.9-.9Z" fill="#ffffff"/>'
    "</svg>"
)

MISTRAL_ICON_SVG = (
    '<svg viewBox="0 0 24 24" width="22" height="22" xmlns="http://www.w3.org/2000/svg">'
    '<rect x="2" y="4" width="4" height="3.2" fill="#ffd800"/>'
    '<rect x="18" y="4" width="4" height="3.2" fill="#ffd800"/>'
    '<rect x="2" y="7.2" width="8" height="3.2" fill="#ffaf00"/>'
    '<rect x="14" y="7.2" width="8" height="3.2" fill="#ffaf00"/>'
    '<rect x="2" y="10.4" width="20" height="3.2" fill="#ff8205"/>'
    '<rect x="2" y="13.6" width="4" height="3.2" fill="#fa500f"/>'
    '<rect x="10" y="13.6" width="4" height="3.2" fill="#fa500f"/>'
    '<rect x="18" y="13.6" width="4" height="3.2" fill="#fa500f"/>'
    '<rect x="2" y="16.8" width="4" height="3.2" fill="#e10500"/>'
    '<rect x="18" y="16.8" width="4" height="3.2" fill="#e10500"/>'
    "</svg>"
)

GEMMA_ICON_SVG = (
    '<svg viewBox="0 0 24 24" width="22" height="22" xmlns="http://www.w3.org/2000/svg">'
    "<defs>"
    '<linearGradient id="gemmaGrad" x1="0%" y1="0%" x2="100%" y2="100%">'
    '<stop offset="0%" stop-color="#4285f4"/>'
    '<stop offset="55%" stop-color="#0f766e"/>'
    '<stop offset="100%" stop-color="#2dd4bf"/>'
    "</linearGradient>"
    "</defs>"
    '<path d="M12 2C12 7.5 16.5 12 22 12C16.5 12 12 16.5 12 22C12 16.5 7.5 12 2 12C7.5 12 12 7.5 12 2Z" fill="url(#gemmaGrad)"/>'
    "</svg>"
)


def _get_model_avatar(model_name: str | None) -> Tuple[str, str, str]:
    """Liefert (background, border, svg) passend zum jeweiligen Modell (Mistral / Gemma)."""
    m = (model_name or "").lower()
    if "mistral" in m:
        return "#fff7ed", "1px solid #fdba74", MISTRAL_ICON_SVG
    return "#f0fdfa", "1px solid #99f6e4", GEMMA_ICON_SVG


def _format_inline_markdown(line: str) -> str:
    """Formatiert Inline-Markdown (bereits HTML-escaped): `code`, Links, **fett**, __fett__, *kursiv*."""
    placeholders: List[str] = []

    def _stash(html_snippet: str) -> str:
        idx = len(placeholders)
        placeholders.append(html_snippet)
        return f"\x00PH{idx}\x00"

    # Inline-Code `...`
    s = re.sub(
        r"`([^`\n]+)`",
        lambda m: _stash(
            f'<code style="background:rgba(15,41,66,0.08);padding:0.08rem 0.3rem;border-radius:4px;font-size:0.88em;">{m.group(1)}</code>'
        ),
        line,
    )
    # Markdown-Links [Text](https://...)
    s = re.sub(
        r"\[([^\[\]\n]+)\]\((https?://[^\s<>\")]+)\)",
        lambda m: _stash(
            f'<a href="{m.group(2)}" target="_blank" rel="noopener noreferrer" '
            f'style="color:#0f766e;text-decoration:underline;">{m.group(1)}</a>'
        ),
        s,
    )
    # Reine URLs http(s)://...
    def _linkify_url(m: re.Match[str]) -> str:
        url = m.group(0)
        trailing = ""
        while url and url[-1] in ".,;:!?)":
            trailing = url[-1] + trailing
            url = url[:-1]
        if not url:
            return m.group(0)
        return _stash(
            f'<a href="{url}" target="_blank" rel="noopener noreferrer" '
            f'style="color:#0f766e;text-decoration:underline;">{url}</a>'
        ) + trailing

    s = re.sub(r"https?://[^\s<>\"]+", _linkify_url, s)
    # Fett **...** und __...__
    s = re.sub(r"\*\*([^\n]+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"__([^\n]+?)__", r"<strong>\1</strong>", s)
    # Kursiv *...* (keine Aufzählungszeichen)
    s = re.sub(r"(?<!\*)\*([^\s*\n](?:[^\n*]*?[^\s*\n])?)\*(?!\*)", r"<em>\1</em>", s)

    for idx, snippet in enumerate(placeholders):
        s = s.replace(f"\x00PH{idx}\x00", snippet)
    return s


def _format_chat_markdown(text: str) -> str:
    """Escaped HTML sicher und wandelt Markdown (**fett**, *kursiv*, `code`, Überschriften, Punktelisten) um."""
    import html

    lines = html.escape(text).splitlines()
    parts: List[str] = []
    in_list = False

    def _close_list() -> None:
        nonlocal in_list
        if in_list:
            parts.append("</ul>")
            in_list = False

    for raw_line in lines:
        m_bullet = re.match(r"^\s*(?:\*|-|•)\s+(.+)$", raw_line)
        m_heading = re.match(r"^#{1,6}\s+(.+)$", raw_line)
        if m_bullet:
            if not in_list:
                parts.append('<ul style="margin:0.25rem 0 0.35rem 1.25rem;padding:0;">')
                in_list = True
            item_html = _format_inline_markdown(m_bullet.group(1))
            parts.append(f'<li style="margin:0.15rem 0;">{item_html}</li>')
        elif m_heading:
            _close_list()
            heading_html = _format_inline_markdown(m_heading.group(1))
            parts.append(f'<div style="font-weight:700;margin:0.3rem 0 0.15rem 0;">{heading_html}</div>')
        elif not raw_line.strip():
            _close_list()
            if parts and parts[-1] != "<br>":
                parts.append("<br>")
        else:
            _close_list()
            formatted = _format_inline_markdown(raw_line)
            if parts and not parts[-1].endswith("</ul>") and not parts[-1].endswith("</div>") and parts[-1] != "<br>":
                parts.append("<br>")
            parts.append(formatted)

    _close_list()
    return "".join(parts)


def render_chat_message(
    role: str,
    content: str,
    tables: List[str] | None = None,
    docs: List[str] | None = None,
    model_name: str | None = None,
) -> None:
    """Rendert eine Chat-Nachricht mit blauem User-Icon bzw. Mistral-/Gemma-Icon."""
    import html

    is_user = role == "user"
    if is_user:
        avatar_bg = "#0f2942"
        avatar_border = "none"
        avatar_svg = USER_FACE_SVG
        bubble_bg = "#f1f5f9"
        bubble_border = "#cbd5e1"
        label = "Du"
        label_color = "#0f2942"
    else:
        avatar_bg, avatar_border, avatar_svg = _get_model_avatar(model_name)
        is_mistral = "mistral" in (model_name or "").lower()
        bubble_bg = "#fff7ed" if is_mistral else "#e6f4f2"
        bubble_border = "#fed7aa" if is_mistral else "#b8dfd9"
        bot_label = MODEL_LABELS.get(model_name or "", model_name or "Mistral")
        label = f"KI-Assistent ({bot_label})"
        label_color = "#c2410c" if is_mistral else "#0f766e"

    body_html = _format_chat_markdown(content)
    meta_parts: List[str] = []
    if not is_user and tables:
        meta_parts.append(f'Projektdaten genutzt: {html.escape(", ".join(tables))}')
    if not is_user and docs:
        meta_parts.append(f'Dokumente genutzt: {html.escape(", ".join(docs))}')
    meta_html = (
        f'<div style="font-size:0.74rem;color:#5a6d7c;margin-top:0.45rem;">'
        + " · ".join(meta_parts)
        + "</div>"
        if meta_parts
        else ""
    )

    st.markdown(
        f'<div style="display:flex;align-items:flex-start;gap:0.75rem;margin-bottom:0.85rem;">'
        f'<div style="width:38px;height:38px;min-width:38px;border-radius:50%;background:{avatar_bg};'
        f'border:{avatar_border};display:flex;align-items:center;justify-content:center;'
        f'box-shadow:0 2px 6px rgba(15,41,66,0.12);">'
        f'{avatar_svg}</div>'
        f'<div style="flex:1;background:{bubble_bg};border:1px solid {bubble_border};'
        f'border-radius:12px;padding:0.7rem 0.95rem;">'
        f'<div style="font-size:0.74rem;font-weight:700;color:{label_color};margin-bottom:0.2rem;">{label}</div>'
        f'<div style="font-size:0.93rem;line-height:1.48;color:#1b2a38;">{body_html}</div>'
        f'{meta_html}'
        f'</div></div>',
        unsafe_allow_html=True,
    )


def _scroll_chat_to_bottom(msg_count: int) -> None:
    """Scrollt den Chat-Container automatisch zur neuesten Antwort."""
    import streamlit.components.v1 as components

    components.html(
        f"""
        <script>
        (function() {{
            const key = "{msg_count}";
            function doScroll() {{
                const anchor = window.parent.document.getElementById("ollama-chat-end");
                if (anchor) {{
                    anchor.scrollIntoView({{ behavior: "smooth", block: "end" }});
                }}
            }}
            setTimeout(doScroll, 80);
            setTimeout(doScroll, 250);
            void key;
        }})();
        </script>
        """,
        height=0,
    )


def _render_chat_area(slot: Any, history: List[Dict[str, Any]]) -> None:
    """Rendert entweder die Willkommenskarte oder den Chat-Verlauf in den übergebenen Platzhalter."""
    if history:
        with slot.container():
            chat_box = st.container(height=420, border=True)
            with chat_box:
                for msg in history:
                    render_chat_message(
                        role=str(msg.get("role", "user")),
                        content=str(msg.get("content", "")),
                        tables=msg.get("tables") or None,
                        docs=msg.get("docs") or None,
                        model_name=msg.get("model") or None,
                    )
                st.markdown('<div id="ollama-chat-end" style="height:1px;"></div>', unsafe_allow_html=True)
            _scroll_chat_to_bottom(len(history))
    else:
        slot.markdown(
            '<div class="tpl-card-section" style="text-align:center;padding:2rem 1.2rem;">'
            '<h3 style="margin:0 0 0.3rem 0;">Lokaler KI-Assistent</h3>'
            '<p style="color:#5a6d7c;font-size:0.9rem;margin:0;">'
            'Wähle unten zwischen <strong>Gemma</strong> und <strong>Mistral</strong> und stell deine Frage – '
            'optional mit Zugriff auf die Projekttabellen oder deine abgelegten Dokumente (RAG).'
            '</p></div>',
            unsafe_allow_html=True,
        )


def render_ollama_chat_page() -> None:
    """Rendert den vollwertigen KI-Assistenten (Gemma / Mistral via Ollama) auf einer eigenen Unterseite."""
    _, env_model = get_ollama_config()
    model_options = list(AVAILABLE_MODELS)
    if env_model and env_model not in model_options:
        model_options.insert(0, env_model)

    if st.query_params.get("chat_clear") == "1":
        st.session_state["ollama_chat_history"] = []
        del st.query_params["chat_clear"]
        st.rerun()

    if "ollama_chat_history" not in st.session_state:
        st.session_state["ollama_chat_history"] = []

    history: List[Dict[str, Any]] = st.session_state["ollama_chat_history"]

    # Platzhalter für den Chat-Verlauf (wird beim Absenden sofort aktualisiert)
    chat_area = st.empty()
    _render_chat_area(chat_area, history)

    # Optionen: Modell-Auswahl (Standard: Gemma), Projekt-DB, Dokumente (RAG) + Textlink "Chat leeren"
    c_model, c_db, c_docs, c_clear = st.columns([1.2, 2.3, 1.7, 0.7])
    default_idx = model_options.index("gemma3:4b") if "gemma3:4b" in model_options else 0
    selected_model = c_model.selectbox(
        "Modell",
        options=model_options,
        index=default_idx,
        format_func=lambda m: MODEL_LABELS.get(m, m),
        label_visibility="collapsed",
        key="ollama_selected_model",
    )
    selected_label = MODEL_LABELS.get(selected_model, selected_model)

    with c_db:
        st.markdown('<div style="height:0.35rem;"></div>', unsafe_allow_html=True)
        use_db = st.checkbox(
            "Projekt-DB einbeziehen (nur Inventar, Aufgaben, Domains)",
            value=False,
            key="ollama_use_db",
        )
    with c_docs:
        st.markdown('<div style="height:0.35rem;"></div>', unsafe_allow_html=True)
        use_docs = st.checkbox(
            "Dokumente einbeziehen (RAG)",
            value=False,
            key="ollama_use_docs",
        )
    if history:
        c_clear.markdown(
            '<div style="text-align:right;padding-top:0.55rem;">'
            '<a href="?chat_clear=1" target="_self" class="tpl-text-link">Chat leeren</a>'
            '</div>',
            unsafe_allow_html=True,
        )

    # Natives Chat-Eingabefeld: Enter = Senden, Shift+Enter = Zeilenumbruch
    prompt = st.chat_input(
        f"Frage an {selected_label} eingeben (Enter = senden, Shift+Enter = Zeilenumbruch) ...",
        key="ollama_chat_input",
    )

    if prompt and prompt.strip():
        import threading
        import time

        q = prompt.strip()
        st.session_state["ollama_chat_history"].append({"role": "user", "content": q})
        # Frage sofort oben im Chat-Bereich anzeigen, noch während die KI rechnet
        _render_chat_area(chat_area, st.session_state["ollama_chat_history"])

        result: Dict[str, Any] = {}

        def _worker() -> None:
            try:
                ans, tbls, used_docs = ask_ollama(
                    q,
                    use_db=use_db,
                    use_docs=use_docs,
                    model_override=selected_model,
                )
                result["answer"] = ans
                result["tables"] = tbls
                result["docs"] = used_docs
            except Exception as exc:
                result["error"] = str(exc)

        thread = threading.Thread(target=_worker, daemon=True)
        status_placeholder = st.empty()
        start = time.monotonic()
        thread.start()

        while thread.is_alive():
            elapsed = int(time.monotonic() - start)
            status_placeholder.info(f"⏳ {selected_label} denkt nach... {elapsed} s")
            time.sleep(0.25)

        thread.join()
        status_placeholder.empty()

        if "error" in result:
            st.session_state["ollama_chat_history"].append(
                {
                    "role": "assistant",
                    "content": f"Fehler: {result['error']}",
                    "tables": [],
                    "docs": [],
                    "model": selected_model,
                }
            )
        else:
            st.session_state["ollama_chat_history"].append(
                {
                    "role": "assistant",
                    "content": result.get("answer", ""),
                    "tables": result.get("tables", []),
                    "docs": result.get("docs", []),
                    "model": selected_model,
                }
            )
        st.rerun()
