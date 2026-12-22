# PC-Daten per PowerShell auslesen (für die Inventarliste)

Mit diesem PowerShell-Befehl lassen sich die wichtigsten Hardwaredaten eines Windows-PCs/Notebooks (ohne Admin-Rechte) für die IT-Inventarliste auslesen.

> **Hinweis zum RAM:** Der Befehl summiert `Win32_PhysicalMemory.Capacity`, damit der **tatsächlich verbaute** Arbeitsspeicher angezeigt wird (z. B. `32 GB`) – und nicht nur der nach Abzug von Grafik-/Hardware-Reservierung nutzbare Anteil (`Win32_ComputerSystem.TotalPhysicalMemory`).

## Einzeiler (Ausgabe in PowerShell)

```powershell
$cs=Get-CimInstance Win32_ComputerSystem; $os=Get-CimInstance Win32_OperatingSystem; $bios=Get-CimInstance Win32_BIOS; $csp=Get-CimInstance Win32_ComputerSystemProduct; $ram=[math]::Round((Get-CimInstance Win32_PhysicalMemory | Measure-Object Capacity -Sum).Sum/1GB); $cpu=(Get-CimInstance Win32_Processor | Select-Object -First 1).Name; $disk=[math]::Round((Get-CimInstance Win32_DiskDrive | Measure-Object Size -Sum).Sum/1GB); $mac=(Get-NetAdapter | Where-Object Status -eq 'Up' | Select-Object -First 1).MacAddress; [pscustomobject]@{Seriennummer=$bios.SerialNumber; Hersteller=$cs.Manufacturer; Modell="$($cs.Model) ($($csp.Version))"; ID=$csp.UUID; Hostname=$env:COMPUTERNAME; Betriebssystem=$os.Caption; RAM="$ram GB"; Speicher="$disk GB"; CPU=$cpu; MAC=$mac} | Format-List
```

## Variante: direkt in die Zwischenablage kopieren

```powershell
$cs=Get-CimInstance Win32_ComputerSystem; $os=Get-CimInstance Win32_OperatingSystem; $bios=Get-CimInstance Win32_BIOS; $csp=Get-CimInstance Win32_ComputerSystemProduct; $ram=[math]::Round((Get-CimInstance Win32_PhysicalMemory | Measure-Object Capacity -Sum).Sum/1GB); $cpu=(Get-CimInstance Win32_Processor | Select-Object -First 1).Name; $disk=[math]::Round((Get-CimInstance Win32_DiskDrive | Measure-Object Size -Sum).Sum/1GB); $mac=(Get-NetAdapter | Where-Object Status -eq 'Up' | Select-Object -First 1).MacAddress; [pscustomobject]@{Seriennummer=$bios.SerialNumber; Hersteller=$cs.Manufacturer; Modell="$($cs.Model) ($($csp.Version))"; ID=$csp.UUID; Hostname=$env:COMPUTERNAME; Betriebssystem=$os.Caption; RAM="$ram GB"; Speicher="$disk GB"; CPU=$cpu; MAC=$mac} | Format-List | Set-Clipboard
```

## Einzelne RAM-Module prüfen (optional)

```powershell
Get-CimInstance Win32_PhysicalMemory | Select-Object DeviceLocator, Manufacturer, @{N='GB';E={[math]::Round($_.Capacity/1GB)}}, Speed
```

## Zuordnung in der Inventarliste

| Ausgabe-Feld | Feld in `Inventarliste` |
|---|---|
| `Seriennummer` | **Seriennummer** *(eindeutige Kennung)* |
| `Hersteller` | **Hersteller** |
| `Modell` | **Modell** *(bei Lenovo steht der Modellname meist in Klammern)* |
| `ID` | **ID** *(Hardware-UUID)* |
| `Hostname` | **Hostname** |
| `Betriebssystem` | **Betriebssystem** |
| `RAM` & `Speicher` | **RAM / Speicher** |
| `CPU` | **Notizen** *(optional)* |
| `MAC` | **MAC-Adresse** |

*Hinweis: Kaufdatum, Garantieende, Kaufpreis, Besitzer und Standort stehen nicht in Windows und müssen aus Rechnung/Übergabe ergänzt werden.*
