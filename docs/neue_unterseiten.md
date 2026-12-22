# Neue Unterseiten anlegen

Das Dashboard nutzt **Streamlit Multipage**: jede Python-Datei im Ordner `pages/` erscheint automatisch in der Seitenleiste.

## 1. Neue Seite erstellen
Lege z. B. `pages/3_NeueSeite.py` an:

```python
import streamlit as st
from src.data_loader import load_domain_context, show_no_data_hint


def main() -> None:
    st.set_page_config(page_title="Neue Seite – intranet", page_icon="🧩", layout="wide")
    st.title("Neue Unterseite")

    df, ip_map = load_domain_context()
    if df is None:
        show_no_data_hint()
        return

    st.write(f"Geladene Zeilen: {len(df)}")


if __name__ == "__main__":
    main()
```

## 2. Gemeinsame Funktionen auslagern
Wiederverwendbare Logik kommt in den Ordner `src/`, z. B.:
- `src/config.py` – Pfade & Konstanten
- `src/data_loader.py` – CSV- / Cache-Loading & Upload-Handling
- `src/version_checks.py` – Versions-Ampel für PHP, MySQL/MariaDB und CMS
- `src/tech_scan.py` – Automatisierter Wappalyzer-Scanner

## 3. Verlinkung auf der Startseite (optional)
In `Home.py` einfach einen `st.page_link("pages/3_NeueSeite.py", label="Neue Seite öffnen", icon="🧩")` ergänzen.

## 4. Container neu bauen
```bash
docker compose up --build -d
```
