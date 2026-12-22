# Optionale Datenbanken (PostgreSQL / MariaDB)

Standardmäßig startet `docker compose up --build -d` **keine Datenbank**.  
Die Datenbank-Services sind über Docker Compose **Profile** vorbereitet und ausschließlich an `127.0.0.1` gebunden.

## Vorbereitung
```bash
cp .env.example .env
```
Passe die Passwörter in `.env` an (`.env` ist in `.gitignore` ausgeschlossen).

## PostgreSQL 16 aktivieren
```bash
docker compose --profile postgres up --build -d
```
- Lokaler Port: `127.0.0.1:5432`
- Python-Treiber (in `requirements.txt` kommentiert vorbereitet): `psycopg[binary]>=3.1.0`

## MariaDB 11.4 LTS aktivieren
```bash
docker compose --profile mariadb up --build -d
```
- Lokaler Port: `127.0.0.1:3306`
- Python-Treiber (in `requirements.txt` kommentiert vorbereitet): `pymysql>=1.1.0`
