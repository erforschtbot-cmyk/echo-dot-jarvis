# Echo Dot 2 (BISCUIT) als Jarvis-Sprachgerät

Echo Dot 2. Generation, entsperrt und mit **TECHO5 Dot** statt Fire OS. Sprache läuft über
einen eigenen Relay zum OpenClaw-Gateway, ohne Home Assistant. Ergänzt die bestehenden
XiaoZhi-Geräte, ohne deren Bridge oder Konfiguration zu verändern.

## Hardware und Firmware

| | |
|---|---|
| Gerät | Echo Dot 2. Gen (2016), Codename `biscuit`, MediaTek MT8163 |
| Seriennummer | siehe Gerät (nicht veröffentlicht) |
| Unlock | amonet-biscuit v2.0.1 (Bootloader entsperrt, TWRP) |
| Basis | Fire OS 6.5.7.4 (NS6574/7623) in beiden System-Slots, nur als Kernel-/Treiberbasis |
| Firmware | TECHO5 Dot **v1.0.91** (offizielles Release, Slot A) |
| Hostname | `jarvis-dot` |

TECHO5-Update-Kanal bleibt das offizielle `HuskerMinion/techo5-dot`; Releases sind mit dem
Projekt-Key signiert.

## Sprachkette

```
Dot (Wakeword "Hey Jarvis")
  → Wyoming STT  <host>:10302 (Parakeet)   [1,0 s]
  → Relay <host>:18791/v1 (Fast-Path oder Agent)
  → Wyoming TTS  <host>:10201 (de_DE-kerstin-low)
  → Dot-Lautsprecher
```

* **Fast-Path** im Relay: eindeutige `… an/aus`-Sätze gehen direkt an das Smart-Home-Tool,
  ohne LLM. Gemessen: 0,4–0,6 s bis zur Antwort.
* **Alles andere** geht als Agent-Turn ans Gateway (`openclaw/voice`), ~3–4 s.
* Der Relay hält das Gateway-Owner-Token ausschließlich auf dem Host, prüft Client-IP und
  ein eigenes Geräte-Token, erlaubt nur `/v1/chat/completions` und serialisiert Turns.

## Wichtige Einstellungen am Dot

| Einstellung | Wert |
|---|---|
| Wakeword | `hey_jarvis`, Schwelle **0,85** (Standard) |
| Sprache | `de` |
| STT | `<host>:10302` (Parakeet) |
| TTS / Stimme | `<host>:10201` / `de_DE-kerstin-low` |
| Lautstärke | am Gerät geregelt (20 von 30 als guter Bereich) |
| Wake-Ton / Effekt | Chirp / Twinkle |

## Latenz-Erkenntnisse

| Variante | Erkennung (3,1 s Audio) |
|---|---|
| Whisper medium (Standard) | 6,5–10,7 s |
| Whisper small, Beam 1 | ~4 s |
| NVIDIA Canary | 2,2 s |
| **Parakeet (gewählt)** | **1,0 s** |

Gesamtzeit vorher 11,9 s → nachher 4,9 s; Kurzbefehle mit Fast-Path ~0,6 s.

## Betrieb und Rückweg

* Slots: `slotctl status` zeigt `a` (aktiv) und `b` (Fork-Test, inaktiv).
* Rootfs-Änderungen am laufenden Gerät nur mit Hold:
  `touch /run/techo5/hold; killall echod` → Datei ändern → `rm /run/techo5/hold`.
* Rückwege: `slotctl rollback`, Neuinstallation mit `tools/install-dot.py`, vollständiges
  eMMC-Backup mit SHA-256-Prüfung.
* Vollbackup und TECHO5-Partitionsbackups liegen außerhalb des Repos auf dem Host.

## Fork-Test (nicht in Betrieb)

`asmsaifs/techo5` v1.7.11 enthält einen Xiaozhi-Client und einen Dot-Daemon
(`echod-arm-dot`). Test in Slot B:

* Verbindung zu `ws://<host>:8765` kam zustande, ein Turn lief vollständig durch.
* Turn-Taking und Audio waren unzuverlässig (leere Erkennung, vorzeitiges Turn-Ende,
  roter Blink), und der Update-Check scheitert an der Signatur (fremder Key).
* Das Feature wurde laut Projektdoku auf dem Echo Show entwickelt und getestet, nicht auf
  dem Dot.

Ergebnis: zurückgerollt auf Slot A. Der Fork bleibt als Experiment in Slot B, inaktiv.

## Stolpersteine (für Nachbau)

* `scp` scheitert am Dot (kein sftp-server im Dropbear) → `ssh 'cat > /pfad' < datei`.
* `/tmp` ist ein 32-MB-tmpfs → große Dateien nach `/data` legen.
* Ein Rootfs-Tarball, mit `--numeric-owner` aus Nutzerdateien gepackt, macht `/root` zu
  uid 1000; Dropbear verweigert dann Publickey-Auth. Als root packen oder `chown -R 0:0`.
* Der Xiaozhi-Host braucht ein Schema (`http://…`), sonst wird HTTPS angenommen.
