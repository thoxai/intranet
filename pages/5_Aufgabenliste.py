"""Unterseite 5: Aufgabenliste mit Filter, Detail-Popup (Klick auf Name), Neu, Bearbeiten & Löschen."""

from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd
import streamlit as st

from src.aufgaben_store import (
    AUFGABEN_COLUMNS,
    COLUMN_LABELS,
    PRIORITAET_OPTIONEN,
    QUELLE_VORSCHLAEGE,
    STATUS_VORSCHLAEGE,
    ZEITHORIZONT_VORSCHLAEGE,
    delete_aufgabe,
    next_aufgabe_nr,
    render_aufgaben_sidebar,
    sort_aufgaben_df,
    upsert_aufgabe,
)
from src.config import FAVICON_PATH
from src.data_loader import XLSX_MIME, df_to_xlsx_bytes
from src.theme import apply_theme, render_aufgaben_table, render_header


FILTER_PARAM_MAP: Dict[str, str] = {
    "aufg_q": "fq",
    "aufg_f_bereich": "fbereich",
    "aufg_f_unter": "funter",
    "aufg_f_status": "fstatus",
}


def _close_dialog() -> None:
    """Schließt offene Popups sauber und entfernt den Query-Parameter."""
    st.session_state.pop("aufg_dialog_action", None)
    st.session_state.pop("aufg_dialog_nr", None)
    if "aufg_detail" in st.query_params:
        del st.query_params["aufg_detail"]


def _restore_filters_from_qp() -> None:
    """Übernimmt aktive Filter aus den Query-Parametern in session_state (z. B. nach Klick auf Aufgabenname)."""
    for state_key, qp_key in FILTER_PARAM_MAP.items():
        if state_key not in st.session_state and qp_key in st.query_params:
            st.session_state[state_key] = str(st.query_params.get(qp_key, ""))


def _sync_filters_to_qp() -> None:
    """Schreibt aktuelle Filter in die URL-Query-Parameter, damit sie nach Reload/Speichern erhalten bleiben."""
    for state_key, qp_key in FILTER_PARAM_MAP.items():
        val = str(st.session_state.get(state_key, "")).strip()
        if not val or (state_key != "aufg_q" and val == "Alle"):
            if qp_key in st.query_params:
                del st.query_params[qp_key]
        else:
            st.query_params[qp_key] = val


def _on_filter_change() -> None:
    _close_dialog()
    _sync_filters_to_qp()


def _on_bereich_change() -> None:
    """Bei Bereichswechsel wird Unterbereich auf Alle zurückgesetzt und Filter synchronisiert."""
    st.session_state["aufg_f_unter"] = "Alle"
    _close_dialog()
    _sync_filters_to_qp()


def _get_active_filter_params() -> Dict[str, str]:
    params: Dict[str, str] = {}
    for state_key, qp_key in FILTER_PARAM_MAP.items():
        val = str(st.session_state.get(state_key, "")).strip()
        if val and (state_key == "aufg_q" or val != "Alle"):
            params[qp_key] = val
    return params


def _selectbox_with_custom(
    label: str,
    options: List[str],
    current_value: str,
    key: str,
    allow_empty: bool = False,
    placeholder: str = "Eigener Wert...",
) -> str:
    """Selectbox mit optionalem Freitext-Feld für neue / eigene Werte."""
    custom_marker = "— Eigener Wert —"
    clean_opts = [o for o in options if o or allow_empty]
    if current_value and current_value not in clean_opts:
        clean_opts.append(current_value)
    if allow_empty and "" not in clean_opts:
        clean_opts = [""] + clean_opts
    full_opts = clean_opts + [custom_marker]

    default_idx = full_opts.index(current_value) if current_value in full_opts else 0
    choice = st.selectbox(label, full_opts, index=default_idx, key=f"{key}_sel")
    if choice == custom_marker:
        return st.text_input(
            f"{label} (eingeben)",
            value="",
            placeholder=placeholder,
            key=f"{key}_custom",
        ).strip()
    return choice


