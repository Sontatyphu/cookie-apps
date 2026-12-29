# 🍪 Cookie Bot: hướng dẫn

Khách comment đúng từ khoá dưới bài viết của page **Trần Anh Sơn**, bot sẽ:
1. Trả lời công khai ngay dưới comment ("Dạ Hoa ơi, em đã gửi inbox rồi ạ").
2. Gửi 1 tin vào inbox của khách, kèm nút bấm mở link hoặc tải file PDF.

Anh quản lý mọi thứ trong app Cookie Bot: thêm, sửa từ khoá, tải file lên, bật tắt bot, xem nhật ký.

## Chạy thử trên máy

```
npm run db:local     # lần đầu
npm run dev          # mở http://localhost:8787/app, mật khẩu trong file .dev.vars
npm test             # 30 bài kiểm tra tự động
```

## Đưa lên mạng (Cloudflare, miễn phí)

1. Đăng nhập Cloudflare: `./node_modules/.bin/wrangler login`
2. Tạo database và kho file, rồi dán 2 ID nhận được vào `wrangler.toml`:
   ```
   ./node_modules/.bin/wrangler d1 create cookie-bot
   ./node_modules/.bin/wrangler kv namespace create FILES
   npm run db:remote
   ```
3. Đặt 4 bí mật. Mỗi lệnh sẽ hỏi giá trị, **anh tự dán**:
   ```
   ./node_modules/.bin/wrangler secret put PAGE_TOKEN
   ./node_modules/.bin/wrangler secret put APP_SECRET
   ./node_modules/.bin/wrangler secret put VERIFY_TOKEN
   ./node_modules/.bin/wrangler secret put ADMIN_PASSWORD
   ```
4. `npm run deploy`. Cloudflare trả về địa chỉ dạng `https://cookie-bot.<tên>.workers.dev`.

## Gắn vào Facebook (Meta App mà fb-agent đang dùng)

1. developers.facebook.com, mở app, vào **Webhooks** và chọn **Page**:
   - Callback URL: `https://cookie-bot.<tên>.workers.dev/webhook`
   - Verify Token: giống hệt `VERIFY_TOKEN` ở trên
   - Tích chọn **feed** và **messages**
2. Gắn page vào app (Messenger hoặc Webhooks, chọn page Trần Anh Sơn và bấm Subscribe).
3. Page Token cần các quyền: `pages_manage_engagement`, `pages_read_user_content`, `pages_messaging`, `pages_manage_metadata`, `pages_show_list`.
4. App phải ở chế độ **Live**. Ô Privacy Policy URL điền: `https://cookie-bot.<tên>.workers.dev/privacy`
5. Trong `wrangler.toml` đổi `DRY_RUN = "0"`, rồi chạy `npm run deploy`.
6. Nhờ **một người không phải admin page** comment "tham gia" để kiểm tra.

## Cài app lên điện thoại

Mở `https://cookie-bot.<tên>.workers.dev/app` bằng Safari (iPhone) hoặc Chrome (Android), chọn **Chia sẻ → Thêm vào màn hình chính**.

## Viết nội dung trả lời

- `{ten}` là tên gọi của khách: "Trần Anh Sơn" thành "Sơn". Không lấy được tên thì bot gọi "anh/chị".
- `[a|b|c]` để bot chọn ngẫu nhiên một trong các câu. Facebook không thích các câu trả lời giống hệt nhau, nên luôn dùng cách này.
- Facebook chỉ cho gửi **1 tin inbox cho mỗi comment**, nên link và file được gắn thành nút trong cùng tin đó.
