#!/bin/bash
# Cài Cookie Clone Voice lần đầu (cần sẵn: git, uv). Tải khoảng 600 MB model.
set -e; cd "$(dirname "$0")"
command -v uv >/dev/null || { echo "Cần cài uv: https://docs.astral.sh/uv/"; exit 1; }
V=vendor/VieNeu-TTS; C=e5013a1cadc2c754e292edc89bc7da0abfb42c96
if [ ! -d "$V" ]; then
  git init -q "$V"; git -C "$V" remote add origin https://github.com/pnnbao97/VieNeu-TTS.git
  git -C "$V" fetch -q --depth 1 origin "$C"; git -C "$V" checkout -q FETCH_HEAD
fi
[ -d .venv ] || uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt -e "$V"
HF_HOME="$PWD/models" .venv/bin/python -c "from vieneu import Vieneu; t=Vieneu(); t.encode_reference('$V/examples/audio_ref/example.wav')"
echo "Xong. Chạy ./run.sh, hoặc ./installer/install.sh để cài thành app."
