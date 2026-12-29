# 🍪 Cookie Apps

Bộ ứng dụng của **Trần Anh Sơn** giúp làm video, làm nội dung và chăm sóc khách hàng bằng AI. Mỗi thư mục là một app riêng, có hướng dẫn riêng bên trong.

| Thư mục | App làm gì | Chạy ở đâu |
|---|---|---|
| [cookie-bot](cookie-bot/) | Tự trả lời bình luận fanpage Facebook và gửi link, quà vào inbox | Cloudflare Workers |
| [cookie-clone-voice](cookie-clone-voice/) | Clone giọng nói tiếng Việt, đọc văn bản thành MP3, WAV, phụ đề SRT | Mac chip Apple, offline |
| [cookie-edit](cookie-edit/) | Xem và sửa video dọc trước khi xuất: chữ, cắt đoạn, màu, nhạc | Mac |
| [cookie-voice](cookie-voice/) | Giữ phím, nói, thả ra là chữ hiện ngay chỗ con trỏ | macOS 14 trở lên |
| [mandeck](mandeck/) | Giới thiệu và link tải Mandeck (app của tác giả khác, không có mã nguồn ở đây) | macOS 14 trở lên |

## Tải về

```bash
git clone https://github.com/Sontatyphu/cookie-apps.git
cd cookie-apps
```

Hoặc bấm nút **Code → Download ZIP** ở đầu trang, rồi mở thư mục app cần dùng và làm theo `README.md` trong đó.

## Lưu ý

- Kho này không chứa mật khẩu, khoá API hay dữ liệu khách hàng. Bạn cần dùng khoá và tài khoản của chính mình.
- Chỉ clone giọng nói của bạn hoặc của người đã đồng ý.

## Nguồn và giấy phép

- `cookie-voice` là bản sửa từ [Haynoi](https://github.com/sonpiaz/haynoi), giấy phép MIT, xem [LICENSE](cookie-voice/LICENSE).
- `cookie-clone-voice` dùng [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) (Apache 2.0), được tải về lúc cài.
- `cookie-edit` kèm phông [Be Vietnam Pro](https://github.com/bettergui/BeVietnamPro) (SIL OFL 1.1). Logo các nền tảng thuộc về chủ sở hữu tương ứng.
- Mandeck thuộc về tác giả của Mandeck.
