# Setup & Start (lokal mit Docker)

Das Projekt läuft **ausschließlich lokal** im Docker-Container unter:

`http://127.0.0.1:8001/intranet`

## Starten (ohne Datenbank)

### Windows
Doppelklick auf `scripts\start.bat` (erfordert Docker Desktop).

### Linux / macOS
```bash
./scripts/start.sh
```
oder direkt im Projektroot:
```bash
docker compose up --build -d
```

## Stoppen
```bash
docker compose down
```

## Lokale Daten einbinden (nicht im Git-Repo)
- Lege `domains_data.csv` (und optional `domains_ip_cache.json`) in den Ordner `./data/` ab und klicke in der Seitenleiste auf **„Daten neu laden“**, **oder**
- lade die `domains_data.csv` direkt in der Seitenleiste über **„Lokale CSV laden (optional)“** hoch.

## Tech-Scan lokal ausführen (optional)
```bash
python src/tech_scan.py --xlsx data/Domainuebersicht_2026_aktualisiert.xlsx
```