def _render_editor_fields(
    df: pd.DataFrame,
    original_nr: Optional[str] = None,
    key_prefix: str = "aufg_ed",
    show_delete: bool = True,
    on_close_clear_dialog: bool = False,
) -> None:
    """Rendert alle editierbaren Aufgabenfelder inkl. Speichern & optional Löschen."""
    is_edit = original_nr is not None
    existing: Dict[str, str] = {c: "" for c in AUFGABEN_COLUMNS}

    if is_edit:
        matches = df.loc[df["nr"].str.lower() == str(original_nr).strip().lower()]
        if matches.empty:
            st.error(f"Aufgabe Nr. **{original_nr}** wurde nicht gefunden.")
            if on_close_clear_dialog and st.button("Schließen", key=f"{key_prefix}_nf_close"):
                _close_dialog()
                st.rerun()
            return
        row = matches.iloc[0]
        original_nr = str(row["nr"])
        existing = {c: str(row.get(c, "")) for c in AUFGABEN_COLUMNS}
    else:
        existing["nr"] = next_aufgabe_nr(df)
        existing["status"] = "Offen"
        existing["quelle"] = "Neu (Intranet)"

    bereich_opts = sorted({v for v in df["bereich"].unique() if v})
    unterbereich_opts = sorted({v for v in df["unterbereich"].unique() if v})
    zeithorizont_opts = sorted(
        set(ZEITHORIZONT_VORSCHLAEGE) | {v for v in df["zeithorizont"].unique() if v}
    )
    status_opts = sorted(set(STATUS_VORSCHLAEGE) | {v for v in df["status"].unique() if v})
    prio_opts = list(PRIORITAET_OPTIONEN)
    for v in sorted({x for x in df["prioritaet"].unique() if x}):
        if v not in prio_opts:
            prio_opts.append(v)
    quelle_opts = sorted(set(QUELLE_VORSCHLAEGE) | {v for v in df["quelle"].unique() if v})

    fk = f"{key_prefix}_{'edit_' + str(original_nr) if is_edit else 'new'}"

    c1, c2, c3 = st.columns([1, 2, 2])
    nr = c1.text_input("Nr. *", value=existing["nr"], key=f"{fk}_nr")
    with c2:
        bereich = _selectbox_with_custom(
            "Bereich",
            bereich_opts,
            existing["bereich"],
            key=f"{fk}_bereich",
            allow_empty=True,
            placeholder="z. B. Datenschutz",
        )
    with c3:
        unterbereich = _selectbox_with_custom(
            "Unterbereich",
            unterbereich_opts,
            existing["unterbereich"],
            key=f"{fk}_unterbereich",
            allow_empty=True,
            placeholder="z. B. Bestandsaufnahme",
        )

    aufgabe = st.text_input(
        "Aufgabe *",
        value=existing["aufgabe"],
        placeholder="Kurzer, prägnanter Titel der Aufgabe",
        key=f"{fk}_aufgabe",
    )

    d1, d2, d3, d4 = st.columns(4)
    with d1:
        zeithorizont = _selectbox_with_custom(
            "Zeithorizont",
            zeithorizont_opts,
            existing["zeithorizont"],
            key=f"{fk}_zeithorizont",
            allow_empty=True,
            placeholder="z. B. Kurzfristig",
        )
    with d2:
        status = _selectbox_with_custom(
            "Status",
            status_opts,
            existing["status"],
            key=f"{fk}_status",
            allow_empty=True,
            placeholder="z. B. Offen",
        )
    with d3:
        prio_idx = prio_opts.index(existing["prioritaet"]) if existing["prioritaet"] in prio_opts else 0
        prioritaet = st.selectbox("Priorität", prio_opts, index=prio_idx, key=f"{fk}_prio")
    with d4:
        quelle = _selectbox_with_custom(
            "Quelle / Abgleich",
            quelle_opts,
            existing["quelle"],
            key=f"{fk}_quelle",
            allow_empty=True,
            placeholder="z. B. Neu (Intranet)",
        )

    details = st.text_area(
        "Details & Anmerkungen",
        value=existing["details"],
        height=160,
        key=f"{fk}_details",
    )

    col_save, col_cancel = st.columns([1, 1])
    submitted = col_save.button("💾 Speichern", type="primary", width="stretch", key=f"{fk}_save")
    cancelled = (
        col_cancel.button("Abbrechen", width="stretch", key=f"{fk}_cancel")
        if on_close_clear_dialog
        else False
    )

    if cancelled:
        _close_dialog()
        st.rerun()

    if submitted:
        record = {
            "nr": nr.strip(),
            "bereich": bereich.strip(),
            "unterbereich": unterbereich.strip(),
            "aufgabe": aufgabe.strip(),
            "zeithorizont": zeithorizont.strip(),
            "status": status.strip(),
            "prioritaet": prioritaet.strip(),
            "quelle": quelle.strip(),
            "details": details.strip(),
        }
        try:
            _, saved_nr = upsert_aufgabe(df, record, original_nr=original_nr)
            st.session_state["aufg_flash_msg"] = f"Aufgabe **Nr. {saved_nr}** wurde gespeichert."
            if on_close_clear_dialog:
                _close_dialog()
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    if show_delete and is_edit and original_nr:
        st.markdown("---")
        del1, del2 = st.columns([3, 1])
        confirm = del1.checkbox(
            f"Löschen bestätigen: Aufgabe **Nr. {original_nr}** unwiderruflich entfernen",
            key=f"aufg_del_chk_{fk}",
        )
        if del2.button("🗑️ Löschen", disabled=not confirm, key=f"aufg_del_btn_{fk}", width="stretch"):
            delete_aufgabe(df, original_nr)
            st.session_state["aufg_flash_msg"] = f"Aufgabe **Nr. {original_nr}** wurde gelöscht."
            if on_close_clear_dialog:
                _close_dialog()
            st.rerun()


