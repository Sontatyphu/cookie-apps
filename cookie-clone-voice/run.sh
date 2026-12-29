#!/bin/bash
# Khởi động Cookie Clone Voice: http://127.0.0.1:8765
cd "$(dirname "$0")"
export HF_HOME="$PWD/models"      # model cất ngay trong thư mục app
export HF_HUB_OFFLINE=1           # chạy hoàn toàn offline, không phụ thuộc Hugging Face
export TOKENIZERS_PARALLELISM=false
PORT="${PORT:-8765}"
if [ "$1" != "--no-browser" ]; then
  (sleep 3 && open "http://127.0.0.1:$PORT") &
fi
exec .venv/bin/python -m uvicorn app.server:app --host 127.0.0.1 --port "$PORT"
