# Lokale Docker-Installation im Netzwerk freigeben

Diese Anleitung beschreibt, wie andere Personen im selben Netzwerk (LAN/WLAN/VPN) auf die lokale Docker-Installation des EVENTUS-Intranets zugreifen können.

## 1. Port in `docker-compose.yml` öffnen

Standardmäßig ist der Container in `docker-compose.yml` nur an den eigenen Rechner (`127.0.0.1`) gebunden:

```yaml
    ports:
      - "127.0.0.1:8001:8000"
```

Ändere die Zeile auf:

```yaml
    ports:
      - "8001:8000"
```

> **Hinweis:** Der PostgreSQL-Port (`5432`) bleibt weiterhin auf `127.0.0.1`, damit die Datenbank nicht im Netzwerk offen steht.

## 2. Container neu starten

In PowerShell im Projektordner (`C:\thedev\python\intranet`) ausführen:

```powershell
docker compose up -d
```

## 3. Eigene LAN-IP herausfinden

```powershell
ipconfig
```

Notiere dir die **IPv4-Adresse** deines aktiven Netzwerkadapters (z. B. `192.168.178.42`).

## 4. Windows-Firewall freigeben

In **PowerShell als Administrator** ausführen:

```powershell
New-NetFirewallRule -DisplayName "EVENTUS Intranet (8001)" -Direction Inbound -Protocol TCP -LocalPort 8001 -Action Allow -Profile Private
```

> **Hinweis:** Durch `-Profile Private` gilt die Freigabe nur in privaten/Büro-Netzwerken und nicht in öffentlichen WLANs.

Um die Regel später wieder zu entfernen:

```powershell
Remove-NetFirewallRule -DisplayName "EVENTUS Intranet (8001)"
```

## 5. Aufruf durch Kollegen

Andere Geräte im selben Netzwerk öffnen im Browser:

```text
http://<DEINE-IP>:8001/intranet
```

Beispiel:

```text
http://192.168.178.42:8001/intranet
```

## Wichtige Hinweise

- **Ollama & PostgreSQL:** Beide laufen weiterhin lokal auf dem Host-Rechner und müssen für andere **nicht** freigegeben werden – der Intranet-Container spricht sie intern an.
- **Sicherheit / Login:** Das Intranet hat aktuell **keinen eingebauten Login**. Gib es daher nur in einem vertrauenswürdigen Firmennetzwerk oder per VPN frei.
- **Feste IP-Adresse:** Wenn sich deine IP per DHCP ändert, solltest du deinem PC im Router eine feste IP zuweisen lassen.
- **Verfügbarkeit:** Andere können nur zugreifen, solange dein Rechner eingeschaltet ist und Docker Desktop läuft.