@st.dialog("📋 Aufgabendetails", width="large")
def _open_detail_dialog(df: pd.DataFrame, nr: str) -> None:
    matches = df.loc[df["nr"].str.lower() == str(nr).strip().lower()]
    if matches.empty:
        st.error(f"Aufgabe Nr. **{nr}** wurde nicht gefunden.")
        if st.button("Schließen", key="aufg_det_nf_close"):
            _close_dialog()
            st.rerun()
        return

    r = matches.iloc[0]
    row_nr = str(r["nr"])
    st.markdown(f"### {r['nr']}. {r['aufgabe']}")

    m1, m2, m3 = st.columns(3)
    m1.markdown(f"**Bereich**\n\n{r['bereich'] or '—'}")
    m2.markdown(f"**Unterbereich**\n\n{r['unterbereich'] or '—'}")
    m3.markdown(f"**Priorität**\n\n{r['prioritaet'] or '—'}")

    m4, m5, m6 = st.columns(3)
    m4.markdown(f"**Zeithorizont**\n\n{r['zeithorizont'] or '—'}")
    m5.markdown(f"**Status**\n\n{r['status'] or '—'}")
    m6.markdown(f"**Quelle / Abgleich**\n\n{r['quelle'] or '—'}")

    st.markdown("---")
    st.markdown("**Details & Anmerkungen**")
    details_txt = str(r.get("details", "")).strip()
    if details_txt:
        st.info(details_txt)
    else:
        st.caption("Keine weiteren Details hinterlegt.")

    if str(r.get("aktualisiert_am", "")).strip():
        st.caption(f"Zuletzt aktualisiert: {r['aktualisiert_am']}")

    st.markdown("---")
    b1, b2, b3 = st.columns([1, 1, 1])
    if b1.button("✏️ Bearbeiten", type="primary", width="stretch", key=f"det_edit_{row_nr}"):
        if "aufg_detail" in st.query_params:
            del st.query_params["aufg_detail"]
        st.session_state["aufg_dialog_action"] = "edit"
        st.session_state["aufg_dialog_nr"] = row_nr
        st.rerun()
    if b2.button("🗑️ Löschen", width="stretch", key=f"det_del_{row_nr}"):
        if "aufg_detail" in st.query_params:
            del st.query_params["aufg_detail"]
        st.session_state["aufg_dialog_action"] = "delete"
        st.session_state["aufg_dialog_nr"] = row_nr
        st.rerun()
    if b3.button("Schließen", width="stretch", key=f"det_close_{row_nr}"):
        _close_dialog()
        st.rerun()


