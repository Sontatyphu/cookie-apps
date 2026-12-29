"""Lớp bọc VieNeu-TTS v3 Turbo: nạp model một lần, khoá luồng, clone và đọc."""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional

import numpy as np

log = logging.getLogger("cookie.engine")

SAMPLE_RATE = 48_000


class Engine:
    def __init__(self) -> None:
        self._tts = None
        self._lock = threading.Lock()
        self._loading = threading.Event()
        self.error: Optional[str] = None

    # ── Nạp model ────────────────────────────────────────────────────────
    def load_async(self) -> None:
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self) -> None:
        try:
            from vieneu import Vieneu

            log.info("Đang nạp VieNeu-TTS v3 Turbo ...")
            self._tts = Vieneu()
            log.info("Đã nạp xong model (backend=%s)", self._tts.backend)
        except Exception as e:  # noqa: BLE001
            self.error = f"{type(e).__name__}: {e}"
            log.exception("Nạp model thất bại")
        finally:
            self._loading.set()

    @property
    def ready(self) -> bool:
        return self._tts is not None

    def wait_ready(self, timeout: float = 600) -> None:
        self._loading.wait(timeout)
        if self._tts is None:
            raise RuntimeError(self.error or "Model chưa nạp xong")

    # ── Giọng ────────────────────────────────────────────────────────────
    def presets(self) -> list[dict]:
        if not self.ready:
            return []
        out = []
        for label, vid in self._tts.list_preset_voices():
            out.append({"id": f"preset:{vid}", "name": vid, "label": label.replace("⭐ ", ""),
                        "featured": label.startswith("⭐")})
        return out

    def enroll(self, wav_path: Path, denoise: bool = True) -> tuple[np.ndarray, np.ndarray]:
        self.wait_ready()
        with self._lock:
            emb, codes = self._tts.encode_reference(str(wav_path), denoise=denoise)
        return np.asarray(emb, dtype=np.float32), np.asarray(codes, dtype=np.int64)

    def denoise(self, wav_path: Path, out_path: Path) -> None:
        self.wait_ready()
        with self._lock:
            self._tts.denoise(str(wav_path), out_path=str(out_path))

    # ── Đọc ──────────────────────────────────────────────────────────────
    def synth(self, text: str, voice, temperature: float = 0.8) -> np.ndarray:
        """voice: tên giọng dựng sẵn (str) hoặc dict {speaker_emb, codes}."""
        self.wait_ready()
        with self._lock:
            audio = self._tts.infer(text, voice=voice, temperature=temperature)
        return np.asarray(audio, dtype=np.float32)


engine = Engine()
