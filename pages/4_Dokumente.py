"""Unterseite 4: Dokumente-Ablage (PDF, MD, DOCX, XLSX) nach Kategorien mit Auto-Erkennung."""

from __future__ import annotations

import hashlib
import html
from collections import defaultdict
from typing import Any, Dict, List

import streamlit as st

from src.config import FAVICON_PATH
from src.dokumente_store import (
    ALLOWED_TYPES,
    delete_document,
    detect_category_from_title,
    format_file_size,
    get_all_categories,
    get_mime_type,
    load_documents,
    read_document_bytes,
    save_uploaded_document,
)
from src.theme import apply_theme, render_header

NEW_CAT_OPTION = "+ Neue Kategorie ..."

EXT_BADGE_CLASS: Dict[str, str] = {
    ".pdf": "b-err",
    ".md": "b-intern",
    ".docx": "b-extern",
    ".xlsx": "b-ok",
}


def _ext_badge_html(ext: str) -> str:
    e = (ext or "").lower()
    cls = EXT_BADGE_CLASS.get(e, "b-neutral")
    label = e.lstrip(".").upper() or "DATEI"
    return f'<span class="tpl-badge {cls}">{html.escape(label)}</span>'


@st.dialog("🗑️ Dokument löschen", width="small")
def _open_delete_dialog(record: Dict[str, Any]) -> None:
    st.warning(
        f"Möchtest du **{record.get('titel', '')}** aus der Kategorie "
        f"**{record.get('kategorie', '')}** wirklich unwiderruflich löschen?"
    )
    c1, c2 = st.columns(2)
    if c1.button("🗑️ Endgültig löschen", type="primary", width="stretch"):
        ok = delete_document(str(record.get("id", "")))
        st.session_state.pop("dok_delete_target", None)
        if ok:
            st.session_state["dok_flash_msg"] = f"Dokument **{record.get('titel', '')}** wurde gelöscht."
        else:
            st.session_state["dok_flash_err"] = "Dokument konnte nicht gelöscht werden."
        st.rerun()
    if c2.button("Abbrechen", width="stretch"):
        st.session_state.pop("dok_delete_target", None)
        st.rerun()


