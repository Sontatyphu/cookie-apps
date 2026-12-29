# Mẫu dựng KEM - CAM - SERIF (kiểu MẶC ĐỊNH cho video quay thật, anh Sơn duyệt 22/12/2026)

Xen kẽ hai kiểu cảnh, chuyển cảnh mờ trắng:
- `face(...)`: toàn mặt, chữ serif lớn phía trên đầu, hiện từng từ. Màu dòng: `b` trắng, `y` vàng, `r` đỏ (ý tiêu cực), `i` nghiêng.
- `cream(...)`: nền kem, tiêu đề + minh hoạ + phụ đề, khung mặt nhỏ bên dưới. Minh hoạ có sẵn: `rows, halves, chips, people, biglogo, window, desk, timeline, chat, double, loop, bars`.
- `tin(...)`: ảnh chụp bài báo THẬT ở nửa trên, mặt hạ xuống nửa dưới, có vệt tô vàng theo lời đọc.

Tuyệt đối không dùng chữ xanh nước biển. Chỉ vàng, cam, đỏ, trắng, đen nâu.

## Cách dùng
1. Cắt sát xong, có `jobs/<ten>/public/raw/tight.mp4` (1,2x). Lấy mốc giờ từng câu từ transcript của chính tight.mp4.
2. Tạo `jobs/<ten>/canh.py` theo mẫu trong README của Cookie Edit.
3. **Video mới: gọi `dung(JOB,S,...)` KHÔNG có `nhip`** (mặc định 1.0).
4. Chạy từ thư mục gốc dự án: `python3 jobs/<ten>/canh.py` ra `out/xem-truoc.jpg` (mỗi cảnh một khung); `python3 jobs/<ten>/canh.py 3 7.5` xem đúng giây đó; `python3 jobs/<ten>/canh.py render` ra `out/final.mp4`.

## Làm mịn da
Tự chạy khi dựng, mức `MIN=35` trong `kem.py`, dùng `scripts/lam_min.py`, đã đo khớp với CapCut "Làm mịn 35%". Không cần mở CapCut và KHÔNG làm mịn thêm ở CapCut (sẽ thành hai lần).

