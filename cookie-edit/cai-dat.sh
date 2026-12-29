#!/bin/bash
# Cài thư viện cho Cookie Edit (cần sẵn: uv, Node.js 22+, Google Chrome)
set -e; cd "$(dirname "$0")"; B=.claude/skills/video-editor/.runtime/bin
command -v uv >/dev/null || { echo "Cần cài uv: https://docs.astral.sh/uv/"; exit 1; }
command -v node >/dev/null || { echo "Cần cài Node.js 22 trở lên: https://nodejs.org"; exit 1; }
[ -d .venv ] || uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
mkdir -p "$B" jobs output assets
.venv/bin/python - "$B" <<'PY'
import sys,os
from static_ffmpeg import run
for ten,f in zip(('ffmpeg','ffprobe'),run.get_or_fetch_platform_executables_else_raise()):
    d=os.path.join(sys.argv[1],ten)
    if os.path.lexists(d): os.unlink(d)
    os.symlink(os.path.abspath(f),d)
PY
ln -sf "$(command -v node)" "$B/node"
echo "Xong. Mở: .venv/bin/python app/server.py  rồi vào http://127.0.0.1:8791"