def _render_upload_section(all_cats: List[str]) -> None:
    with st.expander("📤 Dokument hochladen (PDF, MD, DOCX, XLSX)", expanded=True):
        # 1. Kategorie zuerst auswählen (und bei neuem Upload automatisch anhand des Titels vorbelegen)
        cat_options = all_cats + [NEW_CAT_OPTION]
        if "dok_upload_cat" not in st.session_state or st.session_state["dok_upload_cat"] not in cat_options:
            st.session_state["dok_upload_cat"] = all_cats[0]

        # Falls beim vorherigen Durchlauf ein neuer Dateiname erkannt wurde, Kategorie vor dem Widget setzen
        pending_cat = st.session_state.pop("dok_pending_cat", None)
        if pending_cat and pending_cat in cat_options:
            st.session_state["dok_upload_cat"] = pending_cat

        # Beschreibung erst vor dem Erstellen des Widgets zurücksetzen
        if st.session_state.pop("dok_reset_desc", False):
            st.session_state["dok_upload_desc"] = ""

        c_cat, c_new = st.columns([2, 1])
        selected_cat = c_cat.selectbox(
            "1. Kategorie auswählen",
            cat_options,
            key="dok_upload_cat",
            help="Wird beim Auswählen einer Datei automatisch anhand des Dateinamens erkannt und kann jederzeit angepasst werden.",
        )
        custom_cat = ""
        if selected_cat == NEW_CAT_OPTION:
            custom_cat = c_new.text_input("Neue Kategorie", placeholder="z. B. Personal, Projekte ...")
        else:
            c_new.caption("Tipp: Wähle „+ Neue Kategorie ...“, um eigene Ordner anzulegen.")

        # 2. Datei direkt auf der Seite hochladen
        uploaded = st.file_uploader(
            "2. Datei auswählen (PDF, MD, DOCX, XLSX)",
            type=ALLOWED_TYPES,
            key="dok_page_uploader",
        )

        # Automatische Kategorie-Erkennung anhand des Titels bei neu gewählter Datei
        if uploaded is not None:
            raw_bytes = uploaded.getvalue()
            file_sig = f"{uploaded.name}:{hashlib.sha256(raw_bytes).hexdigest()[:12]}"
            if st.session_state.get("dok_last_detected_sig") != file_sig:
                detected = detect_category_from_title(uploaded.name, extra_categories=all_cats)
                st.session_state["dok_last_detected_sig"] = file_sig
                st.session_state["dok_last_detected_cat"] = detected
                if detected in all_cats and st.session_state.get("dok_upload_cat") != detected:
                    st.session_state["dok_pending_cat"] = detected
                    st.rerun()

            detected_cat = st.session_state.get("dok_last_detected_cat", "Sonstiges")
            st.info(
                f"✨ Anhand des Titels **`{uploaded.name}`** erkannte Kategorie: **{detected_cat}** "
                f"*(du kannst die Kategorie oben jederzeit ändern)*."
            )
        else:
            st.session_state.pop("dok_last_detected_sig", None)
            st.session_state.pop("dok_last_detected_cat", None)

        description = st.text_input(
            "3. Beschreibung / Notiz (optional)",
            placeholder="Kurzer Hinweis zum Inhalt oder Stand des Dokuments ...",
            key="dok_upload_desc",
        )

        target_cat = custom_cat.strip() if selected_cat == NEW_CAT_OPTION else selected_cat
        can_save = uploaded is not None and bool(target_cat)

        if st.button("💾 Dokument speichern", type="primary", disabled=not can_save, key="dok_save_btn"):
            try:
                rec = save_uploaded_document(
                    filename=uploaded.name,
                    data_bytes=uploaded.getvalue(),
                    category=target_cat,
                    description=description,
                )
                st.session_state["dok_flash_msg"] = (
                    f"**{rec['titel']}** wurde in Kategorie **{rec['kategorie']}** gespeichert."
                )
                st.session_state.pop("dok_last_detected_sig", None)
                st.session_state.pop("dok_last_detected_cat", None)
                st.session_state["dok_reset_desc"] = True
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))


def _render_document_row(rec: Dict[str, Any]) -> None:
    ext = str(rec.get("ext", "")).lower()
    titel = str(rec.get("titel", ""))
    desc = str(rec.get("beschreibung", "")).strip()
    size_txt = format_file_size(int(rec.get("groesse", 0)))
    uploaded_at = str(rec.get("hochgeladen_am", ""))
    doc_id = str(rec.get("id", ""))

    col_info, col_dl, col_del = st.columns([5.2, 1.3, 1.1])
    with col_info:
        desc_html = (
            f'<div style="font-size:0.78rem;color:#5a6d7c;margin-top:0.15rem;">{html.escape(desc)}</div>'
            if desc
            else ""
        )
        st.markdown(
            f'<div style="padding:0.35rem 0;">'
            f'{_ext_badge_html(ext)} '
            f'<strong style="color:#0f2942;margin-left:0.35rem;">{html.escape(titel)}</strong>'
            f'<span style="color:#64748b;font-size:0.76rem;margin-left:0.6rem;">'
            f'{html.escape(size_txt)} · {html.escape(uploaded_at)}</span>'
            f"{desc_html}"
            f"</div>",
            unsafe_allow_html=True,
        )

    data = read_document_bytes(rec)
    with col_dl:
        if data is not None:
            st.download_button(
                "⬇️ Download",
                data=data,
                file_name=str(rec.get("dateiname", titel)),
                mime=get_mime_type(ext),
                key=f"dok_dl_{doc_id}",
                width="stretch",
            )
        else:
            st.caption("Fehlt")

    with col_del:
        if st.button("🗑️ Löschen", key=f"dok_del_{doc_id}", width="stretch"):
            st.session_state["dok_delete_target"] = rec
            st.rerun()

    if ext == ".md" and data is not None:
        with st.expander(f"Vorschau: {titel}", expanded=False):
            st.markdown(data.decode("utf-8", errors="replace"))


