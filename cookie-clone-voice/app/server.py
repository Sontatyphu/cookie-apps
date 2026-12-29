"""Cookie Clone Voice — máy chủ web chạy trên máy (localhost)."""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import audio
from .engine import SAMPLE_RATE, engine
from .textproc import apply_dictionary, split_segments

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
VOICES = DATA / "voices"
OUTPUTS = DATA / "outputs"
DICT_FILE = DATA / "dictionary.json"
STATIC = Path(__file__).resolve().parent / "static"
for d in (VOICES, OUTPUTS):
    d.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("cookie")

app = FastAPI(title="Cookie Clone Voice")
worker = ThreadPoolExecutor(max_workers=1)  # model chỉ chạy một việc một lúc
jobs: dict[str, dict] = {}

PREVIEW_TEXT = "Xin chào, đây là giọng nói được clone bằng Cookie Clone Voice. Nghe có giống tôi không?"


@app.on_event("startup")
def _startup() -> None:
    engine.load_async()


# ── Tiện ích ─────────────────────────────────────────────────────────────
def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _read_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _write_json(p: Path, data) -> None:
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def _new_job(kind: str, **extra) -> dict:
    cutoff = time.time() - 3600
    for k in [k for k, j in jobs.items() if j["status"] in ("done", "error") and j["created"] < cutoff]:
        jobs.pop(k, None)
    jid = uuid.uuid4().hex[:12]
    jobs[jid] = {"id": jid, "kind": kind, "status": "queued", "progress": 0.0, "message": "Đang xếp hàng...",
                 "error": None, "created": time.time(), **extra}
    return jobs[jid]


def _run_job(job: dict, fn) -> None:
    def wrapper():
        job["status"] = "running"
        try:
            fn(job)
            job["status"], job["progress"] = "done", 1.0
            job["message"] = "Xong"
        except Exception as e:  # noqa: BLE001
            log.exception("Job %s lỗi", job["id"])
            job["status"], job["error"] = "error", str(e)
            job["message"] = f"Lỗi: {e}"
    worker.submit(wrapper)


def _dictionary() -> list[dict]:
    return _read_json(DICT_FILE, [])


# ── Giọng của tôi ────────────────────────────────────────────────────────
def _voice_dir(vid: str) -> Path:
    if not vid or "/" in vid or ".." in vid:
        raise HTTPException(400, "id giọng không hợp lệ")
    return VOICES / vid


def _voice_meta(vid: str) -> dict:
    m = _read_json(_voice_dir(vid) / "meta.json", None)
    if m is None:
        raise HTTPException(404, "Không tìm thấy giọng")
    return m


def _my_voices() -> list[dict]:
    out = []
    for d in VOICES.iterdir():
        m = _read_json(d / "meta.json", None) if d.is_dir() else None
        if m:
            out.append(m)
    return sorted(out, key=lambda m: m.get("created", ""), reverse=True)


def _voice_for_synth(voice_id: str):
    """Trả về (đối số voice cho engine, tên hiển thị)."""
    if voice_id.startswith("preset:"):
        return voice_id.split(":", 1)[1], voice_id.split(":", 1)[1]
    d = _voice_dir(voice_id)
    m = _voice_meta(voice_id)
    npz = np.load(d / "emb.npz")
    return {"speaker_emb": npz["speaker_emb"], "codes": npz["codes"]}, m["name"]


def _find_voice_id(name_or_id: Optional[str]) -> str:
    """Cho API kiểu OpenAI: nhận id, tên giọng của tôi, hoặc tên giọng dựng sẵn."""
    mine = _my_voices()
    if not name_or_id:
        if mine:
            return mine[0]["id"]
        return "preset:Ngọc Huyền"
    key = name_or_id.strip().lower()
    for m in mine:
        if key in (m["id"].lower(), m["name"].lower()):
            return m["id"]
    for p in engine.presets():
        if key in (p["name"].lower(), p["id"].lower()):
            return p["id"]
    raise HTTPException(404, f"Không có giọng '{name_or_id}'")


@app.get("/api/status")
def status():
    return {"ready": engine.ready, "error": engine.error, "voices": len(_my_voices()),
            "queue": sum(1 for j in jobs.values() if j["status"] in ("queued", "running"))}


@app.get("/api/voices")
def list_voices():
    return {"mine": _my_voices(), "presets": engine.presets()}