@st.dialog("➕ Neue Aufgabe anlegen", width="large")
def _open_add_dialog(df: pd.DataFrame) -> None:
    _render_editor_fields(
        df,
        original_nr=None,
        key_prefix="dlg_add",
        show_delete=False,
        on_close_clear_dialog=True,
    )


@st.dialog("✏️ Aufgabe bearbeiten", width="large")
def _open_edit_dialog(df: pd.DataFrame, nr: str) -> None:
    _render_editor_fields(
        df,
        original_nr=nr,
        key_prefix="dlg_edit",
        show_delete=True,
        on_close_clear_dialog=True,
    )


@st.dialog("🗑️ Aufgabe löschen", width="small")
def _open_delete_dialog(df: pd.DataFrame, nr: str) -> None:
    matches = df.loc[df["nr"].str.lower() == str(nr).strip().lower()]
    if matches.empty:
        st.error(f"Aufgabe Nr. **{nr}** wurde nicht gefunden.")
        if st.button("Schließen", key="aufg_del_nf_close"):
            _close_dialog()
            st.rerun()
        return

    r = matches.iloc[0]
    st.warning(
        f"Möchtest du Aufgabe **Nr. {r['nr']}** (*{r['aufgabe']}*) wirklich unwiderruflich löschen?"
    )
    c1, c2 = st.columns(2)
    if c1.button("🗑️ Endgültig löschen", type="primary", width="stretch", key="aufg_del_confirm_btn"):
        delete_aufgabe(df, str(r["nr"]))
        st.session_state["aufg_flash_msg"] = f"Aufgabe **Nr. {r['nr']}** wurde gelöscht."
        _close_dialog()
        st.rerun()
    if c2.button("Abbrechen", width="stretch", key="aufg_del_cancel_btn"):
        _close_dialog()
        st.rerun()


