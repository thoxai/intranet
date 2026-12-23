"""Gemeinsame UI-Hilfsfunktionen & Konstanten für Hardware, Software und Verträge."""

from __future__ import annotations

from datetime import date
from typing import Any, Callable, Dict, List, Optional

import pandas as pd
import streamlit as st

from src.inventar_store import (
    STATUS_OPTIONEN,
    delete_inventar_item,
    format_date_de,
    parse_date_safe,
    parse_history,
    transfer_inventar_owner,
)

HARDWARE_KATEGORIEN: List[str] = [
    "Notebook",
    "Smartphone",
    "Drucker",
    "Sonstige Hardware",
]

HARDWARE_EXPORT_COLS: Dict[str, str] = {
    "geraete_id": "Seriennummer",
    "kategorie": "Kategorie",
    "status": "Status",
    "hersteller": "Hersteller",
    "modell": "Modell",
    "bezeichnung": "Bezeichnung",
    "seriennummer": "ID",
    "imei": "IMEI",
    "rufnummer": "Rufnummer",
    "vertrags_id": "Verknüpfter Vertrag",
    "besitzer": "Besitzer",
    "vorbesitzer": "Vorbesitzer",
    "uebergabe_datum": "Übergabedatum",
    "abteilung": "Abteilung",
    "firma": "Firma",
    "standort": "Standort",
    "hostname": "Hostname",
    "mac_adresse": "MAC-Adresse",
    "betriebssystem": "Betriebssystem",
    "ram_speicher": "RAM / Speicher",
    "ip_adresse": "IP-Adresse",
    "anschluss_art": "Anschlussart",
    "toner_modell": "Toner-Modell",
    "zaehlerstand": "Zählerstand",
    "wartungsvertrag": "Wartungsvertrag",
    "kaufdatum": "Kaufdatum",
    "kaufpreis": "Kaufpreis (EUR)",
    "lieferant": "Lieferant",
    "rechnungsnr": "Rechnungsnr.",
    "garantie_bis": "Garantie bis",
    "notizen": "Notizen",
    "aktualisiert_am": "Aktualisiert am",
}

SOFTWARE_EXPORT_COLS: Dict[str, str] = {
    "geraete_id": "Software-ID",
    "modell": "Programm",
    "hersteller": "Hersteller",
    "bezeichnung": "Einsatzzweck",
    "standort": "Einsatzort",
    "status": "Status",
    "kaufdatum": "Kauf- / Lizenzdatum",
    "kaufpreis": "Lizenzkosten (EUR)",
    "lieferant": "Lieferant / Quelle",
    "rechnungsnr": "Lizenz- / Rechnungsnr.",
    "garantie_bis": "Lizenz gültig bis",
    "notizen": "Notizen / Lizenzhinweis",
    "aktualisiert_am": "Aktualisiert am",
}

VERTRAEGE_EXPORT_COLS: Dict[str, str] = {
    "geraete_id": "Vertrags-ID",
    "status": "Status",
    "anbieter": "Anbieter",
    "tarif": "Tarif",
    "bezeichnung": "Bezeichnung",
    "rufnummer": "Rufnummer",
    "datenvolumen": "Datenvolumen",
    "monatspreis": "Monatspreis (EUR)",
    "kaufdatum": "Vertragsbeginn",
    "vertragsende": "Vertragsende",
    "kuendigungsfrist": "Kündigungsfrist",
    "rechnungsnr": "Kunden- / Vertragsnr.",
    "sim_karten_nr": "SIM-Nr. (ICCID)",
    "geraet_verknuepft": "Verknüpftes Smartphone",
    "besitzer": "Besitzer",
    "vorbesitzer": "Vorbesitzer",
    "uebergabe_datum": "Übergabedatum",
    "abteilung": "Abteilung",
    "firma": "Firma",
    "standort": "Standort",
    "notizen": "Notizen",
    "aktualisiert_am": "Aktualisiert am",
}


