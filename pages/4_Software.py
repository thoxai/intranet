"""Unterseite 4: Software-Übersicht (Programme, Hersteller, Einsatzzweck, Einsatzort & Lizenzen)."""

from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd
import streamlit as st

from src.config import FAVICON_PATH
from src.data_loader import XLSX_MIME, df_to_xlsx_bytes
from src.inventar_store import (
    INVENTAR_COLUMNS,
    STATUS_OPTIONEN,
    format_euro,
    next_geraete_id,
    parse_euro,
    render_inventar_sidebar,
    upsert_inventar_item,
)
from src.inventar_ui import (
    SOFTWARE_EXPORT_COLS,
    close_dialog,
    date_to_str,
    date_value,
    render_action_bar,
    render_delete_confirmation,
    render_inline_delete,
    show_flash,
)
from src.theme import apply_theme, render_header, render_software_table

SCOPE = "sw"
SW_STATUS = ["Im Einsatz", "Lager / Frei", "Ausgemustert", "Gekündigt"]


def _sw_label(r: pd.Series) -> str:
    prog = r["modell"] or r["bezeichnung"] or "-"
    her = r["hersteller"] or "-"
    return f"{r['geraete_id']} — {prog} ({her})"


def _sw_display(r: pd.Series) -> str:
    return r["modell"] or r["bezeichnung"] or "Software"


def _render_editor_fields(
    full_df: pd.DataFrame,
    original_id: Optional[str] = None,
    key_prefix: str = "sw_ed",
    show_delete: bool = True,
    on_close_clear_dialog: bool = False,
) -> None:
    is_edit = original_id is not None
    existing: Dict[str, str] = {c: "" for c in INVENTAR_COLUMNS}

    if is_edit:
        matches = full_df.loc[full_df["geraete_id"].str.lower() == str(original_id).strip().lower()]
        if matches.empty:
            st.error(f"Software-Eintrag **{original_id}** wurde nicht gefunden.")
            if on_close_clear_dialog and st.button("Schließen", key=f"{key_prefix}_nf_close"):
                close_dialog(SCOPE)
                st.rerun()
            return
        row = matches.iloc[0]
        original_id = str(row["geraete_id"])
        existing = {c: str(row.get(c, "")) for c in INVENTAR_COLUMNS}

    suggested_id = existing["geraete_id"] if is_edit else next_geraete_id(full_df, "Software")
    fk = f"{key_prefix}_{'edit_' + str(original_id) if is_edit else 'new'}"

    with st.form(f"form_{fk}", clear_on_submit=False):
        st.markdown("##### Software-Daten")
        a1, a2, a3 = st.columns([1.2, 2.0, 1.2])
        geraete_id = a1.text_input("Software-ID *", value=suggested_id, help="Eindeutige Kennung (z. B. SW-0030)")
        programm = a2.text_input("Programmname *", value=existing["modell"], placeholder="z. B. Visual Studio Code")
        st_opts = list(dict.fromkeys(SW_STATUS + STATUS_OPTIONEN))
        st_idx = st_opts.index(existing["status"]) if existing["status"] in st_opts else 0
        status = a3.selectbox("Status *", st_opts, index=st_idx)

        b1, b2, b3 = st.columns([1.5, 2.0, 1.5])
        hersteller = b1.text_input("Hersteller", value=existing["hersteller"], placeholder="z. B. Microsoft, Adobe, FOSS")
        zweck = b2.text_input("Einsatzzweck", value=existing["bezeichnung"], placeholder="z. B. Code-Editor, Bildbearbeitung")
        einsatzort = b3.text_input("Einsatzort", value=existing["standort"], placeholder="z. B. Notebook, Smartphone, Server")

        st.markdown("##### Lizenz & Beschaffung (optional)")
        f1, f2, f3, f4, f5 = st.columns(5)
        kaufdatum = f1.date_input("Kauf- / Lizenzdatum", value=date_value(existing["kaufdatum"]), format="DD.MM.YYYY")
        kaufpreis = f2.text_input("Lizenzkosten (EUR)", value=existing["kaufpreis"], placeholder="z. B. 0,00")
        lieferant = f3.text_input("Lieferant / Quelle", value=existing["lieferant"])
        rechnungsnr = f4.text_input("Lizenz- / Rechnungsnr.", value=existing["rechnungsnr"])
        gueltig_bis = f5.date_input("Gültig bis", value=date_value(existing["garantie_bis"]), format="DD.MM.YYYY")

        notizen = st.text_area(
            "Notizen / Lizenzhinweis (z. B. „Lizenz: MIT“, Website, Version)",
            value=existing["notizen"],
            height=110,
        )

        col_save, col_cancel = st.columns(2)
        submitted = col_save.form_submit_button("💾 Speichern", type="primary", width="stretch")
        cancelled = col_cancel.form_submit_button("Abbrechen", width="stretch") if on_close_clear_dialog else False

        if cancelled:
            close_dialog(SCOPE)
            st.rerun()

        if submitted:
            if not programm.strip():
                st.error("Bitte einen Programmnamen eingeben.")
            else:
                record = dict(existing)
                record.update(
                    {
                        "geraete_id": geraete_id.strip(),
                        "kategorie": "Software",
                        "status": status,
                        "modell": programm.strip(),
                        "hersteller": hersteller.strip(),
                        "bezeichnung": zweck.strip(),
                        "standort": einsatzort.strip(),
                        "kaufdatum": date_to_str(kaufdatum),
                        "kaufpreis": kaufpreis.strip(),
                        "lieferant": lieferant.strip(),
                        "rechnungsnr": rechnungsnr.strip(),
                        "garantie_bis": date_to_str(gueltig_bis),
                        "notizen": notizen.strip(),
                    }
                )
                try:
                    _, saved_id = upsert_inventar_item(full_df, record, original_id=original_id)
                    st.session_state[f"{SCOPE}_flash_msg"] = f"Software **{programm.strip()}** ({saved_id}) wurde gespeichert."
                    if on_close_clear_dialog:
                        close_dialog(SCOPE)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    if show_delete and is_edit and original_id:
        render_inline_delete(full_df, SCOPE, original_id, fk, on_close_clear_dialog)


