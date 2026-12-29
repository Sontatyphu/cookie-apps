# Cookie Edit: app sửa video sau khi agent dựng bản nháp

Mở: app `Cookie Edit` trong thư mục Ứng dụng (`/Applications/Cookie Edit.app`). Mở thẳng một video: `open "cookieedit://<ten>"`. Hoặc chạy `python3 app/server.py` rồi vào http://127.0.0.1:8791. Chỉ chạy trong máy này, không đưa video lên mạng (phông chữ tải từ Google Fonts).

- `duan.py`: file dự án `jobs/<ten>/du-an.json`, đổi mốc giờ khi cắt/lấy lại, xuất video. `server.py`: máy chủ. `index.html`: giao diện.
- Hình xem trước dùng CHUNG trang chữ/đồ hoạ với bản xuất (`kem.trang`). Phần nền (mặt, khung nhỏ, chuyển cảnh) vẽ lại trong `index.html`: sửa `kem.py` phần `L_*`/`base` thì phải sửa cả hai.
- Đổi mức mịn xem được ngay vì `*.nhanh.mp4` chứa sẵn hai nửa: gốc và mịn 100.

- Màu: 14 màu mẫu nằm trong `LOC` của `index.html`, dựng gần giống bộ lọc yêu thích CapCut của anh Sơn, không phải file của CapCut. Công thức có hai bản phải giống nhau: `mauTinh()` trong `index.html` và `mau_bang()` trong `kem.py`. Chỉ tô hình quay, không tô nền kem và chữ.

## Cho agent
1. Dựng nháp `canh.py` như cũ, có thumbnail xong thì chạy `python3 app/duan.py tao jobs/<ten>`.
2. **Khi đã có `du-an.json` thì đó là bản chính.** Sửa file này, KHÔNG sửa `canh.py` và không render bằng `canh.py` nữa, nếu không sẽ mất phần anh Sơn đã sửa tay.
3. Sửa đúng chỗ anh chỉ, LUÔN đọc lại file ngay trước khi sửa:
   `python3 -c "import sys;sys.path.insert(0,'app');from duan import *;d=tai('dji-0048');d['canh'][4]['t1']='...';luu('dji-0048',d)"`
   App đang mở tự nạp lại. Bản cũ ở `jobs/<ten>/app/ban-cu/`.
4. Soát: `python3 app/duan.py xem jobs/<ten> 3 7.5` -> `jobs/<ten>/app/xem.jpg`. Xuất: `python3 app/duan.py xuat jobs/<ten>` -> `output/<ten>/<ten>-APP-vN.mp4` (không ghi đè bản cũ, tự gắn ảnh bìa).

`canh[i]`: `kieu` face|cream|tin, `a` giây bắt đầu; face có `dong[{t,mau,chu,dx,dy,s}]`, `nut`; cream có `k,t1,t2,phude[{t,chu}],mh{html,ting}`; tin có `anh,t_in,crop,to`. `lop[]`: chữ/ảnh thêm tự do. `segs`: đoạn giữ (ms, video gốc), `toc` 1.2, `min` 35, `mau` (null = màu gốc, hoặc `{ten,muc 0..100,sg,tp,bh,am,hg,vs,vt,at -100..100}`), `giong` dB, `nhac`, `bia`.
