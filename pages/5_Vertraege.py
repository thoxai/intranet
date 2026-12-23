"""Unterseite 5: Verträge (Handyverträge, Tarife, Rufnummern, Kosten & Laufzeiten)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

from src.config import FAVICON_PATH
from src.data_loader import XLSX_MIME, df_to_xlsx_bytes
from src.inventar_store import (
    INVENTAR_COLUMNS,
    days_until_expiry,
    format_date_de,
    format_euro,
    get_missing_fields,
    next_geraete_id,
    parse_euro,
    render_inventar_sidebar,
    upsert_inventar_item,
)
from src.inventar_ui import (
    VERTRAEGE_EXPORT_COLS,
    close_dialog,
    date_to_str,
    date_value,
    render_action_bar,
    render_delete_confirmation,
    render_inline_delete,
    render_owner_history,
    render_transfer_tab,
    show_flash,
)
from src.theme import apply_theme, render_header, render_vertraege_table

SCOPE = "vt"
VERTRAG_STATUS = ["Im Einsatz", "Lager / Frei", "Gekündigt", "Ausgemustert"]


def _vt_label(r: pd.Series) -> str:
    anb = r["anbieter"] or "-"
    ruf = r["rufnummer"] or r["tarif"] or r["bezeichnung"] or "-"
    return f"{r['geraete_id']} — {anb} | {ruf} ({r['besitzer'] or 'ohne Besitzer'})"


def _vt_display(r: pd.Series) -> str:
    parts = [r["anbieter"], r["tarif"] or r["bezeichnung"], r["rufnummer"]]
    return " · ".join(p for p in parts if p) or "Handyvertrag"


def _render_editor_fields(
    full_df: pd.DataFrame,
    original_id: Optional[str] = None,
    key_prefix: str = "vt_ed",
    show_delete: bool = True,
    on_close_clear_dialog: bool = False,
) -> None:
    is_edit = original_id is not None
    existing: Dict[str, str] = {c: "" for c in INVENTAR_COLUMNS}

    if is_edit:
        matches = full_df.loc[full_df["geraete_id"].str.lower() == str(original_id).strip().lower()]
        if matches.empty:
            st.error(f"Vertrags-ID **{original_id}** wurde nicht gefunden.")
            if on_close_clear_dialog and st.button("Schließen", key=f"{key_prefix}_nf_close"):
                close_dialog(SCOPE)
                st.rerun()
            return
        row = matches.iloc[0]
        original_id = str(row["geraete_id"])
        existing = {c: str(row.get(c, "")) for c in INVENTAR_COLUMNS}

    suggested_id = existing["geraete_id"] if is_edit else next_geraete_id(full_df, "Handyvertrag")
    smartphone_ids = [""] + sorted(
        full_df.loc[full_df["kategorie"] == "Smartphone", "geraete_id"].tolist()
    ) if not full_df.empty else [""]

    fk = f"{key_prefix}_{'edit_' + str(original_id) if is_edit else 'new'}"
    with st.form(f"form_{fk}", clear_on_submit=False):
        st.markdown("##### Vertragsdaten")
        a1, a2, a3, a4 = st.columns(4)
        geraete_id = a1.text_input("Vertrags-ID *", value=suggested_id, help="Eindeutige Kennung (z. B. HV-0001)")
        st_idx = VERTRAG_STATUS.index(existing["status"]) if existing["status"] in VERTRAG_STATUS else 0
        status = a2.selectbox("Status *", VERTRAG_STATUS, index=st_idx)
        bezeichnung = a3.text_input("Bezeichnung / Alias", value=existing["bezeichnung"], placeholder="z. B. Handyvertrag THE")
        firma = a4.text_input("Firma", value=existing["firma"])

        b1, b2, b3, b4 = st.columns(4)
        anbieter = b1.text_input("Anbieter *", value=existing["anbieter"], placeholder="z. B. Telekom, HIGH, Vodafone")
        tarif = b2.text_input("Tarifname", value=existing["tarif"], placeholder="z. B. Business Mobil M")
        rufnummer = b3.text_input("Rufnummer *", value=existing["rufnummer"], placeholder="+49 170 ...")
        datenvolumen = b4.text_input("Datenvolumen", value=existing["datenvolumen"], placeholder="z. B. 40 GB")

        st.markdown("##### Kosten & Laufzeit")
        f1, f2, f3, f4, f5 = st.columns(5)
        monatspreis = f1.text_input("Monatspreis (EUR)", value=existing["monatspreis"], placeholder="z. B. 39,95")
        vertragsbeginn = f2.date_input("Vertragsbeginn", value=date_value(existing["kaufdatum"]), format="DD.MM.YYYY")
        vertragsende = f3.date_input("Vertragsende", value=date_value(existing["vertragsende"]), format="DD.MM.YYYY")
        kuendigungsfrist = f4.text_input("Kündigungsfrist", value=existing["kuendigungsfrist"], placeholder="z. B. 1 Monat")
        rechnungsnr = f5.text_input("Kunden- / Vertragsnr.", value=existing["rechnungsnr"])

        st.markdown("##### SIM & Zuordnung")
        s1, s2, s3, s4 = st.columns(4)
        sim_karten_nr = s1.text_input("SIM-Karten-Nr. (ICCID)", value=existing["sim_karten_nr"])
        g_idx = smartphone_ids.index(existing["geraet_verknuepft"]) if existing["geraet_verknuepft"] in smartphone_ids else 0
        geraet_verknuepft = s2.selectbox("Verknüpftes Smartphone", smartphone_ids, index=g_idx)
        besitzer = s3.text_input("Aktueller Besitzer", value=existing["besitzer"], placeholder="Name oder Kürzel")
        vorbesitzer = s4.text_input("Vorbesitzer", value=existing["vorbesitzer"])

        o1, o2, o3 = st.columns(3)
        abteilung = o1.text_input("Abteilung", value=existing["abteilung"])
        standort = o2.text_input("Standort", value=existing["standort"], placeholder="z. B. Harbke")
        uebergabe_datum = o3.date_input("Übergabedatum", value=date_value(existing["uebergabe_datum"]), format="DD.MM.YYYY")

        st.caption("Hinweis: Aus Sicherheitsgründen bitte keine Klartext-PINs, PUKs oder Kundenpasswörter speichern.")
        notizen = st.text_area("Notizen (Tarifoptionen, Zusatz-SIM, Besonderheiten)", value=existing["notizen"], height=90)

        if is_edit:
            render_owner_history(existing["besitzer_historie"])

        col_save, col_cancel = st.columns(2)
        submitted = col_save.form_submit_button("💾 Speichern", type="primary", width="stretch")
        cancelled = col_cancel.form_submit_button("Abbrechen", width="stretch") if on_close_clear_dialog else False

        if cancelled:
            close_dialog(SCOPE)
            st.rerun()

        if submitted:
            record = dict(existing)
            record.update(
                {
                    "geraete_id": geraete_id.strip(),
                    "kategorie": "Handyvertrag",
                    "status": status,
                    "bezeichnung": bezeichnung.strip(),
                    "firma": firma.strip(),
                    "anbieter": anbieter.strip(),
                    "tarif": tarif.strip(),
                    "rufnummer": rufnummer.strip(),
                    "datenvolumen": datenvolumen.strip(),
                    "monatspreis": monatspreis.strip(),
                    "kaufdatum": date_to_str(vertragsbeginn),
                    "vertragsende": date_to_str(vertragsende),
                    "kuendigungsfrist": kuendigungsfrist.strip(),
                    "rechnungsnr": rechnungsnr.strip(),
                    "sim_karten_nr": sim_karten_nr.strip(),
                    "geraet_verknuepft": geraet_verknuepft.strip(),
                    "besitzer": besitzer.strip(),
                    "vorbesitzer": vorbesitzer.strip(),
                    "abteilung": abteilung.strip(),
                    "standort": standort.strip(),
                    "uebergabe_datum": date_to_str(uebergabe_datum),
                    "notizen": notizen.strip(),
                }
            )
            try:
                _, saved_id = upsert_inventar_item(full_df, record, original_id=original_id)
                st.session_state[f"{SCOPE}_flash_msg"] = f"Vertrag **{saved_id}** wurde gespeichert."
                if on_close_clear_dialog:
                    close_dialog(SCOPE)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    if show_delete and is_edit and original_id:
        render_inline_delete(full_df, SCOPE, original_id, fk, on_close_clear_dialog)


@st.dialog("➕ Vertrag hinzufügen", width="large")
def _open_add_dialog(full_df: pd.DataFrame) -> None:
    _render_editor_fields(full_df, original_id=None, key_prefix="vt_dlg_add", show_delete=False, on_close_clear_dialog=True)


@st.dialog("✏️ Vertrag bearbeiten", width="large")
def _open_edit_dialog(full_df: pd.DataFrame, original_id: str) -> None:
    _render_editor_fields(full_df, original_id=original_id, key_prefix="vt_dlg_edit", show_delete=True, on_close_clear_dialog=True)


@st.dialog("🗑️ Vertrag löschen", width="small")
def _open_delete_dialog(full_df: pd.DataFrame, original_id: str) -> None:
    render_delete_confirmation(full_df, SCOPE, original_id, "Vertrags-ID", _vt_display)


def _render_overview_tab(vt_df: pd.DataFrame) -> None:
    render_action_bar(
        vt_df,
        SCOPE,
        add_label="➕ Vertrag hinzufügen",
        label_fn=_vt_label,
        empty_hint="Noch keine Verträge vorhanden.",
    )
    if vt_df.empty:
        st.info("Noch keine Handyverträge vorhanden. Klicke auf **„➕ Vertrag hinzufügen“**.")
        return

    with st.expander("Filter", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        q = c1.text_input("Suche", placeholder="Vertrags-ID, Rufnr., Tarif, Besitzer ...", key="vt_q")
        sel_status = c2.selectbox("Status", ["Alle"] + sorted({v for v in vt_df["status"].unique() if v} | set(VERTRAG_STATUS)), key="vt_status_f")
        sel_anbieter = c3.selectbox("Anbieter", ["Alle"] + sorted({v for v in vt_df["anbieter"].unique() if v}), key="vt_anb_f")
        sel_besitzer = c4.selectbox("Besitzer", ["Alle"] + sorted({v for v in vt_df["besitzer"].unique() if v}), key="vt_bes_f")

    mask = pd.Series(True, index=vt_df.index)
    if sel_status != "Alle":
        mask &= vt_df["status"] == sel_status
    if sel_anbieter != "Alle":
        mask &= vt_df["anbieter"] == sel_anbieter
    if sel_besitzer != "Alle":
        mask &= vt_df["besitzer"] == sel_besitzer
    if q.strip():
        needle = q.strip().lower()
        search_cols = [
            "geraete_id", "bezeichnung", "anbieter", "tarif", "rufnummer",
            "sim_karten_nr", "geraet_verknuepft", "besitzer", "vorbesitzer", "notizen",
        ]
        hay = vt_df[search_cols].fillna("").agg(" ".join, axis=1).str.lower()
        mask &= hay.str.contains(needle, regex=False)

    filtered = vt_df[mask].sort_values("geraete_id").reset_index(drop=True)
    st.caption(f"{len(filtered)} von {len(vt_df)} Verträgen · Klick auf eine **Vertrags-ID** öffnet das editierbare Popup.")
    render_vertraege_table(filtered)

    cols = [c for c in VERTRAEGE_EXPORT_COLS if c in filtered.columns]
    export_df = filtered[cols].rename(columns=VERTRAEGE_EXPORT_COLS)
    st.download_button(
        label="Gefilterte Liste als XLSX exportieren",
        data=df_to_xlsx_bytes(export_df, sheet_name="Verträge"),
        file_name="vertraege_export.xlsx",
        mime=XLSX_MIME,
    )


def _render_analytics_tab(vt_df: pd.DataFrame) -> None:
    if vt_df.empty:
        st.info("Noch keine Vertragsdaten für die Auswertung vorhanden.")
        return

    active_df = vt_df[vt_df["status"] != "Gekündigt"]
    monthly_total = sum(parse_euro(v) for v in active_df["monatspreis"].tolist())
    yearly_total = monthly_total * 12

    incomplete_rows: List[Dict[str, str]] = []
    expiring_rows: List[Dict[str, Any]] = []
    for _, r in vt_df.iterrows():
        missing = get_missing_fields(r)
        if missing:
            incomplete_rows.append(
                {
                    "Vertrags-ID": r["geraete_id"],
                    "Anbieter": r["anbieter"] or "-",
                    "Rufnummer": r["rufnummer"] or "-",
                    "Besitzer": r["besitzer"] or "-",
                    "Offen": str(len(missing)),
                    "Fehlende Felder": ", ".join(missing),
                }
            )
        d = days_until_expiry(r)
        if d is not None and d <= 90 and r["status"] not in ("Ausgemustert", "Gekündigt"):
            expiring_rows.append(
                {
                    "Vertrags-ID": r["geraete_id"],
                    "Anbieter": r["anbieter"] or "-",
                    "Tarif": r["tarif"] or r["bezeichnung"] or "-",
                    "Besitzer": r["besitzer"] or "-",
                    "Vertragsende": format_date_de(r["vertragsende"]),
                    "Tage": d,
                    "Kündigungsfrist": r["kuendigungsfrist"] or "-",
                }
            )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Verträge gesamt", len(vt_df))
    k2.metric("Aktiv", int((vt_df["status"] == "Im Einsatz").sum()))
    k3.metric("Kosten / Monat", format_euro(monthly_total))
    k4.metric("Hochrechnung / Jahr", format_euro(yearly_total))

    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>Anbieter-Verteilung</h3></div>', unsafe_allow_html=True)
    st.bar_chart(vt_df["anbieter"].replace("", "Unbekannt").value_counts(), color="#0f766e")

    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>Auslaufende Verträge (≤ 90 Tage / überfällig)</h3></div>', unsafe_allow_html=True)
    if expiring_rows:
        st.dataframe(pd.DataFrame(expiring_rows).sort_values("Tage"), width="stretch", hide_index=True)
    else:
        st.success("Aktuell laufen keine Handyverträge innerhalb der nächsten 90 Tage aus.")

    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>Daten-Vollständigkeit</h3></div>', unsafe_allow_html=True)
    if incomplete_rows:
        st.dataframe(pd.DataFrame(incomplete_rows), width="stretch", hide_index=True)
    else:
        st.success("Alle Verträge sind vollständig ausgefüllt!")


def main() -> None:
    st.set_page_config(page_title="Verträge – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    full_df = render_inventar_sidebar()
    vt_df = full_df[full_df["kategorie"] == "Handyvertrag"].reset_index(drop=True) if not full_df.empty else full_df

    show_flash(SCOPE)

    active_df = vt_df[vt_df["status"] != "Gekündigt"] if not vt_df.empty else vt_df
    monthly_total = sum(parse_euro(v) for v in active_df["monatspreis"].tolist()) if not active_df.empty else 0.0

    pills = [
        ("Gesamt", len(vt_df)),
        ("Aktiv", int((vt_df["status"] == "Im Einsatz").sum()) if not vt_df.empty else 0),
        ("Gekündigt", int((vt_df["status"] == "Gekündigt").sum()) if not vt_df.empty else 0),
        ("Kosten / Monat", format_euro(monthly_total)),
    ]
    render_header(
        "Verträge",
        "Handyverträge, Tarife, Rufnummern, Laufzeiten & Smartphone-Zuordnung – Klick auf eine Vertrags-ID öffnet das editierbare Popup",
        pills=pills,
    )

    tab_overview, tab_form, tab_transfer, tab_analytics = st.tabs(
        ["📋 Übersicht & Filter", "➕ Neu / Bearbeiten", "🔄 Besitzerwechsel", "📊 Kosten & Fristen"]
    )
    with tab_overview:
        _render_overview_tab(vt_df)
    with tab_form:
        mode = st.radio("Aktion", ["Neuen Vertrag anlegen", "Bestehenden Vertrag bearbeiten"], horizontal=True, key="vt_form_mode")
        if mode == "Bestehenden Vertrag bearbeiten":
            if vt_df.empty:
                st.info("Noch keine Verträge zum Bearbeiten vorhanden.")
            else:
                sdf = vt_df.sort_values("geraete_id").reset_index(drop=True)
                opts = [_vt_label(r) for _, r in sdf.iterrows()]
                idx = st.selectbox("Eintrag auswählen", range(len(opts)), format_func=lambda i: opts[i], key="vt_edit_sel")
                _render_editor_fields(full_df, original_id=str(sdf.iloc[idx]["geraete_id"]), key_prefix="vt_tab_edit")
        else:
            _render_editor_fields(full_df, original_id=None, key_prefix="vt_tab_add", show_delete=False)
    with tab_transfer:
        render_transfer_tab(full_df, vt_df, SCOPE, "Vertragsübergabe / Besitzerwechsel", "Vertrags-ID", _vt_label)
    with tab_analytics:
        _render_analytics_tab(vt_df)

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
