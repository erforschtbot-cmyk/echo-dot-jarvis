#!/usr/bin/env python3
"""Wyoming-ASR-Server fuer NVIDIA Parakeet TDT 0.6B v3 (INT8) via sherpa-onnx.

Protokoll identisch zu wyoming-faster-whisper (und wyoming-canary):
  -> Transcribe(language=...)          optional
  -> AudioStart/AudioChunk/AudioStop   16 kHz, 16-bit, mono
  <- Transcript(text=...)

Parakeet TDT 0.6b v3 ist mehrsprachig (24 Sprachen inkl. Deutsch), CC-BY-4.0.
Es ist ein Transducer-Modell (NeMo), deshalb from_transducer mit
model_type='nemo'.

Dieser Server laeuft auf einem EIGENEN Port (Standard 10302) und
beeinflusst den laufenden quicker-whisper-Dienst (10300) nicht.
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import logging
import os
import signal
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import sherpa_onnx
from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioChunk, AudioChunkConverter, AudioStop
from wyoming.event import Event
from wyoming.info import AsrModel, AsrProgram, Attribution, Info
from wyoming.server import AsyncEventHandler, AsyncServer

_LOGGER = logging.getLogger("wyoming_parakeet")

_RATE = 16000


class SileroVad:
    """Silero-VAD aus sherpa-onnx: Gate gegen Nicht-Sprache."""

    def __init__(self, model_path: str, threshold: float = 0.5,
                 min_speech: float = 0.25, min_silence: float = 0.25) -> None:
        cfg = sherpa_onnx.VadModelConfig()
        cfg.silero_vad.model = model_path
        cfg.silero_vad.threshold = threshold
        cfg.silero_vad.min_silence_duration = min_silence
        cfg.silero_vad.min_speech_duration = min_speech
        cfg.silero_vad.window_size = 512
        cfg.sample_rate = _RATE
        self._cfg = cfg

    def has_speech(self, samples: np.ndarray) -> bool:
        pad = (512 - len(samples) % 512) % 512
        padded = np.pad(samples, (0, pad)) if pad else samples
        vad = sherpa_onnx.VoiceActivityDetector(self._cfg, buffer_size_in_seconds=60)
        found = 0
        win = 512
        for i in range(0, len(padded), win):
            vad.accept_waveform(padded[i:i + win].astype(np.float32))
            while not vad.empty():
                found += len(vad.front.samples)
                vad.pop()
        vad.flush()
        while not vad.empty():
            found += len(vad.front.samples)
            vad.pop()
        return found >= int(0.25 * _RATE)


class ParakeetEngine:
    """Haelt einen geladenen OfflineRecognizer (Modell warm)."""

    def __init__(self, model_dir: str, num_threads: int,
                 vad: "SileroVad | None" = None) -> None:
        self.model_dir = Path(model_dir)
        self.num_threads = num_threads
        self.vad = vad
        self._recognizer = None
        self.encoder = str(self.model_dir / "encoder.int8.onnx")
        self.decoder = str(self.model_dir / "decoder.int8.onnx")
        self.joiner = str(self.model_dir / "joiner.int8.onnx")
        self.tokens = str(self.model_dir / "tokens.txt")
        for p in (self.encoder, self.decoder, self.joiner, self.tokens):
            if not Path(p).exists():
                raise FileNotFoundError(f"Modelldatei fehlt: {p}")

    def _get(self) -> sherpa_onnx.OfflineRecognizer:
        if self._recognizer is None:
            _LOGGER.info("Lade Parakeet-Modell aus %s", self.model_dir)
            self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
                encoder=self.encoder,
                decoder=self.decoder,
                joiner=self.joiner,
                tokens=self.tokens,
                num_threads=self.num_threads,
                model_type="nemo",
                decoding_method="greedy_search",
            )
        return self._recognizer

    def warmup(self) -> None:
        rec = self._get()
        stream = rec.create_stream()
        stream.accept_waveform(_RATE, np.zeros(4000, dtype=np.float32))
        rec.decode_stream(stream)

    def transcribe(self, samples: np.ndarray) -> str:
        if self.vad is not None and not self.vad.has_speech(samples):
            _LOGGER.debug("VAD: keine Sprache erkannt")
            return ""
        rec = self._get()
        stream = rec.create_stream()
        stream.accept_waveform(_RATE, samples)
        rec.decode_stream(stream)
        return stream.result.text.strip()


class ParakeetHandler(AsyncEventHandler):
    def __init__(self, wyoming_info: Info, engine: ParakeetEngine,
                 *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.wyoming_info_event = wyoming_info.event()
        self.engine = engine
        self._converter = AudioChunkConverter(rate=_RATE, width=2, channels=1)
        self._pcm = bytearray()

    async def handle_event(self, event: Event) -> bool:
        if AudioChunk.is_type(event.type):
            chunk = self._converter.convert(AudioChunk.from_event(event))
            self._pcm.extend(chunk.audio)
            return True

        if Transcribe.is_type(event.type):
            return True

        if AudioStop.is_type(event.type):
            if not self._pcm:
                await self.write_event(Transcript(text="").event())
                return False
            samples = np.frombuffer(bytes(self._pcm), dtype=np.int16).astype(np.float32) / 32768.0
            self._pcm = bytearray()
            _LOGGER.info("Audio empfangen: %d Samples (%.2fs)", len(samples), len(samples) / _RATE)
            text = await asyncio.to_thread(self.engine.transcribe, samples)
            _LOGGER.info("Transkript erstellt (%d Zeichen)", len(text))
            await self.write_event(Transcript(text=text).event())
            return False

        if event.type == "describe":
            await self.write_event(self.wyoming_info_event)
            return True

        return True


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--uri", required=True, help="z.B. tcp://0.0.0.0:10302")
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--num-threads", type=int, default=4)
    parser.add_argument("--vad-model", default=None,
                        help="Pfad zu silero_vad.onnx (aktiviert VAD-Gate)")
    parser.add_argument("--vad-threshold", type=float, default=0.5)
    parser.add_argument("--vad-min-speech-ms", type=int, default=100)
    parser.add_argument("--vad-min-silence-ms", type=int, default=250)
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    vad = None
    if args.vad_model:
        vad = SileroVad(args.vad_model, args.vad_threshold,
                        args.vad_min_speech_ms / 1000.0,
                        args.vad_min_silence_ms / 1000.0)
        _LOGGER.info("VAD aktiviert (%s)", args.vad_model)
    engine = ParakeetEngine(args.model_dir, args.num_threads, vad=vad)
    engine.warmup()

    model = AsrModel(
        name="parakeet-tdt-0.6b-v3-int8",
        attribution=Attribution(name="NVIDIA", url="https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3"),
        installed=True,
        description="Parakeet TDT 0.6B v3 (INT8) via sherpa-onnx",
        version="1.0",
        languages=["de", "en"],
    )
    info = Info(asr=[AsrProgram(
        name="wyoming-parakeet",
        attribution=Attribution(name="sherpa-onnx", url="https://github.com/k2-fsa/sherpa-onnx"),
        installed=True,
        description="NVIDIA Parakeet TDT 0.6B v3 speech-to-text",
        version="1.0",
        models=[model],
        supports_transcript_streaming=False,
    )])

    server = AsyncServer.from_uri(args.uri)
    _LOGGER.info("Bereit auf %s", args.uri)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass

    handler_factory = functools.partial(ParakeetHandler, info, engine)
    await server.run(handler_factory)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
