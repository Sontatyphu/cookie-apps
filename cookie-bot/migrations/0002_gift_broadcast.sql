-- Bước "bấm nút nhận quà" + mời đăng ký nhận tin
ALTER TABLE rules ADD COLUMN gate_label  TEXT NOT NULL DEFAULT '';  -- có chữ = khách phải bấm nút này mới nhận quà
ALTER TABLE rules ADD COLUMN gift_text   TEXT NOT NULL DEFAULT '';  -- lời gửi kèm khi trao quà
ALTER TABLE rules ADD COLUMN optin_title TEXT NOT NULL DEFAULT '';  -- có chữ = mời khách đăng ký nhận tin hằng tuần

-- Danh bạ khách đã tương tác (để gửi hàng loạt trong 24 giờ)
CREATE TABLE contacts (
  psid      TEXT PRIMARY KEY,
  name      TEXT NOT NULL DEFAULT '',
  first_at  TEXT NOT NULL,
  last_at   TEXT NOT NULL,
  source    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_contacts_last ON contacts(last_at);

-- Khách đã bấm đồng ý nhận tin định kỳ (Marketing Messages)
CREATE TABLE subscribers (
  psid        TEXT PRIMARY KEY,
  token       TEXT NOT NULL,
  expires_at  TEXT NOT NULL DEFAULT '',
  status      TEXT NOT NULL DEFAULT 'active',   -- active | stopped
  topic       TEXT NOT NULL DEFAULT '',
  at          TEXT NOT NULL
);

-- Các đợt gửi hàng loạt
CREATE TABLE broadcasts (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  at        TEXT NOT NULL,
  audience  TEXT NOT NULL,          -- h24 | subscribers
  text      TEXT NOT NULL,
  button_label TEXT NOT NULL DEFAULT '',
  button_url   TEXT NOT NULL DEFAULT '',
  total     INTEGER NOT NULL DEFAULT 0,
  sent      INTEGER NOT NULL DEFAULT 0,
  failed    INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE broadcast_queue (
  bid     INTEGER NOT NULL,
  psid    TEXT NOT NULL,
  name    TEXT NOT NULL DEFAULT '',
  token   TEXT NOT NULL DEFAULT '',
  status  TEXT NOT NULL DEFAULT 'pending',   -- pending | ok | error
  error   TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (bid, psid)
);
