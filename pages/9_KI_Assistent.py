"""Unterseite 9: Lokaler KI-Assistent (Mistral via Ollama) mit Projekt-DB-Kontext."""

from __future__ import annotations

import streamlit as st

from src.config import FAVICON_PATH
from src.ollama_chat import get_ollama_config, render_ollama_chat_page
from src.theme import apply_theme, render_header


def main() -> None:
    st.set_page_config(page_title="KI-Assistent – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    _, model = get_ollama_config()
    render_header(
        "KI-Assistent",
        f"Lokale KI ({model} via Ollama) – schreibgeschützter Zugriff nur auf inventar, aufgaben & domains",
    )

    render_ollama_chat_page()


if __name__ == "__main__":
    main()
