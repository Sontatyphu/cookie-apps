"""MCP server cho Cookie Clone Voice: để Claude bật app và đọc văn bản bằng giọng của anh Sơn.

Chạy: .venv/bin/python -m app.mcp_server   (Claude tự khởi động qua cấu hình MCP)
"""
from __future__ import annotations

import json
import re
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Optional

from mcp.server.mcpserver import MCPServer

BASE = "http://127.0.0.1:8765"
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = Path.home() / "Downloads" / "CookieCloneVoice"
LABEL = "local.cookie.clonevoice.server"

mcp = MCPServer("cookie-clone-voice")


def _req(path: str, body: Optional[dict] = None, method: Optional[str] = None, timeout: float = 600):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if body is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        if r.headers.get("content-type", "").startswith("application/json"):
            return json.loads(raw)
        return raw


def _alive() -> Optional[dict]:
    try:
        return _req("/api/status", timeout=1.5)
    except Exception:
        return None


def _ensure_running(wait_ready: bool = True, timeout: float = 90) -> dict:
    """Bật máy chủ (qua launchd, giống bấm biểu tượng app) nếu chưa chạy, chờ model nạp xong."""
    s = _alive()
    if s is None:
        uid = subprocess.run(["id", "-u"], capture_output=True, text=True).stdout.strip()
        r = subprocess.run(["launchctl", "kickstart", f"gui/{uid}/{LABEL}"], capture_output=True, text=True)
        if r.returncode != 0:
            # Chưa đăng ký launchd → chạy thẳng run.sh
            subprocess.Popen([str(ROOT / "run.sh"), "--no-browser"], cwd=ROOT,
                             stdout=open(ROOT / "data" / "server.log", "a"), stderr=subprocess.STDOUT,
                             start_new_session=True)
    deadline = time.time() + timeout
    while time.time() < deadline:
        s = _alive()
        if s and (s.get("ready") or not wait_ready):
            return s
        if s and s.get("error"):
            raise RuntimeError(f"Model lỗi: {s['error']}")
        time.sleep(1)
    raise RuntimeError("Cookie Clone Voice không khởi động kịp (xem data/server.log)")


def _wait_job(jid: str, timeout: float = 1800) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        j = _req(f"/api/jobs/{jid}")
        if j["status"] == "done":
            return j
        if j["status"] == "error":
            raise RuntimeError(j.get("error") or "Lỗi không rõ")
        time.sleep(0.7)
    raise RuntimeError("Quá thời gian chờ")


def _resolve_voice(voice: Optional[str]) -> tuple[str, str]:
    v = _req("/api/voices")
    mine = [m for m in v["mine"] if m.get("status") == "ready"]
    if not voice:
        if mine:
            return mine[0]["id"], mine[0]["name"]
        raise RuntimeError("Chưa có giọng clone nào. Mở app (open_app) để thu giọng trước.")
    key = voice.strip().lower()
    for m in mine:
        if key in (m["id"].lower(), m["name"].lower()):
            return m["id"], m["name"]
    for m in mine:  # khớp một phần tên
        if key in m["name"].lower():
            return m["id"], m["name"]
    for p in v["presets"]:
        if key in (p["name"].lower(), p["id"].lower()):
            return p["id"], p["name"]
    names = [m["name"] for m in mine] + [p["name"] for p in v["presets"]]
    raise RuntimeError(f"Không có giọng '{voice}'. Có: {', '.join(names)}")


def _slug(text: str) -> str:
    import unicodedata
    text = text.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s)[:40].strip("-") or "giong-doc"


@mcp.tool()
def open_app() -> str:
    """Mở Cookie Clone Voice (app clone giọng của anh Sơn) trên trình duyệt để anh tự thao tác:
    thu giọng mới, nghe lại, sửa từng câu, từ điển phát âm."""
    subprocess.run(["open", "-a", "Cookie Clone Voice"], check=False)
    s = _ensure_running(wait_ready=False, timeout=30)
    return f"Đã mở Cookie Clone Voice tại {BASE} (model {'sẵn sàng' if s.get('ready') else 'đang nạp'})."


