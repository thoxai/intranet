"""Unterseite 3: IT-Inventarliste mit editierbarem Popup, Hinzufügen- & Löschen-Buttons."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

from src.config import FAVICON_PATH
from src.inventar_store import (
    ANSCHLUSS_OPTIONEN,
    INVENTAR_COLUMNS,
    KATEGORIEN,
    STATUS_OPTIONEN,
    days_until_expiry,
    delete_inventar_item,
    format_date_de,
    format_euro,
    get_missing_fields,
    next_geraete_id,
    parse_date_safe,
    parse_euro,
    parse_history,
    render_inventar_sidebar,
    transfer_inventar_owner,
    upsert_inventar_item,
)
from src.theme import apply_theme, render_header, render_inventar_table


def _date_value(raw: str) -> Any:
    return parse_date_safe(raw)


def _date_to_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, date):
        return val.isoformat()
    return str(val).strip()


def _close_dialog() -> None:
    """Schließt ein offenes Popup sauber und entfernt den Query-Parameter."""
    st.session_state.pop("inv_dialog_action", None)
    st.session_state.pop("inv_dialog_id", None)
    if "inv_edit" in st.query_params:
        del st.query_params["inv_edit"]


def _render_editor_fields(
    df: pd.DataFrame,
    original_id: Optional[str] = None,
    key_prefix: str = "ed",
    show_delete: bool = True,
    on_close_clear_dialog: bool = False,
) -> None:
    """Rendert alle editierbaren Inventarfelder inkl. Speichern & optional Löschen."""
    is_edit = original_id is not None
    existing: Dict[str, str] = {c: "" for c in INVENTAR_COLUMNS}

    if is_edit:
        matches = df.loc[df["geraete_id"].str.lower() == str(original_id).strip().lower()]
        if matches.empty:
            st.error(f"Eintrag **{original_id}** wurde nicht gefunden.")
            if on_close_clear_dialog and st.button("Schließen", key=f"{key_prefix}_notfound_close"):
                _close_dialog()
                st.rerun()
            return
        row = matches.iloc[0]
        original_id = str(row["geraete_id"])
        existing = {c: str(row.get(c, "")) for c in INVENTAR_COLUMNS}
        default_kat = existing["kategorie"] if existing["kategorie"] in KATEGORIEN else KATEGORIEN[0]
    else:
        default_kat = KATEGORIEN[0]

    kat_idx = KATEGORIEN.index(default_kat)
    kategorie = st.selectbox(
        "Kategorie *",
        KATEGORIEN,
        index=kat_idx,
        key=f"{key_prefix}_kat_{original_id or 'new'}",
    )

    suggested_id = existing["geraete_id"] if is_edit else next_geraete_id(df, kategorie)

    # Querverknüpfung Smartphone <-> Handyvertrag
    vertrags_ids = [""] + sorted(
        df.loc[df["kategorie"] == "Handyvertrag", "geraete_id"].tolist()
    ) if not df.empty else [""]
    geraete_ids = [""] + sorted(
        df.loc[df["kategorie"] == "Smartphone", "geraete_id"].tolist()
    ) if not df.empty else [""]

    fk = f"{key_prefix}_{'edit_' + str(original_id) if is_edit else 'new'}_{kategorie}"

    with st.form(f"form_{fk}", clear_on_submit=False):
        st.markdown("##### Stammdaten")
        a1, a2, a3, a4 = st.columns(4)
        geraete_id = a1.text_input("Geräte-ID *", value=suggested_id, help="Eindeutige Inventarnummer (z. B. NB-0001)")
        status_idx = STATUS_OPTIONEN.index(existing["status"]) if existing["status"] in STATUS_OPTIONEN else 0
        status = a2.selectbox("Status *", STATUS_OPTIONEN, index=status_idx)
        bezeichnung = a3.text_input("Bezeichnung / Alias", value=existing["bezeichnung"], placeholder="z. B. notebook-kca / Empfangsdrucker")
        firma = a4.text_input("Firma", value=existing["firma"])

        b1, b2, b3, b4 = st.columns(4)
        hersteller = b1.text_input("Hersteller", value=existing["hersteller"], placeholder="z. B. Lenovo, Apple, HP")
        modell = b2.text_input("Modell / Programmname", value=existing["modell"], placeholder="z. B. ThinkPad L590")
        seriennummer = b3.text_input("Seriennummer (S/N)", value=existing["seriennummer"])
        standort = b4.text_input("Standort / Raum", value=existing["standort"], placeholder="z. B. Harbke – Raum 2.25")

        st.markdown("##### Besitzer & Übergabe")
        o1, o2, o3, o4 = st.columns(4)
        besitzer = o1.text_input("Aktueller Besitzer", value=existing["besitzer"], placeholder="Name oder Kürzel")
        vorbesitzer = o2.text_input(
            "Vorbesitzer",
            value=existing["vorbesitzer"],
            help="Wird beim Ändern des Besitzers automatisch befüllt, kann aber auch manuell angepasst werden.",
        )
        uebergabe_datum = o3.date_input("Übergabedatum", value=_date_value(existing["uebergabe_datum"]), format="DD.MM.YYYY")
        abteilung = o4.text_input("Abteilung", value=existing["abteilung"])

        st.markdown("##### Beschaffung & Laufzeit")
        f1, f2, f3, f4, f5 = st.columns(5)
        kaufdatum = f1.date_input("Kauf- / Vertragsbeginn", value=_date_value(existing["kaufdatum"]), format="DD.MM.YYYY")
        kaufpreis = f2.text_input("Kaufpreis (EUR)", value=existing["kaufpreis"], placeholder="z. B. 1499,00")
        lieferant = f3.text_input("Lieferant / Händler", value=existing["lieferant"])
        rechnungsnr = f4.text_input("Rechnungs- / Kunden-Nr.", value=existing["rechnungsnr"])
        garantie_bis = f5.date_input("Garantie bis", value=_date_value(existing["garantie_bis"]), format="DD.MM.YYYY")

        # Kategorie-spezifische Felder
        hostname = existing["hostname"]
        mac_adresse = existing["mac_adresse"]
        betriebssystem = existing["betriebssystem"]
        ram_speicher = existing["ram_speicher"]
        imei = existing["imei"]
        rufnummer = existing["rufnummer"]
        vertrags_id = existing["vertrags_id"]
        anbieter = existing["anbieter"]
        tarif = existing["tarif"]
        sim_karten_nr = existing["sim_karten_nr"]
        datenvolumen = existing["datenvolumen"]
        monatspreis = existing["monatspreis"]
        vertragsende = _date_value(existing["vertragsende"])
        kuendigungsfrist = existing["kuendigungsfrist"]
        geraet_verknuepft = existing["geraet_verknuepft"]
        ip_adresse = existing["ip_adresse"]
        anschluss_art = existing["anschluss_art"]
        toner_modell = existing["toner_modell"]
        zaehlerstand = existing["zaehlerstand"]
        wartungsvertrag = existing["wartungsvertrag"]

        st.markdown(f"##### Details für: {kategorie}")
        if kategorie in ("Notebook", "Sonstige Hardware"):
            t1, t2, t3, t4 = st.columns(4)
            hostname = t1.text_input("Hostname", value=existing["hostname"], placeholder="z. B. notebook-kca")
            mac_adresse = t2.text_input("MAC-Adresse", value=existing["mac_adresse"])
            betriebssystem = t3.text_input("Betriebssystem", value=existing["betriebssystem"], placeholder="z. B. Windows 11 Pro")
            ram_speicher = t4.text_input("RAM / Speicher", value=existing["ram_speicher"], placeholder="z. B. 16 GB / 512 GB SSD")
            if kategorie == "Sonstige Hardware":
                a_idx = ANSCHLUSS_OPTIONEN.index(existing["anschluss_art"]) if existing["anschluss_art"] in ANSCHLUSS_OPTIONEN else 0
                anschluss_art = st.selectbox("Anschlussart", ANSCHLUSS_OPTIONEN, index=a_idx)
        elif kategorie == "Smartphone":
            t1, t2, t3, t4 = st.columns(4)
            imei = t1.text_input("IMEI", value=existing["imei"])
            rufnummer = t2.text_input("Rufnummer", value=existing["rufnummer"], placeholder="+49 170 ...")
            v_idx = vertrags_ids.index(existing["vertrags_id"]) if existing["vertrags_id"] in vertrags_ids else 0
            vertrags_id = t3.selectbox("Verknüpfter Handyvertrag", vertrags_ids, index=v_idx)
            mac_adresse = t4.text_input("WLAN-MAC (optional)", value=existing["mac_adresse"])
            st.caption("Hinweis: Aus Sicherheitsgründen bitte keine Klartext-PINs/PUKs oder Passwörter eintragen.")
        elif kategorie == "Handyvertrag":
            t1, t2, t3, t4 = st.columns(4)
            rufnummer = t1.text_input("Rufnummer *", value=existing["rufnummer"], placeholder="+49 170 ...")
            anbieter = t2.text_input("Anbieter", value=existing["anbieter"], placeholder="z. B. Telekom, Vodafone")
            tarif = t3.text_input("Tarifname", value=existing["tarif"], placeholder="z. B. Business Mobil M")
            datenvolumen = t4.text_input("Datenvolumen", value=existing["datenvolumen"], placeholder="z. B. 40 GB")
            t5, t6, t7, t8, t9 = st.columns(5)
            monatspreis = t5.text_input("Monatspreis (EUR)", value=existing["monatspreis"], placeholder="z. B. 39,95")
            vertragsende = t6.date_input("Vertragsende", value=_date_value(existing["vertragsende"]), format="DD.MM.YYYY")
            kuendigungsfrist = t7.text_input("Kündigungsfrist", value=existing["kuendigungsfrist"], placeholder="z. B. 1 Monat")
            sim_karten_nr = t8.text_input("SIM-Nr. (ICCID)", value=existing["sim_karten_nr"])
            g_idx = geraete_ids.index(existing["geraet_verknuepft"]) if existing["geraet_verknuepft"] in geraete_ids else 0
            geraet_verknuepft = t9.selectbox("Verknüpftes Smartphone", geraete_ids, index=g_idx)
            st.caption("Hinweis: Aus Sicherheitsgründen bitte keine Klartext-PINs/PUKs oder Kundenpasswörter speichern.")
        elif kategorie == "Drucker":
            t1, t2, t3, t4, t5 = st.columns(5)
            ip_adresse = t1.text_input("IP-Adresse", value=existing["ip_adresse"], placeholder="192.168.1.50")
            mac_adresse = t2.text_input("MAC-Adresse", value=existing["mac_adresse"])
            a_idx = ANSCHLUSS_OPTIONEN.index(existing["anschluss_art"]) if existing["anschluss_art"] in ANSCHLUSS_OPTIONEN else 0
            anschluss_art = t3.selectbox("Anschlussart", ANSCHLUSS_OPTIONEN, index=a_idx)
            toner_modell = t4.text_input("Toner- / Tintenmodell", value=existing["toner_modell"])
            zaehlerstand = t5.text_input("Zählerstand", value=existing["zaehlerstand"], placeholder="z. B. 12450")
            wartungsvertrag = st.text_input("Wartungsvertrag / Service-Anbieter", value=existing["wartungsvertrag"])
        elif kategorie == "Software":
            st.caption("Tipp: Programmname bei „Modell“, Einsatzzweck bei „Bezeichnung“, Einsatzort bei „Standort“ und Lizenzhinweise in den Notizen eintragen.")

        notizen = st.text_area("Notizen (Zubehör, Zustand, CPU, Lizenz, Besonderheiten)", value=existing["notizen"], height=90)

        # Besitzer-Historie nur bei bestehenden Einträgen anzeigen
        if is_edit:
            hist = parse_history(existing["besitzer_historie"])
            if hist:
                with st.expander(f"Besitzer-Historie ({len(hist)})", expanded=False):
                    for entry in reversed(hist):
                        d_txt = format_date_de(entry.get("datum", ""))
                        von = entry.get("von", "—")
                        an = entry.get("an", "—")
                        notiz_h = entry.get("notiz", "")
                        suffix = f" *({notiz_h})*" if notiz_h else ""
                        st.markdown(f"- **{d_txt}**: {von} → {an}{suffix}")

        col_save, col_cancel = st.columns([1, 1])
        submitted = col_save.form_submit_button("💾 Speichern", type="primary", width="stretch")
        cancelled = col_cancel.form_submit_button("Abbrechen", width="stretch") if on_close_clear_dialog else False

        if cancelled:
            _close_dialog()
            st.rerun()

        if submitted:
            record = {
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
                "uebergabe_datum": _date_to_str(uebergabe_datum),
                "besitzer_historie": existing["besitzer_historie"],
                "kaufdatum": _date_to_str(kaufdatum),
                "kaufpreis": kaufpreis.strip(),
                "lieferant": lieferant.strip(),
                "rechnungsnr": rechnungsnr.strip(),
                "garantie_bis": _date_to_str(garantie_bis),
                "hostname": hostname.strip(),
                "mac_adresse": mac_adresse.strip(),
                "betriebssystem": betriebssystem.strip(),
                "ram_speicher": ram_speicher.strip(),
                "imei": imei.strip(),
                "rufnummer": rufnummer.strip(),
                "vertrags_id": vertrags_id.strip(),
                "anbieter": anbieter.strip(),
                "tarif": tarif.strip(),
                "sim_karten_nr": sim_karten_nr.strip(),
                "datenvolumen": datenvolumen.strip(),
                "monatspreis": monatspreis.strip(),
                "vertragsende": _date_to_str(vertragsende),
                "kuendigungsfrist": kuendigungsfrist.strip(),
                "geraet_verknuepft": geraet_verknuepft.strip(),
                "ip_adresse": ip_adresse.strip(),
                "anschluss_art": anschluss_art.strip(),
                "toner_modell": toner_modell.strip(),
                "zaehlerstand": zaehlerstand.strip(),
                "wartungsvertrag": wartungsvertrag.strip(),
                "notizen": notizen.strip(),
            }
            try:
                _, saved_id = upsert_inventar_item(df, record, original_id=original_id)
                st.session_state["inv_flash_msg"] = f"Eintrag **{saved_id}** wurde gespeichert."
                if on_close_clear_dialog:
                    _close_dialog()
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    if show_delete and is_edit and original_id:
        st.markdown("---")
        d1, d2 = st.columns([3, 1])
        confirm = d1.checkbox(
            f"Löschen bestätigen: **{original_id}** unwiderruflich entfernen",
            key=f"del_chk_{fk}",
        )
        if d2.button("🗑️ Löschen", disabled=not confirm, key=f"del_btn_{fk}", width="stretch"):
            delete_inventar_item(df, original_id)
            st.session_state["inv_flash_msg"] = f"Eintrag **{original_id}** wurde gelöscht."
            if on_close_clear_dialog:
                _close_dialog()
            st.rerun()


@st.dialog("➕ Gerät / Eintrag hinzufügen", width="large")
def _open_add_dialog(df: pd.DataFrame) -> None:
    _render_editor_fields(df, original_id=None, key_prefix="dlg_add", show_delete=False, on_close_clear_dialog=True)


@st.dialog("✏️ Eintrag bearbeiten", width="large")
def _open_edit_dialog(df: pd.DataFrame, original_id: str) -> None:
    _render_editor_fields(df, original_id=original_id, key_prefix="dlg_edit", show_delete=True, on_close_clear_dialog=True)


@st.dialog("🗑️ Gerät löschen", width="small")
def _open_delete_dialog(df: pd.DataFrame, original_id: str) -> None:
    matches = df.loc[df["geraete_id"].str.lower() == str(original_id).strip().lower()]
    if matches.empty:
        st.error(f"Eintrag **{original_id}** wurde nicht gefunden.")
        if st.button("Schließen"):
            _close_dialog()
            st.rerun()
        return
    r = matches.iloc[0]
    label = f"{r['hersteller']} {r['modell']}".strip() or r["bezeichnung"] or r["kategorie"]
    st.warning(f"Möchtest du **{r['geraete_id']}** ({label}) wirklich unwiderruflich aus der Inventarliste löschen?")
    c1, c2 = st.columns(2)
    if c1.button("🗑️ Endgültig löschen", type="primary", width="stretch"):
        delete_inventar_item(df, str(r["geraete_id"]))
        st.session_state["inv_flash_msg"] = f"Eintrag **{r['geraete_id']}** wurde gelöscht."
        _close_dialog()
        st.rerun()
    if c2.button("Abbrechen", width="stretch"):
        _close_dialog()
        st.rerun()


def _render_overview_tab(df: pd.DataFrame) -> None:
    # Aktionsleiste über der Tabelle: Hinzufügen, Bearbeiten, Löschen
    b_add, b_sel, b_edit, b_del = st.columns([1.3, 2.7, 1.0, 1.0])
    if b_add.button("➕ Gerät hinzufügen", type="primary", width="stretch", key="top_add_btn"):
        st.session_state["inv_dialog_action"] = "add"
        st.session_state.pop("inv_dialog_id", None)
        st.rerun()

    selected_id: Optional[str] = None
    if not df.empty:
        sorted_all = df.sort_values("geraete_id").reset_index(drop=True)
        opt_labels = sorted_all.apply(
            lambda r: f"{r['geraete_id']} — {r['kategorie']} | {r['hersteller']} {r['modell']} ({r['besitzer'] or 'ohne Besitzer'})",
            axis=1,
        ).tolist()
        sel_i = b_sel.selectbox(
            "Eintrag wählen",
            range(len(opt_labels)),
            format_func=lambda i: opt_labels[i],
            label_visibility="collapsed",
            key="top_sel_id",
        )
        selected_id = str(sorted_all.iloc[sel_i]["geraete_id"])
    else:
        b_sel.caption("Noch keine Geräte vorhanden.")

    if b_edit.button("✏️ Bearbeiten", disabled=selected_id is None, width="stretch", key="top_edit_btn"):
        st.session_state["inv_dialog_action"] = "edit"
        st.session_state["inv_dialog_id"] = selected_id
        st.rerun()
    if b_del.button("🗑️ Löschen", disabled=selected_id is None, width="stretch", key="top_del_btn"):
        st.session_state["inv_dialog_action"] = "delete"
        st.session_state["inv_dialog_id"] = selected_id
        st.rerun()

    if df.empty:
        st.info(
            "Noch keine Inventareinträge vorhanden. Klicke auf **„➕ Gerät hinzufügen“** "
            "oder importiere links in der Seitenleiste eine CSV-Datei."
        )
        return

    with st.expander("Filter", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        q = c1.text_input("Suche", placeholder="ID, Modell, S/N, Besitzer, Rufnr. ...")
        sel_kat = c2.selectbox("Kategorie", ["Alle"] + KATEGORIEN)
        sel_status = c3.selectbox("Status", ["Alle"] + sorted({v for v in df["status"].unique() if v} | set(STATUS_OPTIONEN)))
        besitzer_opts = sorted({v for v in df["besitzer"].unique() if v})
        sel_besitzer = c4.selectbox("Besitzer", ["Alle"] + besitzer_opts)

        c5, c6, c7, c8 = st.columns(4)
        standort_opts = sorted({v for v in df["standort"].unique() if v})
        sel_standort = c5.selectbox("Standort", ["Alle"] + standort_opts)
        firma_opts = sorted({v for v in df["firma"].unique() if v})
        sel_firma = c6.selectbox("Firma", ["Alle"] + firma_opts)
        only_missing = c7.checkbox("Nur unvollständige Daten", value=False)
        only_expiring = c8.checkbox("Garantie / Vertrag ≤ 90 Tage", value=False)

    mask = pd.Series(True, index=df.index)
    if sel_kat != "Alle":
        mask &= df["kategorie"] == sel_kat
    if sel_status != "Alle":
        mask &= df["status"] == sel_status
    if sel_besitzer != "Alle":
        mask &= df["besitzer"] == sel_besitzer
    if sel_standort != "Alle":
        mask &= df["standort"] == sel_standort
    if sel_firma != "Alle":
        mask &= df["firma"] == sel_firma
    if only_missing:
        mask &= df.apply(lambda r: len(get_missing_fields(r)) > 0, axis=1)
    if only_expiring:
        mask &= df.apply(lambda r: (d := days_until_expiry(r)) is not None and d <= 90, axis=1)
    if q.strip():
        needle = q.strip().lower()
        search_cols = [
            "geraete_id",
            "bezeichnung",
            "hersteller",
            "modell",
            "seriennummer",
            "besitzer",
            "vorbesitzer",
            "standort",
            "firma",
            "hostname",
            "imei",
            "rufnummer",
            "anbieter",
            "tarif",
            "ip_adresse",
            "notizen",
        ]
        hay = df[search_cols].fillna("").agg(" ".join, axis=1).str.lower()
        mask &= hay.str.contains(needle, regex=False)

    filtered = df[mask].sort_values(["kategorie", "geraete_id"]).reset_index(drop=True)
    st.caption(
        f"{len(filtered)} von {len(df)} Einträgen angezeigt · Klick auf eine **Geräte-ID** öffnet das editierbare Popup."
    )
    render_inventar_table(filtered, use_query_edit=True)

    csv_bytes = filtered[INVENTAR_COLUMNS].to_csv(sep=";", index=False, encoding="utf-8-sig").encode("utf-8-sig")
    st.download_button(
        label="Gefilterte Inventarliste exportieren (CSV)",
        data=csv_bytes,
        file_name="inventar_export.csv",
        mime="text/csv",
    )


def _render_form_tab(df: pd.DataFrame) -> None:
    mode = st.radio(
        "Aktion",
        ["Neuen Eintrag anlegen", "Bestehenden Eintrag bearbeiten"],
        horizontal=True,
        key="inv_form_mode",
    )

    if mode == "Bestehenden Eintrag bearbeiten":
        if df.empty:
            st.info("Noch keine Einträge zum Bearbeiten vorhanden.")
            return
        sorted_df = df.sort_values("geraete_id").reset_index(drop=True)
        options = sorted_df.apply(
            lambda r: f"{r['geraete_id']} — {r['kategorie']} | {r['hersteller']} {r['modell']} ({r['besitzer'] or 'ohne Besitzer'})",
            axis=1,
        ).tolist()
        sel_idx = st.selectbox(
            "Eintrag auswählen",
            range(len(options)),
            format_func=lambda i: options[i],
            key="inv_edit_sel",
        )
        original_id = str(sorted_df.iloc[sel_idx]["geraete_id"])
        _render_editor_fields(df, original_id=original_id, key_prefix="tab_edit", show_delete=True, on_close_clear_dialog=False)
    else:
        _render_editor_fields(df, original_id=None, key_prefix="tab_add", show_delete=False, on_close_clear_dialog=False)


def _render_transfer_tab(df: pd.DataFrame) -> None:
    st.markdown(
        '<div class="tpl-card-section">'
        "<h3>🔄 Schneller Besitzerwechsel / Geräteübergabe</h3>"
        '<p style="color:#5a6d7c;font-size:0.88rem;margin:0;">Der bisherige Besitzer wird automatisch als '
        "<strong>Vorbesitzer</strong> übernommen und mit Datum &amp; Notiz in der <strong>Besitzer-Historie</strong> protokolliert.</p>"
        "</div>",
        unsafe_allow_html=True,
    )
    if df.empty:
        st.info("Noch keine Inventareinträge vorhanden.")
        return

    sorted_df = df.sort_values("geraete_id").reset_index(drop=True)
    labels = sorted_df.apply(
        lambda r: f"{r['geraete_id']} — {r['kategorie']} | {r['hersteller']} {r['modell']} (Besitzer: {r['besitzer'] or '—'})",
        axis=1,
    ).tolist()
    sel_i = st.selectbox("Gerät / Vertrag auswählen", range(len(labels)), format_func=lambda i: labels[i], key="inv_transfer_sel")
    item = sorted_df.iloc[sel_i]

    k1, k2, k3 = st.columns(3)
    k1.metric("Geräte-ID", item["geraete_id"])
    k2.metric("Aktueller Besitzer", item["besitzer"] or "—")
    k3.metric("Bisheriger Vorbesitzer", item["vorbesitzer"] or "—")

    with st.form("inv_transfer_form"):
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
        note = c5.text_input("Notiz zur Übergabe", placeholder="z. B. inkl. Netzteil & Tasche")

        if st.form_submit_button("🔄 Übergabe speichern", type="primary"):
            target_status = "" if new_status == "(unverändert)" else new_status
            if not new_owner.strip() and target_status == "Im Einsatz":
                target_status = "Lager / Frei"
            try:
                transfer_inventar_owner(
                    df,
                    geraete_id=item["geraete_id"],
                    new_owner=new_owner,
                    uebergabe_datum=handover_date.isoformat(),
                    new_standort=new_standort,
                    new_status=target_status,
                    notiz=note,
                )
                st.session_state["inv_flash_msg"] = f"Besitzerwechsel für **{item['geraete_id']}** gespeichert."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))


def _render_analytics_tab(df: pd.DataFrame) -> None:
    if df.empty:
        st.info("Noch keine Daten für die Auswertung vorhanden.")
        return

    total = len(df)
    in_use = int((df["status"] == "Im Einsatz").sum())
    total_purchase = sum(parse_euro(v) for v in df["kaufpreis"].tolist())
    monthly_contracts = sum(
        parse_euro(r["monatspreis"])
        for _, r in df.iterrows()
        if r["kategorie"] == "Handyvertrag" and r["status"] != "Gekündigt"
    )
    incomplete_rows: List[Dict[str, str]] = []
    for _, r in df.iterrows():
        missing = get_missing_fields(r)
        if missing:
            incomplete_rows.append(
                {
                    "Geräte-ID": r["geraete_id"],
                    "Kategorie": r["kategorie"],
                    "Gerät / Tarif": f"{r['hersteller']} {r['modell']}".strip() or r["tarif"] or r["bezeichnung"] or "-",
                    "Besitzer": r["besitzer"] or "-",
                    "Anzahl": str(len(missing)),
                    "Fehlende Felder": ", ".join(missing),
                }
            )

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Einträge gesamt", total)
    k2.metric("Im Einsatz", in_use)
    k3.metric("Anschaffungswert", format_euro(total_purchase))
    k4.metric("Mobilfunk / Monat", format_euro(monthly_contracts))
    k5.metric("Mit fehlenden Daten", len(incomplete_rows))

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="tpl-card-section"><h3>Verteilung nach Kategorie</h3></div>', unsafe_allow_html=True)
        st.bar_chart(df["kategorie"].replace("", "Unbekannt").value_counts(), color="#0f2942")
    with c2:
        st.markdown('<div class="tpl-card-section"><h3>Verteilung nach Status</h3></div>', unsafe_allow_html=True)
        st.bar_chart(df["status"].replace("", "Unbekannt").value_counts(), color="#0f766e")

    # Ablaufende Garantien & Verträge
    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>Ablaufende Garantien &amp; Verträge (≤ 90 Tage / überfällig)</h3></div>', unsafe_allow_html=True)
    expiring: List[Dict[str, Any]] = []
    for _, r in df.iterrows():
        d = days_until_expiry(r)
        if d is not None and d <= 90 and r["status"] not in ("Ausgemustert", "Gekündigt"):
            kat = r["kategorie"]
            raw_date = r["vertragsende"] if kat == "Handyvertrag" else r["garantie_bis"]
            expiring.append(
                {
                    "Geräte-ID": r["geraete_id"],
                    "Kategorie": kat,
                    "Gerät / Tarif": f"{r['hersteller']} {r['modell']}".strip() or r["tarif"] or r["bezeichnung"] or "-",
                    "Besitzer": r["besitzer"] or "-",
                    "Datum": format_date_de(raw_date),
                    "Tage": d,
                    "Kündigungsfrist": r["kuendigungsfrist"] if kat == "Handyvertrag" else "-",
                }
            )
    if expiring:
        exp_df = pd.DataFrame(expiring).sort_values("Tage")
        st.dataframe(exp_df, width="stretch", hide_index=True)
    else:
        st.success("Aktuell laufen keine Garantien oder Verträge innerhalb der nächsten 90 Tage ab.")

    # Daten-Vollständigkeit
    st.write("")
    st.markdown('<div class="tpl-card-section"><h3>Daten-Vollständigkeit (was noch an Daten fehlt)</h3></div>', unsafe_allow_html=True)
    if incomplete_rows:
        st.dataframe(pd.DataFrame(incomplete_rows), width="stretch", hide_index=True)
    else:
        st.success("Alle Einträge sind vollständig ausgefüllt!")


def main() -> None:
    st.set_page_config(page_title="Inventarliste – EVENTUS Intranet", page_icon=str(FAVICON_PATH), layout="wide")
    apply_theme()

    df = render_inventar_sidebar()

    # Feedback-Meldung nach Speichern / Löschen / Übergabe anzeigen
    flash = st.session_state.pop("inv_flash_msg", None)
    if flash:
        st.success(flash)

    pills = [
        ("Gesamt", len(df)),
        ("Notebooks", int((df["kategorie"] == "Notebook").sum()) if not df.empty else 0),
        ("Smartphones", int((df["kategorie"] == "Smartphone").sum()) if not df.empty else 0),
        ("Verträge", int((df["kategorie"] == "Handyvertrag").sum()) if not df.empty else 0),
        ("Drucker", int((df["kategorie"] == "Drucker").sum()) if not df.empty else 0),
        ("Sonstige", int((df["kategorie"] == "Sonstige Hardware").sum()) if not df.empty else 0),
        ("Software", int((df["kategorie"] == "Software").sum()) if not df.empty else 0),
    ]
    render_header(
        "IT-Inventarliste",
        "Notebooks, Smartphones, Handyverträge, Drucker & Hardware – Klick auf eine Geräte-ID öffnet das editierbare Popup",
        pills=pills,
    )

    tab_overview, tab_form, tab_transfer, tab_analytics = st.tabs(
        [
            "📋 Übersicht & Filter",
            "➕ Neu / Bearbeiten",
            "🔄 Besitzerwechsel",
            "📊 Auswertung & Lücken",
        ]
    )

    with tab_overview:
        _render_overview_tab(df)
    with tab_form:
        _render_form_tab(df)
    with tab_transfer:
        _render_transfer_tab(df)
    with tab_analytics:
        _render_analytics_tab(df)

    # Popups aus Aktionsleiste oder Klick auf Geräte-ID (?inv_edit=...) öffnen
    qp_edit = st.query_params.get("inv_edit")
    dlg_action = st.session_state.get("inv_dialog_action")
    dlg_id = st.session_state.get("inv_dialog_id")

    if dlg_action == "add":
        _open_add_dialog(df)
    elif dlg_action == "edit" and dlg_id:
        _open_edit_dialog(df, str(dlg_id))
    elif dlg_action == "delete" and dlg_id:
        _open_delete_dialog(df, str(dlg_id))
    elif qp_edit:
        _open_edit_dialog(df, str(qp_edit))


if __name__ == "__main__":
    main()
