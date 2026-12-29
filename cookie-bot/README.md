# 🍪 Cookie Bot

Bot tự chăm khách trên fanpage Facebook, dùng API chính thức của Meta.

## Tính năng

- Khách bình luận đúng từ khoá: trả lời công khai và gửi một tin inbox kèm nút link hoặc file.
- Kịch bản riêng cho từng bài viết, hoặc trả lời mọi bình luận của một bài.
- Nút nhận quà: khách bấm rồi bot mới gửi file, mỗi khách một lần.
- Mời khách đăng ký nhận tin và gửi hàng loạt cho nhóm hợp lệ.
- Tìm lại khách đã tương tác mà chưa nhận quà.
- Trang quản lý có mật khẩu, thêm được vào màn hình điện thoại.
- Chế độ chạy thử `DRY_RUN`: ghi nhật ký, không gửi gì lên Facebook. Bản này bật sẵn.

## Chạy thử trên máy

Cần Node.js 22.

```bash
npm install
cp .dev.vars.mau .dev.vars
npm run db:local
npm run dev        # http://localhost:8787/app, mật khẩu: mat-khau-thu
npm test           # chạy ở cửa sổ khác khi npm run dev đang mở
```

## Chạy thật

1. Trong `wrangler.toml`, điền `PAGE_ID`, `database_id` và `id` của KV.
2. Làm theo [HUONG-DAN.md](HUONG-DAN.md) để đưa lên Cloudflare và gắn vào Facebook.
3. Đặt mật khẩu mạnh, không dùng các giá trị trong `.dev.vars.mau`.

Cần sửa theo thương hiệu của bạn: `src/privacy.html`, kịch bản mẫu trong `migrations/0001_init.sql`, và tên miền `trananhson.com` trong `src/index.js` (dùng để nhận ra khách đã được gửi link).
