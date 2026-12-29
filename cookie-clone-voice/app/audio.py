"""Xử lý âm thanh: chuyển định dạng, chọn đoạn mẫu tốt nhất, đổi tốc độ, xuất mp3, phụ đề."""
from __future__ import annotations

import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import soundfile as sf

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48_000


def _run(args: list[str]) -> None:
    r = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *args],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg lỗi: {r.stderr.strip()[:500]}")


def to_wav(src: Path, dst: Path, sr: int = SR) -> None:
    """Mọi định dạng (webm, m4a, mp3, mp4, wav...) → wav mono."""
    _run(["-i", str(src), "-vn", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(dst)])


def read(path: Path) -> tuple[np.ndarray, int]:
    wav, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    return wav, sr


def write_wav(path: Path, wav: np.ndarray, sr: int = SR) -> None:
    sf.write(str(path), wav, sr, subtype="PCM_16")


def _frame_rms(wav: np.ndarray, sr: int, hop_s: float = 0.05) -> np.ndarray:
    hop = int(sr * hop_s)
    n = len(wav) // hop
    if n == 0:
        return np.array([0.0])
    frames = wav[: n * hop].reshape(n, hop)
    return np.sqrt((frames ** 2).mean(axis=1) + 1e-12)


def trim_silence(wav: np.ndarray, sr: int, pad_s: float = 0.15) -> np.ndarray:
    rms = _frame_rms(wav, sr)
    thr = max(rms.max() * 0.05, 1e-4)
    active = np.flatnonzero(rms > thr)
    if active.size == 0:
        return wav
    hop = int(sr * 0.05)
    start = max(active[0] * hop - int(pad_s * sr), 0)
    end = min((active[-1] + 1) * hop + int(pad_s * sr), len(wav))
    return wav[start:end]


def best_window(wav: np.ndarray, sr: int, seconds: float = 8.0) -> tuple[np.ndarray, float]:
    """Chọn đoạn `seconds` giây có nhiều tiếng nói nhất, cắt ở chỗ lặng.

    Trả về (đoạn âm thanh, giây bắt đầu trong clip gốc).
    """
    if len(wav) <= int(seconds * sr):
        return wav, 0.0
    hop_s = 0.05
    rms = _frame_rms(wav, sr, hop_s)
    thr = max(rms.max() * 0.08, 1e-4)
    active = (rms > thr).astype(np.float32)
    win = int(seconds / hop_s)
    score = np.convolve(active, np.ones(win), mode="valid")
    # Ưu tiên điểm bắt đầu/kết thúc rơi vào chỗ lặng để không cắt ngang chữ
    quiet = (rms < thr).astype(np.float32)
    bonus = quiet[: len(score)] + quiet[win - 1: win - 1 + len(score)]
    i = int(np.argmax(score + bonus * 2))
    hop = int(sr * hop_s)
    return wav[i * hop: i * hop + int(seconds * sr)], i * hop_s


def silence(seconds: float, sr: int = SR) -> np.ndarray:
    return np.zeros(int(max(seconds, 0) * sr), dtype=np.float32)


def change_speed(src: Path, dst: Path, speed: float) -> None:
    """Đổi tốc độ nói, giữ nguyên cao độ giọng (atempo)."""
    speed = float(np.clip(speed, 0.5, 2.0))
    _run(["-i", str(src), "-filter:a", f"atempo={speed:.3f}", "-ar", str(SR), str(dst)])


def to_mp3(src: Path, dst: Path, bitrate: str = "192k") -> None:
    _run(["-i", str(src), "-c:a", "libmp3lame", "-b:a", bitrate, str(dst)])


def encode(src_wav: Path, fmt: str) -> bytes:
    """Mã hoá wav sang định dạng khác, trả về bytes (cho API)."""
    if fmt == "wav":
        return src_wav.read_bytes()
    codec = {"mp3": ["-c:a", "libmp3lame", "-b:a", "192k", "-f", "mp3"],
             "flac": ["-c:a", "flac", "-f", "flac"],
             "aac": ["-c:a", "aac", "-b:a", "192k", "-f", "adts"],
             "opus": ["-c:a", "libopus", "-b:a", "96k", "-f", "ogg"],
             "pcm": ["-c:a", "pcm_s16le", "-ar", "24000", "-f", "s16le"]}.get(fmt)
    if codec is None:
        raise ValueError(f"Định dạng không hỗ trợ: {fmt}")
    r = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(src_wav), *codec, "pipe:1"],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode()[:500])
    return r.stdout


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def make_srt(cues: list[tuple[float, float, str]]) -> str:
    lines = []
    for i, (a, b, text) in enumerate(cues, 1):
        lines += [str(i), f"{srt_time(a)} --> {srt_time(b)}", text, ""]
    return "\n".join(lines)
