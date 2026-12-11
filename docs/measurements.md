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

## Zeitmarken richtig lesen

Der geprüfte `direct.go` startet seinen Timer in `answer()` nach dem Aufnahmeende:

- `heard_ms`: STT fertig, relativ zu diesem Start.
- `thought_ms`: Chat/Resolver fertig, **ebenfalls relativ zum gleichen Start**.
- `spoken_ms`: TTS-Synthese fertig, **ebenfalls relativ zum gleichen Start**.

Die Werte werden **nicht addiert**. `spoken_ms` entsteht noch vor Übergabe an die
Wiedergabe. VAD-Wartezeit vor `answer()`, Ausgabepuffer, erster hörbarer Ton und
Dauer der gesprochenen Antwort sind damit nicht vollständig gemessen.

Beispiele aus dem dokumentierten Dot-Dialog:

```text
heard_ms=247 thought_ms=837 spoken_ms=926
heard_ms=242 thought_ms=913 spoken_ms=1074
heard_ms=269 thought_ms=816 spoken_ms=917
```

Für die erste Zeile: STT 247 ms, Chat/Resolver 590 ms, TTS 89 ms; zusammen 926 ms
bis TTS bereit. Die unabhängig gemessenen **430–640 ms Resolver-Laufzeit** sind
nur eine Teilstrecke, nicht die gesamte Zeit vom letzten Wort bis zur Antwort.
Die frühere Tabelle „0,4–0,6 s bis Antwort“ vermischte diese Grenzen.

Eine Zeitfrage hatte `heard_ms=260 thought_ms=3303 spoken_ms=3481`: etwa 3,48 s
bis TTS bereit, nicht „sofort“ im messtechnischen Sinn. Daraus allein ist kein
konkreter Tool-Aufruf oder Thinking-Modus bewiesen. Diese müssen separat im
Agenten-Lauf geprüft werden.

Ältere Beispieldaten (`412/493/559`) bleiben als historische Logwerte im README;
sie belegen keine zugesicherte Latenz für jedes Gerät, jeden Satz oder den Show.
Neue Vergleichsmessungen brauchen denselben Satz, denselben Start-/Endpunkt,
denselben Serverstand und mehrere Wiederholungen.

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