@mcp.tool()
def status() -> str:
    """Kiểm tra Cookie Clone Voice có đang chạy không và có những giọng nào."""
    s = _alive()
    if not s:
        return "App đang tắt. Gọi speak hoặc open_app sẽ tự bật."
    v = _req("/api/voices")
    mine = ", ".join(f"{m['name']} ({m['status']})" for m in v["mine"]) or "chưa có"
    return f"Đang chạy, model {'sẵn sàng' if s['ready'] else 'đang nạp'}. Giọng của anh: {mine}. Hàng đợi: {s['queue']}."


@mcp.tool()
def list_voices() -> dict:
    """Liệt kê giọng clone của anh Sơn và 25 giọng tiếng Việt có sẵn (tự bật app nếu cần)."""
    _ensure_running()
    v = _req("/api/voices")
    return {"giong_cua_anh": [{"name": m["name"], "id": m["id"], "status": m["status"]} for m in v["mine"]],
            "giong_co_san": [p["label"] for p in v["presets"]]}


@mcp.tool()
def speak(text: str, voice: Optional[str] = None, speed: float = 1.0, pause: float = 0.3,
          output_dir: Optional[str] = None, filename: Optional[str] = None) -> dict:
    """Đọc văn bản tiếng Việt bằng giọng clone của anh Sơn (mặc định giọng anh tạo gần nhất).
    Tự bật app nếu đang tắt. Trả về đường dẫn file MP3, WAV và phụ đề SRT (có timestamp từng câu).

    text: kịch bản, dài bao nhiêu cũng được. Có thể chèn [cười] [thở dài] [hắng giọng].
    voice: tên giọng của anh (vd "Sơn") hoặc giọng có sẵn ("Hải Đăng", "Ngọc Huyền"...). Bỏ trống = giọng anh mới nhất.
    speed: 0.7–1.4. pause: giây nghỉ giữa câu.
    output_dir: thư mục lưu (mặc định ~/Downloads/CookieCloneVoice). filename: tên file không đuôi.
    """
    _ensure_running()
    voice_id, voice_name = _resolve_voice(voice)
    r = _req("/api/generate", {"voice_id": voice_id, "text": text, "speed": speed, "pause": pause})
    _wait_job(r["job"]["id"])
    gid = r["generation_id"]
    meta = _req(f"/api/history/{gid}")
    out = Path(output_dir).expanduser() if output_dir else DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)
    stem = filename or f"{datetime.now():%Y%m%d-%H%M}-{_slug(text)}"
    files = {}
    for ext in ("mp3", "wav", "srt"):
        p = out / f"{stem}.{ext}"
        p.write_bytes(_req(f"/api/history/{gid}/file/final.{ext}"))
        files[ext] = str(p)
    return {"giong": voice_name, "thoi_luong_giay": meta.get("duration"), "so_cau": len(meta["segments"]),
            "files": files, "xem_trong_app": f"{BASE} (tab Lịch sử, id {gid})"}


@mcp.tool()
def add_pronunciation(written: str, spoken: str, case_sensitive: bool = True) -> str:
    """Thêm từ vào từ điển phát âm khi app đọc sai, vd written="AI", spoken="ây ai"."""
    _ensure_running(wait_ready=False)
    d = _req("/api/dictionary")
    d = [e for e in d if e["from"] != written] + [{"from": written, "to": spoken, "case_sensitive": case_sensitive}]
    _req("/api/dictionary", d, method="PUT")
    return f"Đã thêm: '{written}' → đọc là '{spoken}'. Từ điển có {len(d)} mục."


@mcp.tool()
def shutdown_app() -> str:
    """Tắt Cookie Clone Voice để giải phóng ~600 MB RAM."""
    if not _alive():
        return "App vốn đang tắt."
    try:
        _req("/api/shutdown", {}, timeout=3)
    except Exception:
        pass
    return "Đã tắt Cookie Clone Voice."


if __name__ == "__main__":
    mcp.run()