@app.post("/api/voices")
async def create_voice(name: str = Form(...), file: UploadFile = File(...), denoise: bool = Form(True),
                       window: float = Form(8.0)):
    name = name.strip()
    if not name:
        raise HTTPException(400, "Cần đặt tên cho giọng")
    vid = uuid.uuid4().hex[:10]
    d = VOICES / vid
    d.mkdir(parents=True)
    ext = Path(file.filename or "audio").suffix.lower() or ".bin"
    original = d / f"original{ext}"
    with original.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    meta = {"id": vid, "name": name, "created": _now(), "status": "processing", "denoise": denoise}
    _write_json(d / "meta.json", meta)
    job = _new_job("voice", voice_id=vid)

    def work(job):
        job["message"] = "Đang chuyển định dạng âm thanh..."
        full = d / "full.wav"
        audio.to_wav(original, full)
        wav, sr = audio.read(full)
        total = len(wav) / sr
        if total < 2.5:
            raise ValueError(f"Clip chỉ dài {total:.1f} giây, cần ít nhất 3 giây giọng nói")
        wav = audio.trim_silence(wav, sr)
        clip, start = audio.best_window(wav, sr, seconds=float(np.clip(window, 4, 10)))
        audio.write_wav(d / "ref.wav", clip, sr)
        job.update(progress=0.25, message="Đang phân tích dấu vân tay giọng (lần đầu có thể mất 1–2 phút)...")
        emb, codes = engine.enroll(d / "ref.wav", denoise=denoise)
        np.savez(d / "emb.npz", speaker_emb=emb, codes=codes)
        job.update(progress=0.7, message="Đang tạo câu nghe thử...")
        out = engine.synth(PREVIEW_TEXT, {"speaker_emb": emb, "codes": codes})
        audio.write_wav(d / "preview.wav", out)
        meta.update(status="ready", source_seconds=round(total, 1), ref_seconds=round(len(clip) / sr, 1),
                    ref_start=round(start, 1))
        _write_json(d / "meta.json", meta)

    def guarded(job):
        try:
            work(job)
        except Exception as e:
            meta.update(status="error", error=str(e))
            _write_json(d / "meta.json", meta)
            raise

    _run_job(job, guarded)
    return {"voice": meta, "job": job}


class VoicePatch(BaseModel):
    name: Optional[str] = None
    note: Optional[str] = None


@app.patch("/api/voices/{vid}")
def update_voice(vid: str, body: VoicePatch):
    m = _voice_meta(vid)
    if body.name is not None and body.name.strip():
        m["name"] = body.name.strip()
    if body.note is not None:
        m["note"] = body.note
    _write_json(_voice_dir(vid) / "meta.json", m)
    return m


@app.delete("/api/voices/{vid}")
def delete_voice(vid: str):
    d = _voice_dir(vid)
    if not d.exists():
        raise HTTPException(404, "Không tìm thấy giọng")
    shutil.rmtree(d)
    return {"ok": True}


@app.get("/api/voices/{vid}/{kind}")
def voice_audio(vid: str, kind: str):
    if kind not in ("ref", "preview", "full"):
        raise HTTPException(404)
    p = _voice_dir(vid) / f"{kind}.wav"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="audio/wav")


# ── Tạo giọng đọc ────────────────────────────────────────────────────────
class GenerateReq(BaseModel):
    voice_id: str
    text: str = Field(min_length=1, max_length=100_000)
    speed: float = 1.0
    pause: float = 0.3          # giây nghỉ giữa các câu
    para_pause: float = 0.7     # giây nghỉ giữa các đoạn
    temperature: float = 0.8
    title: Optional[str] = None


def _gen_dir(gid: str) -> Path:
    if not gid or "/" in gid or ".." in gid:
        raise HTTPException(400, "id không hợp lệ")
    return OUTPUTS / gid


def _render_segments(gid: str, job: dict, only: Optional[set[int]] = None) -> None:
    d = _gen_dir(gid)
    meta = _read_json(d / "meta.json", None)
    voice, _ = _voice_for_synth(meta["voice_id"])
    dictionary = _dictionary()
    segs = meta["segments"]
    todo = [i for i in range(len(segs)) if (only is None or i in only)]
    for n, i in enumerate(todo, 1):
        job["message"] = f"Đang đọc câu {n}/{len(todo)}..."
        spoken = apply_dictionary(segs[i]["text"], dictionary)
        wav = engine.synth(spoken, voice, temperature=meta.get("temperature", 0.8))
        audio.write_wav(d / f"seg_{i:03}.wav", wav)
        segs[i]["duration"] = round(len(wav) / SAMPLE_RATE, 3)
        job["progress"] = 0.95 * n / len(todo)
        _write_json(d / "meta.json", meta)
    _assemble(gid)


