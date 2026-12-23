"""Unterseite 3: Hardware-Inventar (Notebooks, Smartphones, Drucker & Sonstige Hardware)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

from src.config import FAVICON_PATH
from src.data_loader import XLSX_MIME, df_to_xlsx_bytes
from src.inventar_store import (
    ANSCHLUSS_OPTIONEN,
    INVENTAR_COLUMNS,
    STATUS_OPTIONEN,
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
    HARDWARE_EXPORT_COLS,
    HARDWARE_KATEGORIEN,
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
from src.theme import apply_theme, render_hardware_table, render_header

SCOPE = "hw"


def _hw_label(r: pd.Series) -> str:
    dev = f"{r['hersteller']} {r['modell']}".strip() or r["bezeichnung"] or "-"
    return f"{r['geraete_id']} — {r['kategorie']} | {dev} ({r['besitzer'] or 'ohne Besitzer'})"


def _hw_display(r: pd.Series) -> str:
    return f"{r['hersteller']} {r['modell']}".strip() or r["bezeichnung"] or r["kategorie"]


def _render_editor_fields(
    full_df: pd.DataFrame,
    original_id: Optional[str] = None,
    key_prefix: str = "hw_ed",
    show_delete: bool = True,
    on_close_clear_dialog: bool = False,
) -> None:
    is_edit = original_id is not None
    existing: Dict[str, str] = {c: "" for c in INVENTAR_COLUMNS}

    if is_edit:
        matches = full_df.loc[full_df["geraete_id"].str.lower() == str(original_id).strip().lower()]
        if matches.empty:
            st.error(f"Eintrag **{original_id}** wurde nicht gefunden.")
            if on_close_clear_dialog and st.button("Schließen", key=f"{key_prefix}_nf_close"):
                close_dialog(SCOPE)
                st.rerun()
            return
        row = matches.iloc[0]
        original_id = str(row["geraete_id"])
        existing = {c: str(row.get(c, "")) for c in INVENTAR_COLUMNS}
        default_kat = existing["kategorie"] if existing["kategorie"] in HARDWARE_KATEGORIEN else HARDWARE_KATEGORIEN[0]
    else:
        default_kat = HARDWARE_KATEGORIEN[0]

    kategorie = st.selectbox(
        "Kategorie *",
        HARDWARE_KATEGORIEN,
        index=HARDWARE_KATEGORIEN.index(default_kat),
        key=f"{key_prefix}_kat_{original_id or 'new'}",
    )

    suggested_id = existing["geraete_id"] if is_edit else next_geraete_id(full_df, kategorie)
    vertrags_ids = [""] + sorted(
        full_df.loc[full_df["kategorie"] == "Handyvertrag", "geraete_id"].tolist()
    ) if not full_df.empty else [""]

    fk = f"{key_prefix}_{'edit_' + str(original_id) if is_edit else 'new'}_{kategorie}"
    with st.form(f"form_{fk}", clear_on_submit=False):
        st.markdown("##### Stammdaten")
        a1, a2, a3, a4 = st.columns(4)
        geraete_id = a1.text_input("Seriennummer *", value=suggested_id, help="Eindeutige Kennung (z. B. PF6GD587, NB-0001)")
        status_idx = STATUS_OPTIONEN.index(existing["status"]) if existing["status"] in STATUS_OPTIONEN else 0
        status = a2.selectbox("Status *", STATUS_OPTIONEN, index=status_idx)
        bezeichnung = a3.text_input("Bezeichnung / Alias", value=existing["bezeichnung"], placeholder="z. B. notebook-kca / Empfangsdrucker")
        firma = a4.text_input("Firma", value=existing["firma"])

        b1, b2, b3, b4 = st.columns(4)
        hersteller = b1.text_input("Hersteller", value=existing["hersteller"], placeholder="z. B. Lenovo, Samsung, HP")
        modell = b2.text_input("Modell", value=existing["modell"], placeholder="z. B. ThinkPad L590")
        seriennummer = b3.text_input("ID", value=existing["seriennummer"], help="z. B. Windows-Geräte-ID / UUID")
        standort = b4.text_input("Standort / Raum", value=existing["standort"], placeholder="z. B. Harbke – Raum 2.25")

        st.markdown("##### Besitzer & Übergabe")
        o1, o2, o3, o4 = st.columns(4)
        besitzer = o1.text_input("Aktueller Besitzer", value=existing["besitzer"], placeholder="Name oder Kürzel")
        vorbesitzer = o2.text_input("Vorbesitzer", value=existing["vorbesitzer"])
        uebergabe_datum = o3.date_input("Übergabedatum", value=date_value(existing["uebergabe_datum"]), format="DD.MM.YYYY")
        abteilung = o4.text_input("Abteilung", value=existing["abteilung"])

        st.markdown("##### Beschaffung & Garantie")
        f1, f2, f3, f4, f5 = st.columns(5)
        kaufdatum = f1.date_input("Kaufdatum", value=date_value(existing["kaufdatum"]), format="DD.MM.YYYY")
        kaufpreis = f2.text_input("Kaufpreis (EUR)", value=existing["kaufpreis"], placeholder="z. B. 1499,00")
        lieferant = f3.text_input("Lieferant / Händler", value=existing["lieferant"])
        rechnungsnr = f4.text_input("Rechnungsnr.", value=existing["rechnungsnr"])
        garantie_bis = f5.date_input("Garantie bis", value=date_value(existing["garantie_bis"]), format="DD.MM.YYYY")

        hostname = existing["hostname"]
        mac_adresse = existing["mac_adresse"]
        betriebssystem = existing["betriebssystem"]
        ram_speicher = existing["ram_speicher"]
        imei = existing["imei"]
        rufnummer = existing["rufnummer"]
        vertrags_id = existing["vertrags_id"]
        ip_adresse = existing["ip_adresse"]
        anschluss_art = existing["anschluss_art"]
        toner_modell = existing["toner_modell"]
        zaehlerstand = existing["zaehlerstand"]
        wartungsvertrag = existing["wartungsvertrag"]

        st.markdown(f"##### Technische Details ({kategorie})")
        if kategorie == "Notebook":
            t1, t2, t3, t4 = st.columns(4)
            hostname = t1.text_input("Hostname", value=existing["hostname"], placeholder="z. B. notebook-kca")
            mac_adresse = t2.text_input("MAC-Adresse", value=existing["mac_adresse"])
            betriebssystem = t3.text_input("Betriebssystem", value=existing["betriebssystem"], placeholder="z. B. Windows 11 Pro")
            ram_speicher = t4.text_input("RAM / Speicher", value=existing["ram_speicher"], placeholder="z. B. 32 GB / 512 GB SSD")
        elif kategorie == "Smartphone":
            t1, t2, t3, t4 = st.columns(4)
            imei = t1.text_input("IMEI", value=existing["imei"])
            rufnummer = t2.text_input("Rufnummer", value=existing["rufnummer"], placeholder="+49 170 ...")
            v_idx = vertrags_ids.index(existing["vertrags_id"]) if existing["vertrags_id"] in vertrags_ids else 0
            vertrags_id = t3.selectbox("Verknüpfter Vertrag", vertrags_ids, index=v_idx)
            mac_adresse = t4.text_input("WLAN-MAC", value=existing["mac_adresse"])
            st.caption("Hinweis: Aus Sicherheitsgründen bitte keine Klartext-PINs/PUKs oder Passwörter eintragen.")
        elif kategorie == "Drucker":
            t1, t2, t3, t4, t5 = st.columns(5)
            ip_adresse = t1.text_input("IP-Adresse", value=existing["ip_adresse"], placeholder="192.168.1.50")
            mac_adresse = t2.text_input("MAC-Adresse", value=existing["mac_adresse"])
            a_idx = ANSCHLUSS_OPTIONEN.index(existing["anschluss_art"]) if existing["anschluss_art"] in ANSCHLUSS_OPTIONEN else 0
            anschluss_art = t3.selectbox("Anschlussart", ANSCHLUSS_OPTIONEN, index=a_idx)
            toner_modell = t4.text_input("Toner- / Tintenmodell", value=existing["toner_modell"])
            zaehlerstand = t5.text_input("Zählerstand", value=existing["zaehlerstand"], placeholder="z. B. 12450")
            wartungsvertrag = st.text_input("Wartungsvertrag / Service-Anbieter", value=existing["wartungsvertrag"])
        else:  # Sonstige Hardware
            t1, t2, t3, t4 = st.columns(4)
            hostname = t1.text_input("Hostname", value=existing["hostname"])
            mac_adresse = t2.text_input("MAC-Adresse", value=existing["mac_adresse"])
            a_idx = ANSCHLUSS_OPTIONEN.index(existing["anschluss_art"]) if existing["anschluss_art"] in ANSCHLUSS_OPTIONEN else 0
            anschluss_art = t3.selectbox("Anschlussart", ANSCHLUSS_OPTIONEN, index=a_idx)
            ram_speicher = t4.text_input("RAM / Speicher (optional)", value=existing["ram_speicher"])

        notizen = st.text_area("Notizen (Zubehör, Zustand, CPU, Besonderheiten)", value=existing["notizen"], height=90)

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
                    "kategorie": kategorie,
                    "status": status,
                    "bezeichnung": bezeichnung.strip(),
                    "hersteller": hersteller.strip(),
                    "modell": modell.strip(),
                    "seriennummer": seriennummer.strip(),
                    "firma": firma.strip(),
                    "abteilung": abteilung.strip(),
                    "standort": standort.strip(),
                    "besitzer": besitzer.strip(),
                    "vorbesitzer": vorbesitzer.strip(),
                    "uebergabe_datum": date_to_str(uebergabe_datum),
                    "kaufdatum": date_to_str(kaufdatum),
                    "kaufpreis": kaufpreis.strip(),
                    "lieferant": lieferant.strip(),
                    "rechnungsnr": rechnungsnr.strip(),
                    "garantie_bis": date_to_str(garantie_bis),
                    "hostname": hostname.strip(),
                    "mac_adresse": mac_adresse.strip(),
                    "betriebssystem": betriebssystem.strip(),
                    "ram_speicher": ram_speicher.strip(),
                    "imei": imei.strip(),
                    "rufnummer": rufnummer.strip(),
                    "vertrags_id": vertrags_id.strip(),
                    "ip_adresse": ip_adresse.strip(),
                    "anschluss_art": anschluss_art.strip(),
                    "toner_modell": toner_modell.strip(),
                    "zaehlerstand": zaehlerstand.strip(),
                    "wartungsvertrag": wartungsvertrag.strip(),
                    "notizen": notizen.strip(),
                }
            )
            try:
                _, saved_id = upsert_inventar_item(full_df, record, original_id=original_id)
                st.session_state[f"{SCOPE}_flash_msg"] = f"Hardware-Eintrag **{saved_id}** wurde gespeichert."
                if on_close_clear_dialog:
                    close_dialog(SCOPE)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    if show_delete and is_edit and original_id:
        render_inline_delete(full_df, SCOPE, original_id, fk, on_close_clear_dialog)


@st.dialog("➕ Hardware hinzufügen", width="large")
def _open_add_dialog(full_df: pd.DataFrame) -> None:
    _render_editor_fields(full_df, original_id=None, key_prefix="hw_dlg_add", show_delete=False, on_close_clear_dialog=True)


@st.dialog("✏️ Hardware bearbeiten", width="large")
def _open_edit_dialog(full_df: pd.DataFrame, original_id: str) -> None:
    _render_editor_fields(full_df, original_id=original_id, key_prefix="hw_dlg_edit", show_delete=True, on_close_clear_dialog=True)


@st.dialog("🗑️ Hardware löschen", width="small")
def _open_delete_dialog(full_df: pd.DataFrame, original_id: str) -> None:
    render_delete_confirmation(full_df, SCOPE, original_id, "Seriennummer", _hw_display)


def _render_overview_tab(hw_df: pd.DataFrame) -> None:
    render_action_bar(
        hw_df,
        SCOPE,
        add_label="➕ Hardware hinzufügen",
        label_fn=_hw_label,
        empty_hint="Noch keine Hardware vorhanden.",
    )
    if hw_df.empty:
        st.info("Noch keine Hardware-Einträge vorhanden. Klicke auf **„➕ Hardware hinzufügen“**.")
        return

    with st.expander("Filter", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        q = c1.text_input("Suche", placeholder="Seriennummer, Modell, ID, Besitzer ...", key="hw_q")
        sel_kat = c2.selectbox("Kategorie", ["Alle"] + HARDWARE_KATEGORIEN, key="hw_kat_f")
        sel_status = c3.selectbox(
            "Status",
            ["Alle"] + sorted({v for v in hw_df["status"].unique() if v} | set(STATUS_OPTIONEN)),
            key="hw_status_f",
        )
        sel_besitzer = c4.selectbox("Besitzer", ["Alle"] + sorted({v for v in hw_df["besitzer"].unique() if v}), key="hw_bes_f")

    mask = pd.Series(True, index=hw_df.index)
    if sel_kat != "Alle":
        mask &= hw_df["kategorie"] == sel_kat
    if sel_status != "Alle":
        mask &= hw_df["status"] == sel_status
    if sel_besitzer != "Alle":
        mask &= hw_df["besitzer"] == sel_besitzer
    if q.strip():
        needle = q.strip().lower()
        search_cols = [
            "geraete_id", "bezeichnung", "hersteller", "modell", "seriennummer",
            "besitzer", "vorbesitzer", "standort", "hostname", "imei", "rufnummer",
            "ip_adresse", "notizen",
        ]
        hay = hw_df[search_cols].fillna("").agg(" ".join, axis=1).str.lower()
        mask &= hay.str.contains(needle, regex=False)

    filtered = hw_df[mask].sort_values(["kategorie", "geraete_id"]).reset_index(drop=True)
    st.caption(f"{len(filtered)} von {len(hw_df)} Hardware-Einträgen · Klick auf eine **Seriennummer** öffnet das editierbare Popup.")
    render_hardware_table(filtered)

    cols = [c for c in HARDWARE_EXPORT_COLS if c in filtered.columns]
    export_df = filtered[cols].rename(columns=HARDWARE_EXPORT_COLS)
    st.download_button(
        label="Gefilterte Liste als XLSX exportieren",
        data=df_to_xlsx_bytes(export_df, sheet_name="Hardware"),
        file_name="hardware_export.xlsx",
        mime=XLSX_MIME,
    )


def _render_analytics_tab(hw_df: pd.DataFrame) -> None:
    if hw_df.empty:
        st.info("Noch keine Hardware-Daten für die Auswertung vorhanden.")
        return

    total = len(hw_df)
    in_use = int((hw_df["status"] == "Im Einsatz").sum())
    total_purchase = sum(parse_euro(v) for v in hw_df["kaufpreis"].tolist())

    incomplete_rows: List[Dict[str, str]] = []
    expiring_rows: List[Dict[str, Any]] = []
    for _, r in hw_df.iterrows():
        missing = get_missing_fields(r)
        if missing:
            incomplete_rows.append(
                {
                    "Seriennummer": r["geraete_id"],
                    "Kategorie": r["kategorie"],
                    "Gerät": _hw_display(r),
                    "Besitzer": r["besitzer"] or "-",
                    "Offen": str(len(missing)),
                    "Fehlende Felder": ", ".join(missing),
                }
            )
        d = days_until_expiry(r)
        if d is not None and d <= 90 and r["status"] not in ("Ausgemustert", "Gekündigt"):
            expiring_rows.append(
                {
                    "Seriennummer": r["geraete_id"],
                    "Kategorie": r["kategorie"],
                    "Gerät": _hw_display(r),
                    "Besitzer": r["besitzer"] or "-",
                    "Garantie bis": format_date_de(r["garantie_bis"]),
                    "Tage": d,
                }
            )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Hardware gesamt", total)
    k2.metric("Im Einsatz", in_use)
    k3.metric("Anschaffungswert", format_euro(total_purchase))
    k4.metric("Mit fehlenden Daten", len(incomplete_rows))

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="tpl-card-section"><h3>Verteilung nach Kategorie</h3></div>', unsafe_allow_html=True)
        st.bar_chart(hw_df["kategorie"].replace("", "Unbekannt").value_counts(), color="#0f2942")
    with c2:
        st.markdown('<div class="tpl-card-section"><h3>Verteilung nach Status</h3></div>', unsafe_allow_html=True)
        st.bar_chart(hw_df["status"].replace("", "Unbekannt").value_counts(), color="#0f766e")

    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>Ablaufende Garantien (≤ 90 Tage / überfällig)</h3></div>', unsafe_allow_html=True)
    if expiring_rows:
        st.dataframe(pd.DataFrame(expiring_rows).sort_values("Tage"), width="stretch", hide_index=True)
    else:
        st.success("Aktuell laufen keine Hardware-Garantien innerhalb der nächsten 90 Tage ab.")

    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>Daten-Vollständigkeit</h3></div>', unsafe_allow_html=True)
    if incomplete_rows:
        st.dataframe(pd.DataFrame(incomplete_rows), width="stretch", hide_index=True)
    else:
        st.success("Alle Hardware-Einträge sind vollständig ausgefüllt!")


def main() -> None:
    st.set_page_config(page_title="Hardware – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    full_df = render_inventar_sidebar()
    hw_df = full_df[full_df["kategorie"].isin(HARDWARE_KATEGORIEN)].reset_index(drop=True) if not full_df.empty else full_df

    show_flash(SCOPE)

    pills = [
        ("Gesamt", len(hw_df)),
        ("Notebooks", int((hw_df["kategorie"] == "Notebook").sum()) if not hw_df.empty else 0),
        ("Smartphones", int((hw_df["kategorie"] == "Smartphone").sum()) if not hw_df.empty else 0),
        ("Drucker", int((hw_df["kategorie"] == "Drucker").sum()) if not hw_df.empty else 0),
        ("Sonstige", int((hw_df["kategorie"] == "Sonstige Hardware").sum()) if not hw_df.empty else 0),
    ]
    render_header(
        "Hardware",
        "Notebooks, Smartphones, Drucker & sonstige Hardware – Klick auf eine Seriennummer öffnet das editierbare Popup",
        pills=pills,
    )

    tab_overview, tab_form, tab_transfer, tab_analytics = st.tabs(
        ["📋 Übersicht & Filter", "➕ Neu / Bearbeiten", "🔄 Besitzerwechsel", "📊 Auswertung & Lücken"]
    )
    with tab_overview:
        _render_overview_tab(hw_df)
    with tab_form:
        mode = st.radio("Aktion", ["Neue Hardware anlegen", "Bestehende Hardware bearbeiten"], horizontal=True, key="hw_form_mode")
        if mode == "Bestehende Hardware bearbeiten":
            if hw_df.empty:
                st.info("Noch keine Hardware zum Bearbeiten vorhanden.")
            else:
                sdf = hw_df.sort_values("geraete_id").reset_index(drop=True)
                opts = [_hw_label(r) for _, r in sdf.iterrows()]
                idx = st.selectbox("Eintrag auswählen", range(len(opts)), format_func=lambda i: opts[i], key="hw_edit_sel")
                _render_editor_fields(full_df, original_id=str(sdf.iloc[idx]["geraete_id"]), key_prefix="hw_tab_edit")
        else:
            _render_editor_fields(full_df, original_id=None, key_prefix="hw_tab_add", show_delete=False)
    with tab_transfer:
        render_transfer_tab(full_df, hw_df, SCOPE, "Hardware-Übergabe / Besitzerwechsel", "Seriennummer", _hw_label)
    with tab_analytics:
        _render_analytics_tab(hw_df)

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
