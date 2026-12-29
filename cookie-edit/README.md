# 🍪 Cookie Edit

App sửa video dọc 9:16 trên máy Mac. Video không bị đưa lên mạng; chỉ phông chữ tải từ Google Fonts.

## Tính năng

- Xem trước và sửa chữ, vị trí, cỡ chữ ngay trên hình.
- Cắt bỏ một đoạn hoặc lấy lại đoạn đã cắt, chữ tự dời theo.
- Làm mịn da, 14 màu mẫu và thanh chỉnh màu.
- Thêm chữ, ảnh, nhạc nền, ảnh bìa.
- Tự lưu bản cũ, mỗi lần xuất ra một file mới, không ghi đè.

## Cài đặt

Cần macOS, [uv](https://docs.astral.sh/uv/), Node.js 22 trở lên và Google Chrome.

```bash
./cai-dat.sh
.venv/bin/python app/server.py    # http://127.0.0.1:8791
```

Muốn có app trong thư mục Ứng dụng (cần Xcode Command Line Tools): `bash app/dung-app.sh`.

## Chuẩn bị một video

App sửa tiếp bản nháp, chưa có nút nhập video thô. Mỗi video là một thư mục:

```
jobs/<ten>/public/raw/source.mp4    video gốc
jobs/<ten>/public/raw/tight.mp4     video đã cắt, 1080x1920, 30 hình/giây
jobs/<ten>/out/segments.json        các đoạn giữ lại (mili giây) và tốc độ
jobs/<ten>/canh.py                  danh sách cảnh
```

Nếu không cắt gì, `tight.mp4` là bản sao của `source.mp4`, còn `segments.json` cho video 6 giây là:

```json
{"segments": [[0, 6000]], "speed": 1.0}
```

`canh.py` mẫu:

```python
import sys; sys.path.insert(0, ".claude/skills/video-editor/templates/kem-cam-serif")
from kem import *
S = [face(0, [(0, 'b', 'Xin chào'), (1, 'y', 'Cookie Edit')]),
     cream(3, 'VÍ DỤ', 'Sửa video', 'ngay trên máy',
           rows([(3.5, 'Cắt', 'Bỏ đoạn thừa', None), (4, 'Chữ', 'Kéo sửa trực tiếp', None)]),
           [(3, 'Đây là *ví dụ*')])]
dung('jobs/<ten>', S)
```

Sau đó mở app và chọn video. Chữ thương hiệu trên hình nằm ở biến `BR` và `SL` trong `.claude/skills/video-editor/templates/kem-cam-serif/kem.py`. Nút "nhạc quen" dùng file bạn đặt ở `assets/nhac-nen.mp3`. Chi tiết kỹ thuật: [app/README.md](app/README.md).