def _assemble(gid: str) -> None:
    """Ghép các câu + khoảng nghỉ → final.wav/mp3 + phụ đề .srt."""
    d = _gen_dir(gid)
    meta = _read_json(d / "meta.json", None)
    speed = float(np.clip(meta.get("speed", 1.0), 0.5, 2.0))
    parts, cues, t = [], [], 0.0
    segs = meta["segments"]
    for i, s in enumerate(segs):
        wav, _ = audio.read(d / f"seg_{i:03}.wav")
        dur = len(wav) / SAMPLE_RATE
        parts.append(wav)
        cues.append((t / speed, (t + dur) / speed, s["text"]))
        t += dur
        if i < len(segs) - 1:
            gap = meta.get("para_pause", 0.7) if s.get("para_end") else meta.get("pause", 0.3)
            parts.append(audio.silence(gap))
            t += gap
    joined = np.concatenate(parts) if parts else np.zeros(1, dtype=np.float32)
    raw = d / "raw.wav"
    audio.write_wav(raw, joined)
    final = d / "final.wav"
    if abs(speed - 1.0) > 1e-3:
        audio.change_speed(raw, final, speed)
        raw.unlink(missing_ok=True)
    else:
        raw.replace(final)
    audio.to_mp3(final, d / "final.mp3")
    (d / "final.srt").write_text(audio.make_srt(cues), encoding="utf-8")
    meta["duration"] = round(t / speed, 2)
    meta["status"] = "ready"
    meta["updated"] = _now()
    _write_json(d / "meta.json", meta)


def _create_generation(req: GenerateReq, source: str = "web") -> str:
    _, voice_name = _voice_for_synth(req.voice_id)
    segments = split_segments(req.text)
    if not segments:
        raise HTTPException(400, "Văn bản trống")
    gid = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    d = OUTPUTS / gid
    d.mkdir(parents=True)
    title = (req.title or req.text.strip().split("\n")[0])[:80]
    meta = {"id": gid, "title": title, "created": _now(), "voice_id": req.voice_id, "voice_name": voice_name,
            "text": req.text, "speed": req.speed, "pause": req.pause, "para_pause": req.para_pause,
            "temperature": req.temperature, "source": source, "status": "processing",
            "segments": [{"text": s["text"], "para_end": s["para_end"]} for s in segments]}
    _write_json(d / "meta.json", meta)
    return gid


@app.post("/api/generate")
def generate(req: GenerateReq):
    gid = _create_generation(req)
    job = _new_job("generate", generation_id=gid)

    def work(job):
        try:
            _render_segments(gid, job)
        except Exception as e:
            m = _read_json(_gen_dir(gid) / "meta.json", {})
            m.update(status="error", error=str(e))
            _write_json(_gen_dir(gid) / "meta.json", m)
            raise
    _run_job(job, work)
    return {"generation_id": gid, "job": job}


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    j = jobs.get(jid)
    if not j:
        raise HTTPException(404, "Không có job")
    ahead = sum(1 for o in jobs.values() if o["status"] == "queued" and o["created"] < j["created"])
    return {**j, "ahead": ahead}


@app.get("/api/history")
def history(limit: int = 200):
    items = []
    for d in sorted(OUTPUTS.iterdir(), reverse=True):
        m = _read_json(d / "meta.json", None) if d.is_dir() else None
        if m:
            items.append({k: m.get(k) for k in ("id", "title", "created", "voice_name", "duration", "status",
                                                 "speed", "source")})
        if len(items) >= limit:
            break
    return items


@app.get("/api/history/{gid}")
def history_item(gid: str):
    m = _read_json(_gen_dir(gid) / "meta.json", None)
    if m is None:
        raise HTTPException(404)
    return m


@app.delete("/api/history/{gid}")
def delete_history(gid: str):
    d = _gen_dir(gid)
    if d.exists():
        shutil.rmtree(d)
    return {"ok": True}


class SegmentRegen(BaseModel):
    text: Optional[str] = None


@app.post("/api/history/{gid}/segments/{idx}")
def regenerate_segment(gid: str, idx: int, body: SegmentRegen):
    d = _gen_dir(gid)
    m = _read_json(d / "meta.json", None)
    if m is None or not (0 <= idx < len(m["segments"])):
        raise HTTPException(404)
    if body.text and body.text.strip():
        m["segments"][idx]["text"] = body.text.strip()
        _write_json(d / "meta.json", m)
    job = _new_job("segment", generation_id=gid, segment=idx)
    _run_job(job, lambda job: _render_segments(gid, job, only={idx}))
    return {"job": job}


class Retime(BaseModel):
    speed: Optional[float] = None
    pause: Optional[float] = None
    para_pause: Optional[float] = None


@app.post("/api/history/{gid}/retime")
def retime(gid: str, body: Retime):
    """Đổi tốc độ / khoảng nghỉ mà không phải đọc lại."""
    d = _gen_dir(gid)
    m = _read_json(d / "meta.json", None)
    if m is None:
        raise HTTPException(404)
    for k in ("speed", "pause", "para_pause"):
        v = getattr(body, k)
        if v is not None:
            m[k] = v
    _write_json(d / "meta.json", m)
    job = _new_job("retime", generation_id=gid)
    _run_job(job, lambda job: _assemble(gid))
    return {"job": job}


