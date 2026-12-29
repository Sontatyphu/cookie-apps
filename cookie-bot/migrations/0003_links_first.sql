-- Tin đầu tiên có sẵn các nút link, kèm nút bấm (vd "Nhận thêm ưu đãi")
ALTER TABLE rules ADD COLUMN button2_label TEXT NOT NULL DEFAULT '';
ALTER TABLE rules ADD COLUMN button2_url   TEXT NOT NULL DEFAULT '';
ALTER TABLE rules ADD COLUMN links_first   INTEGER NOT NULL DEFAULT 0;  -- 1 = gửi link ngay, nút bấm chỉ để mở lời mời nhận tin
