# 🍪 Cookie Voice

App đọc chính tả cho Mac: giữ phím, nói, thả ra là chữ hiện ngay chỗ con trỏ. Đây là bản sửa từ [Haynoi](https://github.com/sonpiaz/haynoi) (MIT); README gốc ở [README-HAYNOI-GOC.md](README-HAYNOI-GOC.md).

## Tính năng

- Nói tiếng Việt lẫn tiếng Anh, chèn chữ vào ứng dụng đang mở.
- Các chế độ: giữ nguyên lời, bỏ từ đệm, viết lại thành email, tự chọn theo ứng dụng.
- Từ điển cá nhân học từ những lần bạn sửa.

## Khác bản gốc

- Dùng khoá API của chính bạn (Kyma, OpenAI hoặc Groq), khoá lưu trong Keychain.
- Bỏ đăng nhập Google, hạn mức, thống kê và tự cập nhật.
- Đổi tên, biểu tượng và thư mục dữ liệu.

Âm thanh bạn nói được gửi tới nhà cung cấp API bạn chọn, và họ tính phí theo mức dùng.

## Cài đặt

Cần macOS 14 trở lên, Xcode và [XcodeGen](https://github.com/yonaskolb/XcodeGen).

```bash
./scripts/install-cookie.sh
```

Lệnh này build, thay `/Applications/Cookie Voice.app` rồi mở app. Cấp quyền Micro và Trợ năng, dán khoá API là dùng được.

Mặc định app ký ad-hoc nên macOS có thể hỏi lại quyền sau mỗi lần build. Có chứng chỉ riêng thì chạy `SIGN_ID="Tên chứng chỉ" ./scripts/install-cookie.sh`. XcodeGen nằm chỗ khác thì đặt biến `XCODEGEN`.