@app.get("/api/history/{gid}/file/{name}")
def history_file(gid: str, name: str, download: bool = False):
    allowed = {"final.mp3": "audio/mpeg", "final.wav": "audio/wav", "final.srt": "text/plain"}
    if name.startswith("seg_") and name.endswith(".wav"):
        allowed[name] = "audio/wav"
    if name not in allowed:
        raise HTTPException(404)
    p = _gen_dir(gid) / name
    if not p.exists():
        raise HTTPException(404)
    m = _read_json(_gen_dir(gid) / "meta.json", {})
    fname = None
    if download:
        stem = "".join(c for c in (m.get("title") or gid) if c.isalnum() or c in " -_")[:50].strip() or gid
        fname = f"{stem}{p.suffix}"
    return FileResponse(p, media_type=allowed[name], filename=fname)


# ── Từ điển phát âm ──────────────────────────────────────────────────────
class DictEntry(BaseModel):
    from_: str = Field(alias="from")
    to: str
    case_sensitive: bool = True

    model_config = {"populate_by_name": True}


@app.get("/api/dictionary")
def get_dictionary():
    return _dictionary()


@app.put("/api/dictionary")
def put_dictionary(entries: list[DictEntry]):
    data = [{"from": e.from_, "to": e.to, "case_sensitive": e.case_sensitive} for e in entries if e.from_.strip()]
    _write_json(DICT_FILE, data)
    return data


class PreviewReq(BaseModel):
    voice_id: str
    text: str = Field(min_length=1, max_length=500)


@app.post("/api/preview")
async def preview(req: PreviewReq):
    """Đọc nhanh một câu ngắn (dùng để thử từ điển)."""
    voice, _ = _voice_for_synth(req.voice_id)
    text = apply_dictionary(req.text, _dictionary())

    def run():
        return engine.synth(text, voice)
    wav = await asyncio.wrap_future(worker.submit(run))
    tmp = DATA / f"_preview_{uuid.uuid4().hex[:6]}.wav"
    audio.write_wav(tmp, wav)
    try:
        return Response(tmp.read_bytes(), media_type="audio/wav")
    finally:
        tmp.unlink(missing_ok=True)


# ── API kiểu OpenAI: thay ElevenLabs/OpenAI TTS chỉ bằng cách đổi base URL ──
class SpeechReq(BaseModel):
    input: str = Field(min_length=1, max_length=100_000)
    model: str = "vieneu-v3-turbo"
    voice: Optional[str] = None
    response_format: str = "mp3"
    speed: float = 1.0


@app.post("/v1/audio/speech")
async def openai_speech(req: SpeechReq):
    voice_id = _find_voice_id(req.voice)
    gid = _create_generation(GenerateReq(voice_id=voice_id, text=req.input, speed=req.speed), source="api")
    job = _new_job("api", generation_id=gid)

    def run():
        job["status"] = "running"
        try:
            _render_segments(gid, job)
            job.update(status="done", progress=1.0, message="Xong")
        except Exception as e:
            job.update(status="error", error=str(e), message=f"Lỗi: {e}")
            raise
    await asyncio.wrap_future(worker.submit(run))
    final = _gen_dir(gid) / "final.wav"
    fmt = req.response_format.lower()
    data = audio.encode(final, fmt)
    media = {"mp3": "audio/mpeg", "wav": "audio/wav", "flac": "audio/flac", "aac": "audio/aac",
             "opus": "audio/ogg", "pcm": "audio/pcm"}.get(fmt, "application/octet-stream")
    return Response(data, media_type=media, headers={"X-Generation-Id": gid})


@app.get("/v1/audio/speech/{gid}/srt")
def openai_speech_srt(gid: str):
    p = _gen_dir(gid) / "final.srt"
    if not p.exists():
        raise HTTPException(404)
    return Response(p.read_text(encoding="utf-8"), media_type="text/plain; charset=utf-8")


@app.get("/v1/models")
def openai_models():
    return {"object": "list", "data": [{"id": "vieneu-v3-turbo", "object": "model", "owned_by": "local"}]}


@app.get("/v1/voices")
def openai_voices():
    return {"mine": [{"id": m["id"], "name": m["name"]} for m in _my_voices() if m.get("status") == "ready"],
            "presets": [p["name"] for p in engine.presets()]}


@app.post("/api/shutdown")
def shutdown():
    """Tắt app (nút ⏻ trên giao diện)."""
    import os
    import threading
    threading.Timer(0.5, lambda: os._exit(0)).start()
    return {"ok": True}


@app.exception_handler(RuntimeError)
async def _runtime_error(_, exc: RuntimeError):
    return JSONResponse({"detail": str(exc)}, status_code=503)


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