def _render_overview_tab(df: pd.DataFrame) -> None:
    if df.empty:
        st.info(
            "Noch keine Aufgaben vorhanden. Wechsel zum Tab **„✏️ Neu / Ändern / Löschen“** "
            "oder importiere links in der Seitenleiste eine CSV-Datei."
        )
        return

    _restore_filters_from_qp()

    with st.expander("Filter", expanded=True):
        f1, f2, f3, f4 = st.columns(4)
        q = f1.text_input(
            "Suche",
            placeholder="Nr., Aufgabe, Bereich, Details ...",
            key="aufg_q",
            on_change=_on_filter_change,
        )
        bereich_opts = sorted({v for v in df["bereich"].unique() if v})
        cur_bereich = str(st.session_state.get("aufg_f_bereich", "Alle"))
        if cur_bereich and cur_bereich != "Alle" and cur_bereich not in bereich_opts:
            bereich_opts = sorted(set(bereich_opts) | {cur_bereich})
        sel_bereich = f2.selectbox(
            "Bereich",
            ["Alle"] + bereich_opts,
            key="aufg_f_bereich",
            on_change=_on_bereich_change,
        )

        sub_source = df if sel_bereich == "Alle" else df.loc[df["bereich"] == sel_bereich]
        unter_opts = sorted({v for v in sub_source["unterbereich"].unique() if v})
        cur_unter = str(st.session_state.get("aufg_f_unter", "Alle"))
        if cur_unter and cur_unter != "Alle" and cur_unter not in unter_opts:
            unter_opts = sorted(set(unter_opts) | {cur_unter})
        sel_unterbereich = f3.selectbox(
            "Unterbereich",
            ["Alle"] + unter_opts,
            key="aufg_f_unter",
            on_change=_on_filter_change,
        )

        status_opts = sorted({v for v in df["status"].unique() if v})
        cur_status = str(st.session_state.get("aufg_f_status", "Alle"))
        if cur_status and cur_status != "Alle" and cur_status not in status_opts:
            status_opts = sorted(set(status_opts) | {cur_status})
        sel_status = f4.selectbox(
            "Status",
            ["Alle"] + status_opts,
            key="aufg_f_status",
            on_change=_on_filter_change,
        )

    mask = pd.Series(True, index=df.index)
    if sel_bereich != "Alle":
        mask &= df["bereich"] == sel_bereich
    if sel_unterbereich != "Alle":
        mask &= df["unterbereich"] == sel_unterbereich
    if sel_status != "Alle":
        mask &= df["status"] == sel_status
    if q.strip():
        needle = q.strip().lower()
        hay = df[AUFGABEN_COLUMNS].fillna("").agg(" ".join, axis=1).str.lower()
        mask &= hay.str.contains(needle, regex=False)

    filtered = sort_aufgaben_df(df[mask])
    st.caption(
        f"{len(filtered)} von {len(df)} Aufgaben angezeigt · Klick auf einen **Aufgabennamen** öffnet die Detailansicht."
    )
    render_aufgaben_table(filtered, extra_query=_get_active_filter_params())

    export_df = filtered[AUFGABEN_COLUMNS].rename(columns=COLUMN_LABELS)
    xlsx_bytes = df_to_xlsx_bytes(export_df, sheet_name="Aufgabenliste")
    st.download_button(
        label="Gefilterte Liste als XLSX exportieren",
        data=xlsx_bytes,
        file_name="aufgabenliste_export.xlsx",
        mime=XLSX_MIME,
    )


def _render_analytics_tab(df: pd.DataFrame) -> None:
    if df.empty:
        st.info("Noch keine Daten für die Auswertung vorhanden.")
        return

    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="tpl-card-section"><h3>Aufgaben nach Bereich</h3></div>', unsafe_allow_html=True)
        st.bar_chart(df["bereich"].replace("", "Ohne Bereich").value_counts(), color="#0f2942")
    with c2:
        st.markdown('<div class="tpl-card-section"><h3>Aufgaben nach Zeithorizont</h3></div>', unsafe_allow_html=True)
        st.bar_chart(df["zeithorizont"].replace("", "Ohne Angabe").value_counts(), color="#0f766e")

    st.write("")
    c3, c4 = st.columns(2)
    with c3:
        st.markdown('<div class="tpl-card-section"><h3>Aufgaben nach Status</h3></div>', unsafe_allow_html=True)
        st.bar_chart(df["status"].replace("", "Ohne Status").value_counts(), color="#1d4ed8")
    with c4:
        st.markdown('<div class="tpl-card-section"><h3>Aufgaben nach Quelle / Abgleich</h3></div>', unsafe_allow_html=True)
        st.bar_chart(df["quelle"].replace("", "Ohne Quelle").value_counts(), color="#64748b")