def date_value(raw: str) -> Any:
    return parse_date_safe(raw)


def date_to_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, date):
        return val.isoformat()
    return str(val).strip()


def close_dialog(scope: str) -> None:
    st.session_state.pop(f"{scope}_dialog_action", None)
    st.session_state.pop(f"{scope}_dialog_id", None)
    if "inv_edit" in st.query_params:
        del st.query_params["inv_edit"]


def show_flash(scope: str) -> None:
    msg = st.session_state.pop(f"{scope}_flash_msg", None)
    if msg:
        st.success(msg)


def render_owner_history(raw_history: str) -> None:
    hist = parse_history(raw_history)
    if not hist:
        return
    with st.expander(f"Besitzer-Historie ({len(hist)})", expanded=False):
        for entry in reversed(hist):
            d_txt = format_date_de(entry.get("datum", ""))
            von = entry.get("von", "—")
            an = entry.get("an", "—")
            notiz_h = entry.get("notiz", "")
            suffix = f" *({notiz_h})*" if notiz_h else ""
            st.markdown(f"- **{d_txt}**: {von} → {an}{suffix}")


def render_action_bar(
    subset_df: pd.DataFrame,
    scope: str,
    add_label: str,
    label_fn: Callable[[pd.Series], str],
    empty_hint: str,
) -> None:
    b_add, b_sel, b_edit, b_del = st.columns([1.4, 2.6, 1.0, 1.0])
    if b_add.button(add_label, type="primary", width="stretch", key=f"{scope}_top_add_btn"):
        st.session_state[f"{scope}_dialog_action"] = "add"
        st.session_state.pop(f"{scope}_dialog_id", None)
        st.rerun()

    selected_id: Optional[str] = None
    if not subset_df.empty:
        sorted_all = subset_df.sort_values("geraete_id").reset_index(drop=True)
        opt_labels = [label_fn(r) for _, r in sorted_all.iterrows()]
        sel_i = b_sel.selectbox(
            "Eintrag wählen",
            range(len(opt_labels)),
            format_func=lambda i: opt_labels[i],
            label_visibility="collapsed",
            key=f"{scope}_top_sel_id",
        )
        selected_id = str(sorted_all.iloc[sel_i]["geraete_id"])
    else:
        b_sel.caption(empty_hint)

    if b_edit.button("✏️ Bearbeiten", disabled=selected_id is None, width="stretch", key=f"{scope}_top_edit_btn"):
        st.session_state[f"{scope}_dialog_action"] = "edit"
        st.session_state[f"{scope}_dialog_id"] = selected_id
        st.rerun()
    if b_del.button("🗑️ Löschen", disabled=selected_id is None, width="stretch", key=f"{scope}_top_del_btn"):
        st.session_state[f"{scope}_dialog_action"] = "delete"
        st.session_state[f"{scope}_dialog_id"] = selected_id
        st.rerun()


def render_delete_confirmation(
    full_df: pd.DataFrame,
    scope: str,
    original_id: str,
    id_label: str,
    display_fn: Callable[[pd.Series], str],
) -> None:
    matches = full_df.loc[full_df["geraete_id"].str.lower() == str(original_id).strip().lower()]
    if matches.empty:
        st.error(f"{id_label} **{original_id}** wurde nicht gefunden.")
        if st.button("Schließen", key=f"{scope}_del_notfound"):
            close_dialog(scope)
            st.rerun()
        return
    r = matches.iloc[0]
    st.warning(f"Möchtest du **{r['geraete_id']}** ({display_fn(r)}) wirklich unwiderruflich löschen?")
    c1, c2 = st.columns(2)
    if c1.button("🗑️ Endgültig löschen", type="primary", width="stretch", key=f"{scope}_del_confirm"):
        delete_inventar_item(full_df, str(r["geraete_id"]))
        st.session_state[f"{scope}_flash_msg"] = f"Eintrag **{r['geraete_id']}** wurde gelöscht."
        close_dialog(scope)
        st.rerun()
    if c2.button("Abbrechen", width="stretch", key=f"{scope}_del_cancel"):
        close_dialog(scope)
        st.rerun()


