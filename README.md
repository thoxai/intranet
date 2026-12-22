# intranet – Domainübersicht 2026 (Lokales Docker-Projekt)

Rein Python-/Streamlit-basiertes Intranet-Dashboard für die Domainübersicht und Tech-Scan-Auswertung.  
Läuft **ausschließlich lokal** im Docker-Container unter:

**`http://127.0.0.1:8000/intranet`**

> **Hinweis:** Dieses Repository enthält bewusst **keine Datenbank und keine echten Domain-/Scan-Daten**. Lokale Dateien unter `data/` sowie `.env`, `*.csv`, `*.json`, `*.xlsx` und `*.db` sind per `.gitignore` ausgeschlossen.

## Enthalten
- `app.py` – Streamlit-Dashboard (**Domainübersicht** inkl. Ampel-Status & Detailansicht sowie **Statistik**)
- `tech_scan.py` – Python-Scanner (`python-Wappalyzer`, SSL-/HTTP-Fallback, Versions- & Plugin-Prüfung)
- `Dockerfile` & `docker-compose.yml` – Lokales Docker-Setup (gebunden an `127.0.0.1:8000`, Pfad `/intranet`)
- `start.bat` / `start.sh` – Schnellstart für Windows bzw. Linux/macOS
- `requirements.txt` – Python-Abhängigkeiten (optional vorbereitete Kommentare für PostgreSQL / MariaDB)
- `.env.example` – Konfigurationsvorlage für optionale Datenbank-Profile

## Starten (ohne Datenbank)

### Windows
Doppelklick auf `start.bat` (erfordert Docker Desktop).

### Linux / macOS / Terminal
```bash
docker compose up --build -d
# oder: ./start.sh
```

Stoppen:
```bash
docker compose down
```

## Daten einbinden (lokal, nicht im Repo)
Entweder:
1. Deine lokale `domains_data.csv` (und optional `domains_ip_cache.json`) in den Ordner `./data/` legen und in der Seitenleiste **„Daten neu laden“** klicken, **oder**
2. die `domains_data.csv` direkt in der Seitenleiste über den **CSV-Upload** laden.

## Optionale Datenbank-Profile (PostgreSQL / MariaDB)
Standardmäßig startet **keine** Datenbank. Bei Bedarf einfach `.env.example` nach `.env` kopieren, Passwörter setzen und das gewünschte Profil aktivieren:

### Mit PostgreSQL 16
```bash
cp .env.example .env
docker compose --profile postgres up --build -d
```

### Mit MariaDB 11.4 LTS
```bash
cp .env.example .env
docker compose --profile mariadb up --build -d
```

*(Die Ports `5432` bzw. `3306` sind ebenfalls ausschließlich an `127.0.0.1` gebunden. In `requirements.txt` sind die Treiber `psycopg[binary]` und `pymysql` bereits kommentiert vorbereitet.)*