def _render_manage_tab(df: pd.DataFrame) -> None:
    st.markdown(
        '<div class="tpl-card-section">'
        "<h3>Aufgaben verwalten</h3>"
        '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Neue Aufgabe anlegen oder eine bestehende Aufgabe auswählen, bearbeiten bzw. löschen.</p>'
        "</div>",
        unsafe_allow_html=True,
    )

    b_add, b_sel, b_edit, b_del = st.columns([1.3, 2.7, 1.0, 1.0])
    if b_add.button("➕ Aufgabe hinzufügen", type="primary", width="stretch", key="aufg_top_add"):
        _close_dialog()
        st.session_state["aufg_dialog_action"] = "add"
        st.rerun()

    selected_nr: Optional[str] = None
    if not df.empty:
        sorted_all = sort_aufgaben_df(df)
        opt_labels = sorted_all.apply(
            lambda r: f"Nr. {r['nr']} — {r['aufgabe'][:65]}{'…' if len(str(r['aufgabe'])) > 65 else ''} ({r['bereich'] or 'ohne Bereich'})",
            axis=1,
        ).tolist()
        sel_i = b_sel.selectbox(
            "Aufgabe wählen",
            range(len(opt_labels)),
            format_func=lambda i: opt_labels[i],
            label_visibility="collapsed",
            key="aufg_top_sel",
            on_change=_close_dialog,
        )
        selected_nr = str(sorted_all.iloc[sel_i]["nr"])
    else:
        b_sel.caption("Noch keine Aufgaben vorhanden.")

    if b_edit.button("✏️ Bearbeiten", disabled=selected_nr is None, width="stretch", key="aufg_top_edit"):
        _close_dialog()
        st.session_state["aufg_dialog_action"] = "edit"
        st.session_state["aufg_dialog_nr"] = selected_nr
        st.rerun()
    if b_del.button("🗑️ Löschen", disabled=selected_nr is None, width="stretch", key="aufg_top_del"):
        _close_dialog()
        st.session_state["aufg_dialog_action"] = "delete"
        st.session_state["aufg_dialog_nr"] = selected_nr
        st.rerun()


def main() -> None:
    st.set_page_config(page_title="Aufgabenliste – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    df = render_aufgaben_sidebar()

    flash = st.session_state.pop("aufg_flash_msg", None)
    if flash:
        st.success(flash)

    status_upper = df["status"].astype(str).str.upper() if not df.empty else pd.Series(dtype=str)
    open_cnt = int(status_upper.str.contains("OFFEN", na=False).sum()) if not df.empty else 0
    running_cnt = int(status_upper.str.contains("LAUFEND|BEARBEITUNG|PARALLEL", na=False).sum()) if not df.empty else 0
    done_cnt = int(status_upper.str.contains("ERLEDIGT|ABGESCHLOSSEN|FERTIG", na=False).sum()) if not df.empty else 0

    pills = [
        ("Gesamt", len(df)),
        ("Offen", open_cnt),
        ("Laufend", running_cnt),
        ("Erledigt", done_cnt),
    ]
    render_header(
        "Aufgabenliste",
        "Aufgaben filtern, anlegen, bearbeiten & löschen – Klick auf den Namen öffnet die Details",
        pills=pills,
    )

    # Query-Parameter einmalig in session_state übernehmen und aus URL entfernen,
    # damit das Popup beim späteren Filtern nicht erneut geöffnet wird.
    qp_detail = st.query_params.get("aufg_detail")
    if qp_detail:
        st.session_state["aufg_dialog_action"] = "detail"
        st.session_state["aufg_dialog_nr"] = str(qp_detail)
        del st.query_params["aufg_detail"]

    tab_overview, tab_analytics, tab_manage = st.tabs(
        [
            "📋 Aufgabenliste & Filter",
            "📊 Auswertung",
            "✏️ Neu / Ändern / Löschen",
        ]
    )

    with tab_overview:
        _render_overview_tab(df)
    with tab_analytics:
        _render_analytics_tab(df)
    with tab_manage:
        _render_manage_tab(df)

    # Popups öffnen
    dlg_action = st.session_state.get("aufg_dialog_action")
    dlg_nr = st.session_state.get("aufg_dialog_nr")

    if dlg_action == "add":
        _open_add_dialog(df)
    elif dlg_action == "edit" and dlg_nr:
        _open_edit_dialog(df, str(dlg_nr))
    elif dlg_action == "delete" and dlg_nr:
        _open_delete_dialog(df, str(dlg_nr))
    elif dlg_action == "detail" and dlg_nr:
        _open_detail_dialog(df, str(dlg_nr))


if __name__ == "__main__":
    main()