def render_inline_delete(
    full_df: pd.DataFrame,
    scope: str,
    original_id: str,
    fk: str,
    on_close_clear_dialog: bool,
) -> None:
    st.markdown("---")
    d1, d2 = st.columns([3, 1])
    confirm = d1.checkbox(
        f"Löschen bestätigen: **{original_id}** unwiderruflich entfernen",
        key=f"del_chk_{fk}",
    )
    if d2.button("🗑️ Löschen", disabled=not confirm, key=f"del_btn_{fk}", width="stretch"):
        delete_inventar_item(full_df, original_id)
        st.session_state[f"{scope}_flash_msg"] = f"Eintrag **{original_id}** wurde gelöscht."
        if on_close_clear_dialog:
            close_dialog(scope)
        st.rerun()


def render_transfer_tab(
    full_df: pd.DataFrame,
    subset_df: pd.DataFrame,
    scope: str,
    title: str,
    id_label: str,
    item_label_fn: Callable[[pd.Series], str],
) -> None:
    st.markdown(
        f'<div class="tpl-card-section">'
        f"<h3>🔄 {title}</h3>"
        f'<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Der bisherige Besitzer wird automatisch als '
        f"<strong>Vorbesitzer</strong> übernommen und mit Datum &amp; Notiz in der <strong>Besitzer-Historie</strong> protokolliert.</p>"
        f"</div>",
        unsafe_allow_html=True,
    )
    if subset_df.empty:
        st.info("Noch keine Einträge vorhanden.")
        return

    sorted_df = subset_df.sort_values("geraete_id").reset_index(drop=True)
    labels = [item_label_fn(r) for _, r in sorted_df.iterrows()]
    sel_i = st.selectbox("Eintrag auswählen", range(len(labels)), format_func=lambda i: labels[i], key=f"{scope}_transfer_sel")
    item = sorted_df.iloc[sel_i]

    k1, k2, k3 = st.columns(3)
    k1.metric(id_label, item["geraete_id"])
    k2.metric("Aktueller Besitzer", item["besitzer"] or "—")
    k3.metric("Bisheriger Vorbesitzer", item["vorbesitzer"] or "—")

    with st.form(f"{scope}_transfer_form"):
        c1, c2, c3 = st.columns(3)
        new_owner = c1.text_input("Neuer Besitzer", placeholder="Vor- und Nachname (leer = Rückgabe ins Lager)")
        handover_date = c2.date_input("Übergabedatum", value=date.today(), format="DD.MM.YYYY")
        new_status = c3.selectbox(
            "Neuer Status",
            ["(unverändert)"] + STATUS_OPTIONEN,
            index=STATUS_OPTIONEN.index("Im Einsatz") + 1,
        )
        c4, c5 = st.columns(2)
        new_standort = c4.text_input("Neuer Standort (optional)", value=item["standort"])
        note = c5.text_input("Notiz zur Übergabe", placeholder="z. B. inkl. Zubehör")

        if st.form_submit_button("🔄 Übergabe speichern", type="primary"):
            target_status = "" if new_status == "(unverändert)" else new_status
            if not new_owner.strip() and target_status == "Im Einsatz":
                target_status = "Lager / Frei"
            try:
                transfer_inventar_owner(
                    full_df,
                    geraete_id=item["geraete_id"],
                    new_owner=new_owner,
                    uebergabe_datum=handover_date.isoformat(),
                    new_standort=new_standort,
                    new_status=target_status,
                    notiz=note,
                )
                st.session_state[f"{scope}_flash_msg"] = f"Besitzerwechsel für **{item['geraete_id']}** gespeichert."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