def main() -> None:
    st.set_page_config(page_title="Dokumente – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    records = load_documents()
    all_cats = get_all_categories(records)

    flash = st.session_state.pop("dok_flash_msg", None)
    if flash:
        st.success(flash)
    flash_err = st.session_state.pop("dok_flash_err", None)
    if flash_err:
        st.error(flash_err)

    count_by_ext = defaultdict(int)
    for r in records:
        count_by_ext[str(r.get("ext", "")).lower()] += 1
    used_cats = len({r.get("kategorie") for r in records if r.get("kategorie")})

    pills = [
        ("Gesamt", len(records)),
        ("PDF", count_by_ext[".pdf"]),
        ("MD", count_by_ext[".md"]),
        ("DOCX", count_by_ext[".docx"]),
        ("XLSX", count_by_ext[".xlsx"]),
        ("Kategorien", used_cats),
    ]
    render_header(
        "Dokumente",
        "Dateien nach Kategorien ablegen (PDF, MD, DOCX, XLSX) – automatische Kategorie-Erkennung anhand des Titels",
        pills=pills,
    )

    # Upload direkt auf der Seite
    _render_upload_section(all_cats)

    # Löschen-Bestätigungsdialog
    del_target = st.session_state.get("dok_delete_target")
    if del_target:
        _open_delete_dialog(del_target)

    if not records:
        st.info("Noch keine Dokumente abgelegt. Lade oben deine erste PDF-, MD-, DOCX- oder XLSX-Datei hoch.")
        return

    # Filterleiste
    with st.expander("Filter", expanded=True):
        f1, f2, f3 = st.columns([2.2, 1.4, 1.0])
        q = f1.text_input("Suche", placeholder="Dateiname oder Beschreibung ...")
        cat_filter = f2.selectbox("Kategorie", ["Alle"] + sorted({str(r.get("kategorie", "")) for r in records if r.get("kategorie")}))
        ext_filter = f3.selectbox("Format", ["Alle", "PDF", "MD", "DOCX", "XLSX"])

    filtered: List[Dict[str, Any]] = []
    needle = q.strip().lower()
    for r in records:
        if cat_filter != "Alle" and r.get("kategorie") != cat_filter:
            continue
        if ext_filter != "Alle" and str(r.get("ext", "")).lower() != f".{ext_filter.lower()}":
            continue
        if needle:
            hay = f"{r.get('titel', '')} {r.get('beschreibung', '')} {r.get('kategorie', '')}".lower()
            if needle not in hay:
                continue
        filtered.append(r)

    st.caption(f"{len(filtered)} von {len(records)} Dokument(en) angezeigt")

    if not filtered:
        st.markdown(
            '<div class="tpl-table-wrap"><div class="tpl-empty">Keine Dokumente entsprechen den aktuellen Filtern.</div></div>',
            unsafe_allow_html=True,
        )
        return

    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in filtered:
        grouped[str(r.get("kategorie", "Sonstiges"))].append(r)

    for cat_name in sorted(grouped.keys()):
        cat_docs = grouped[cat_name]
        with st.expander(f"📁 {cat_name} ({len(cat_docs)})", expanded=True):
            for idx, rec in enumerate(cat_docs):
                if idx > 0:
                    st.markdown('<hr style="margin:0.3rem 0;border:none;border-top:1px solid #e2e8f0;">', unsafe_allow_html=True)
                _render_document_row(rec)


if __name__ == "__main__":
    main()