@st.dialog("➕ Software hinzufügen", width="large")
def _open_add_dialog(full_df: pd.DataFrame) -> None:
    _render_editor_fields(full_df, original_id=None, key_prefix="sw_dlg_add", show_delete=False, on_close_clear_dialog=True)


@st.dialog("✏️ Software bearbeiten", width="large")
def _open_edit_dialog(full_df: pd.DataFrame, original_id: str) -> None:
    _render_editor_fields(full_df, original_id=original_id, key_prefix="sw_dlg_edit", show_delete=True, on_close_clear_dialog=True)


@st.dialog("🗑️ Software löschen", width="small")
def _open_delete_dialog(full_df: pd.DataFrame, original_id: str) -> None:
    render_delete_confirmation(full_df, SCOPE, original_id, "Software-ID", _sw_display)


def _render_overview_tab(sw_df: pd.DataFrame) -> None:
    render_action_bar(
        sw_df,
        SCOPE,
        add_label="➕ Software hinzufügen",
        label_fn=_sw_label,
        empty_hint="Noch keine Software vorhanden.",
    )
    if sw_df.empty:
        st.info("Noch keine Software-Einträge vorhanden. Klicke auf **„➕ Software hinzufügen“**.")
        return

    with st.expander("Filter", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        q = c1.text_input("Suche", placeholder="Programm, Hersteller, Zweck, Lizenz ...", key="sw_q")
        sel_status = c2.selectbox("Status", ["Alle"] + sorted({v for v in sw_df["status"].unique() if v}), key="sw_status_f")
        sel_hersteller = c3.selectbox("Hersteller", ["Alle"] + sorted({v for v in sw_df["hersteller"].unique() if v}), key="sw_her_f")
        sel_ort = c4.selectbox("Einsatzort", ["Alle"] + sorted({v for v in sw_df["standort"].unique() if v}), key="sw_ort_f")

    mask = pd.Series(True, index=sw_df.index)
    if sel_status != "Alle":
        mask &= sw_df["status"] == sel_status
    if sel_hersteller != "Alle":
        mask &= sw_df["hersteller"] == sel_hersteller
    if sel_ort != "Alle":
        mask &= sw_df["standort"] == sel_ort
    if q.strip():
        needle = q.strip().lower()
        search_cols = ["geraete_id", "modell", "hersteller", "bezeichnung", "standort", "notizen"]
        hay = sw_df[search_cols].fillna("").agg(" ".join, axis=1).str.lower()
        mask &= hay.str.contains(needle, regex=False)

    filtered = sw_df[mask].sort_values("modell", key=lambda s: s.str.lower()).reset_index(drop=True)
    st.caption(f"{len(filtered)} von {len(sw_df)} Software-Einträgen · Klick auf eine **Software-ID** öffnet das editierbare Popup.")
    render_software_table(filtered)

    cols = [c for c in SOFTWARE_EXPORT_COLS if c in filtered.columns]
    export_df = filtered[cols].rename(columns=SOFTWARE_EXPORT_COLS)
    st.download_button(
        label="Gefilterte Liste als XLSX exportieren",
        data=df_to_xlsx_bytes(export_df, sheet_name="Software"),
        file_name="software_export.xlsx",
        mime=XLSX_MIME,
    )


def _render_analytics_tab(sw_df: pd.DataFrame) -> None:
    if sw_df.empty:
        st.info("Noch keine Software-Daten für die Auswertung vorhanden.")
        return

    total = len(sw_df)
    in_use = int((sw_df["status"] == "Im Einsatz").sum())
    providers = sw_df["hersteller"].replace("", pd.NA).dropna().nunique()
    costs = sum(parse_euro(v) for v in sw_df["kaufpreis"].tolist())

    missing_rows: List[Dict[str, str]] = []
    for _, r in sw_df.iterrows():
        missing = []
        if not r["hersteller"].strip():
            missing.append("Hersteller")
        if not r["bezeichnung"].strip():
            missing.append("Einsatzzweck")
        if not r["standort"].strip():
            missing.append("Einsatzort")
        if "lizenz" not in r["notizen"].lower():
            missing.append("Lizenzhinweis")
        if missing:
            missing_rows.append(
                {
                    "Software-ID": r["geraete_id"],
                    "Programm": _sw_display(r),
                    "Hersteller": r["hersteller"] or "-",
                    "Offen": str(len(missing)),
                    "Fehlende Angaben": ", ".join(missing),
                }
            )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Software gesamt", total)
    k2.metric("Im Einsatz", in_use)
    k3.metric("Hersteller", providers)
    k4.metric("Lizenzkosten (erfasst)", format_euro(costs))

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="tpl-card-section"><h3>Top Hersteller</h3></div>', unsafe_allow_html=True)
        st.bar_chart(sw_df["hersteller"].replace("", "Unbekannt").value_counts().head(12), color="#0f2942")
    with c2:
        st.markdown('<div class="tpl-card-section"><h3>Nach Einsatzort</h3></div>', unsafe_allow_html=True)
        st.bar_chart(sw_df["standort"].replace("", "Unbekannt").value_counts(), color="#0f766e")

    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>Fehlende Angaben (inkl. Lizenzhinweis)</h3></div>', unsafe_allow_html=True)
    if missing_rows:
        st.dataframe(pd.DataFrame(missing_rows), width="stretch", hide_index=True)
    else:
        st.success("Alle Software-Einträge sind vollständig ausgefüllt!")


def main() -> None:
    st.set_page_config(page_title="Software – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    full_df = render_inventar_sidebar()
    sw_df = full_df[full_df["kategorie"] == "Software"].reset_index(drop=True) if not full_df.empty else full_df

    show_flash(SCOPE)

    pills = [
        ("Gesamt", len(sw_df)),
        ("Im Einsatz", int((sw_df["status"] == "Im Einsatz").sum()) if not sw_df.empty else 0),
        ("Hersteller", sw_df["hersteller"].replace("", pd.NA).dropna().nunique() if not sw_df.empty else 0),
        ("Einsatzorte", sw_df["standort"].replace("", pd.NA).dropna().nunique() if not sw_df.empty else 0),
    ]
    render_header(
        "Software",
        "Programme, Hersteller, Einsatzzweck, Einsatzorte & Lizenzen – Klick auf eine Software-ID öffnet das editierbare Popup",
        pills=pills,
    )

    tab_overview, tab_form, tab_analytics = st.tabs(
        ["📋 Übersicht & Filter", "➕ Neu / Bearbeiten", "📊 Auswertung & Lücken"]
    )
    with tab_overview:
        _render_overview_tab(sw_df)
    with tab_form:
        mode = st.radio("Aktion", ["Neue Software anlegen", "Bestehende Software bearbeiten"], horizontal=True, key="sw_form_mode")
        if mode == "Bestehende Software bearbeiten":
            if sw_df.empty:
                st.info("Noch keine Software zum Bearbeiten vorhanden.")
            else:
                sdf = sw_df.sort_values("geraete_id").reset_index(drop=True)
                opts = [_sw_label(r) for _, r in sdf.iterrows()]
                idx = st.selectbox("Eintrag auswählen", range(len(opts)), format_func=lambda i: opts[i], key="sw_edit_sel")
                _render_editor_fields(full_df, original_id=str(sdf.iloc[idx]["geraete_id"]), key_prefix="sw_tab_edit")
        else:
            _render_editor_fields(full_df, original_id=None, key_prefix="sw_tab_add", show_delete=False)
    with tab_analytics:
        _render_analytics_tab(sw_df)

    qp_edit = st.query_params.get("inv_edit")
    dlg_action = st.session_state.get(f"{SCOPE}_dialog_action")
    dlg_id = st.session_state.get(f"{SCOPE}_dialog_id")

    if dlg_action == "add":
        _open_add_dialog(full_df)
    elif dlg_action == "edit" and dlg_id:
        _open_edit_dialog(full_df, str(dlg_id))
    elif dlg_action == "delete" and dlg_id:
        _open_delete_dialog(full_df, str(dlg_id))
    elif qp_edit:
        _open_edit_dialog(full_df, str(qp_edit))


if __name__ == "__main__":
    main()
