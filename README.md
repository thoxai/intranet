# intranet – Domainübersicht 2026 (Lokales Docker-Projekt)

Rein Python-/Streamlit-basiertes Intranet-Dashboard mit modularer Ordnerstruktur für weitere Unterseiten.  
Läuft **ausschließlich lokal** im Docker-Container unter:

**`http://127.0.0.1:8001/intranet`**

> **Hinweis:** Dieses Repository enthält bewusst **keine Datenbank und keine echten Domain-/Scan-Daten**. Lokale Dateien unter `data/` sowie `.env`, `*.csv`, `*.json`, `*.xlsx` und `*.db` sind per `.gitignore` ausgeschlossen.

## Ordnerstruktur
```text
intranet/
├── Home.py                    # Startseite / Einstiegspunkt
├── pages/                     # Streamlit-Unterseiten (weitere einfach als 10_...py ergänzen)
│   ├── 1_Domainuebersicht.py  # Filter, Ampel-Status & Detailansicht
│   ├── 2_Statistik.py         # Hoster, CMS, Versions-Warnungen & IP-Cluster
│   ├── 3_Hardware.py          # Notebooks, Smartphones, Drucker & sonstige Hardware
│   ├── 4_Software.py          # Programme, Hersteller, Einsatzzweck & Lizenzen
│   ├── 5_Vertraege.py         # Handyverträge, Tarife, Kosten & Laufzeiten
│   ├── 6_Dokumente.py         # Dokumente-Ablage (PDF, MD, DOCX, XLSX, PPTX, ZIP) nach Kategorien
│   ├── 7_Aufgabenliste.py     # Aufgabenliste mit Filter, Statusfarben & Detail-Popup
│   ├── 8_Einstellungen.py     # PostgreSQL-Status, Migration, Backup-Sync & Export (CSV/XLSX)
│   └── 9_KI_Assistent.py      # Lokaler KI-Assistent (Mistral via Ollama, nur Projekttabellen)
├── src/                       # Gemeinsame Python-Funktionen & Module
│   ├── __init__.py
│   ├── aufgaben_store.py      # Aufgaben-Speicher (PostgreSQL + Backup-CSV)
│   ├── config.py              # Pfade, DATA_DIR, HOSTER_URLS, Version & Änderungsdatum
│   ├── data_loader.py         # Domains-Speicher (PostgreSQL + Backup-CSV) & XLSX-Export
│   ├── db.py                  # PostgreSQL-Verbindung & Health-Check (?health=db)
│   ├── db_schema.py           # Tabellen-Schema, CSV-Migration & Multi-Export
│   ├── dokumente_store.py     # Datei-Ablage, Kategorien & Titel-Auto-Erkennung
│   ├── inventar_store.py      # Inventar-Schema, CSV-Speicher, Historie & Checks
│   ├── inventar_ui.py         # Gemeinsame UI-Helfer & Export-Spalten (HW/SW/Verträge)
│   ├── ollama_chat.py         # Lokaler Ollama/Mistral-Client & Projekt-DB-Kontext
│   ├── version_checks.py      # PHP-, MySQL-/MariaDB- & CMS-Ampel
│   └── tech_scan.py           # Automatisierter Wappalyzer-Tech-Scanner
├── scripts/                   # Start-Skripte
│   ├── start.bat              # Windows (Docker Compose starten & Browser öffnen)
│   └── start.sh               # Linux / macOS
├── docs/                      # Dokumentation
│   ├── setup.md               # Installation, Start & Daten einbinden
│   ├── datenbank.md           # Optionale Profile für PostgreSQL & MariaDB
│   └── neue_unterseiten.md    # Anleitung zum Hinzufügen weiterer Unterseiten
├── data/                      # Lokale Daten (nicht im Git, nur .gitkeep)
├── Dockerfile
├── docker-compose.yml         # Gebunden an 127.0.0.1:8001/intranet
├── requirements.txt
├── .env.example
└── .gitignore
```

## Schnellstart
- **Windows:** Doppelklick auf `scripts\start.bat`
- **Linux / macOS:** `./scripts/start.sh` (oder `docker compose up --build -d`)

Weitere Details findest du in:
- [docs/setup.md](docs/setup.md)
- [docs/datenbank.md](docs/datenbank.md)
- [docs/neue_unterseiten.md](docs/neue_unterseiten.md)
