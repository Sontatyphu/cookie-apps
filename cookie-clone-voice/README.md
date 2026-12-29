# 🍪 Cookie Clone Voice

App clone giọng tiếng Việt chạy trên máy Mac, thay cho ElevenLabs. Dùng model mã nguồn mở
**VieNeu-TTS v3 Turbo** (Apache 2.0), 48 kHz, chạy offline hoàn toàn.

## Tính năng
- Clone giọng từ đoạn thu 10–30 giây, hoặc dùng giọng tiếng Việt có sẵn.
- Xuất MP3, WAV, phụ đề SRT; đọc lại riêng từng câu; từ điển phát âm.
- API kiểu OpenAI và MCP server cho Claude.

Chỉ clone giọng của bạn hoặc của người đã đồng ý.

## Cài đặt
Cần Mac chip Apple, git và [uv](https://docs.astral.sh/uv/). Lần đầu tải khoảng 600 MB model.
```bash
./cai-dat.sh
./run.sh                  # chạy ngay: http://127.0.0.1:8765
./installer/install.sh    # hoặc cài thành app
```

## Mở app
- Sau khi chạy `./installer/install.sh`: mở **/Applications/Cookie Clone Voice.app** từ Launchpad, Spotlight (gõ "Cookie") hoặc kéo vào Dock.
- Tắt: bấm **⏻ Tắt app** góc trên phải giao diện (giải phóng ~600 MB RAM).
- Cài lại / cập nhật app: `./installer/install.sh` · Gỡ: `./installer/uninstall.sh` (giữ nguyên giọng và lịch sử).
- Máy chủ chạy qua launchd (`local.cookie.clonevoice.server`), không tự bật khi khởi động máy. Log: `data/server.log`.

## Dùng
1. **Giọng của tôi** → đặt tên → bấm Thu âm, đọc đoạn gợi ý 10–30 giây (hoặc chọn file
   âm thanh/video có sẵn) → **Clone giọng này**. Khoảng 5–10 giây là xong, có câu nghe thử.
2. **Đọc văn bản** → chọn giọng → dán kịch bản → **Tạo giọng đọc**. Tải MP3 / WAV / phụ đề SRT.
   Câu nào đọc chưa ưng: sửa chữ → bấm ↻ để đọc lại riêng câu đó.
3. **Từ điển phát âm**: từ nào đọc sai thì thêm cách đọc (ví dụ `AI` → `ây ai`).
4. **API** (thay ElevenLabs/OpenAI TTS trong agent): `POST http://127.0.0.1:8765/v1/audio/speech`
   với `{"input": "...", "voice": "<tên giọng>", "response_format": "mp3"}`.

## Mẹo để clone giống
- Phòng yên tĩnh, mic gần miệng, đọc tự nhiên đúng phong cách muốn dùng.
- Mẫu đọc kiểu nào thì giọng clone ra kiểu đó: tạo nhiều giọng (tự nhiên / hào hứng / kể chuyện).
- Chưa giống thì thu lại mẫu khác: mẫu sạch quan trọng hơn mẫu dài.

## Cấu trúc
```
app/server.py      máy chủ FastAPI + API kiểu OpenAI
app/engine.py      bọc VieNeu-TTS (nạp model, clone, đọc)
app/audio.py       ffmpeg, chọn 8 giây mẫu tốt nhất, đổi tốc độ, mp3, srt
app/textproc.py    chia câu, từ điển phát âm
app/static/        giao diện web
vendor/VieNeu-TTS  mã nguồn VieNeu (đã tải về, cài từ đây)
models/            model đã tải (~600 MB), chạy offline
data/voices        giọng đã clone · data/outputs  các bản đọc
```

## Dùng qua Claude
```bash
claude mcp add --scope user cookie-clone-voice -- "$PWD/.venv/bin/python" "$PWD/app/mcp_server.py"
```
Tool: `open_app`, `speak`, `list_voices`, `add_pronunciation`, `status`, `shutdown_app`. Cần cài thành app trước.
