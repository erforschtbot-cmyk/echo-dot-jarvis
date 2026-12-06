# Messungen

Alle Zahlen auf einem Echo Dot 2 (MT8163), Host mit Intel i5-8365U (8 Threads), alle Dienste
lokal. Gemessen aus dem Daemon-Log des Dots (`heard_ms`, `thought_ms`, `spoken_ms`) und mit
direkten Wyoming-Anfragen.

## Spracherkennung: 3,1 s deutsches Audio

| Engine | Dauer | Text |
|---|---|---|
| Whisper medium, Beam 5 | **6,5–10,7 s** | korrekt |
| Whisper small, Beam 1 | ~4,0 s | korrekt |
| Canary 1B v2 | 2,2 s | „Yavis" statt „Jarvis" |
| **Parakeet TDT 0.6B v3** | **1,0 s** | korrekt |

Whisper-Zahlen sind mit dem Dot live gemessen, die anderen über das Wyoming-Protokoll mit
demselben Audiomaterial.

## Gesamter Turn („Schalte den Monitor aus")

| Stand | heard | thought | gesamt |
|---|---|---|---|
| Whisper medium | 6,5 s | 5,0 s (Agent) | **11,9 s** |
| Parakeet | 1,1 s | 3,2 s (Agent) | **4,9 s** |
| Parakeet + Fast-Path | 0,41 s | 0,49 s | **0,56 s** |

„thought" enthält beim Fast-Path nur den Tool-Aufruf (HTTP an das Smart-Home-Tool), keinen
LLM-Lauf.

## Wiedergabe

Beispiel Kurzantwort: 0,72 s Audio, `underruns=0`, `clipped=0`.
Bei Lautstärke 30/30 liegt der Pegel bei kurzen Antworten am Anschlag (`peak=32767`);
18–20 ist der saubere Bereich.

## Reproduzierbarer Messaufbau

1. Aufnahme: 3,1 s deutsche Sprache, 16 kHz, mono, 16 Bit.
2. STT: Wyoming `transcribe` + `audio-start` + `audio-chunk` (3200 Byte) + `audio-stop`;
   Zeit vom ersten Byte bis zum `transcript`.
3. Turn: Dot-Log nach dem Sprechen auslesen:
   ```bash
   ssh root@<dot-ip> 'grep -E "heard slot|direct turn answered|reply played" /data/techo5-linux/echod.log | tail -6'
   ```
4. Relay: `journalctl --user -u echo-dot-jarvis-proxy.service | tail`
