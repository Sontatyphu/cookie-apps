CREATE TABLE rules (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  name           TEXT    NOT NULL,
  keywords       TEXT    NOT NULL DEFAULT '',   -- cách nhau bằng dấu phẩy
  match_any      INTEGER NOT NULL DEFAULT 0,    -- 1 = trả lời mọi comment
  post_id        TEXT    NOT NULL DEFAULT '',   -- rỗng = mọi bài
  comment_reply  TEXT    NOT NULL DEFAULT '',
  message_text   TEXT    NOT NULL DEFAULT '',
  button_label   TEXT    NOT NULL DEFAULT '',
  button_url     TEXT    NOT NULL DEFAULT '',
  file_key       TEXT    NOT NULL DEFAULT '',
  file_name      TEXT    NOT NULL DEFAULT '',
  file_label     TEXT    NOT NULL DEFAULT '',
  once_per_user  INTEGER NOT NULL DEFAULT 1,
  active         INTEGER NOT NULL DEFAULT 1,
  created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE events (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  at         TEXT NOT NULL,
  kind       TEXT NOT NULL,          -- comment | message
  rule_id    INTEGER,
  rule_name  TEXT,
  user_id    TEXT,
  user_name  TEXT,
  post_id    TEXT,
  ref_id     TEXT,                   -- comment_id hoặc message mid
  text       TEXT,
  status     TEXT NOT NULL,          -- ok | dry | error | skipped
  error      TEXT
);
CREATE INDEX idx_events_at   ON events(at);
CREATE INDEX idx_events_user ON events(kind, rule_id, user_id, post_id);

-- chống xử lý trùng khi Facebook gửi lại cùng một sự kiện
CREATE TABLE processed (
  ref_id TEXT PRIMARY KEY,
  at     TEXT NOT NULL
);

CREATE TABLE settings (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
INSERT INTO settings(key, value) VALUES ('enabled', '1');

INSERT INTO rules (name, keywords, comment_reply, message_text, button_label, button_url, active) VALUES (
  'Đăng ký chương trình',
  'tham gia, thamgia, đăng ký, dang ky, đăng kí',
  'Dạ {ten} ơi, em [đã gửi|vừa gửi] link đăng ký [vào inbox|qua tin nhắn] rồi ạ, {ten} [kiểm tra|xem] tin nhắn giúp em nhé [❤️|🥰|🌷]',
  'Dạ {ten} ơi, em xin gửi link đăng ký tham gia chương trình nhé ạ. {ten} bấm vào nút bên dưới để đăng kí nhận lịch và thông tin chương trình ạ 👇',
  'Đăng ký ngay',
  'https://dangky.trananhson.com',
  1
);

INSERT INTO rules (name, keywords, comment_reply, message_text, file_label, active) VALUES (
  'Tặng tài liệu PDF',
  'tài liệu, tai lieu, xin tài liệu, nhận tài liệu',
  'Dạ {ten} ơi, em [đã gửi|vừa gửi] tài liệu [vào inbox|qua tin nhắn] cho mình rồi ạ [📩|🎁|❤️]',
  'Dạ {ten} ơi, đây là tài liệu tặng mình ạ. {ten} bấm nút bên dưới để tải về nhé 👇',
  'Tải tài liệu',
  0
);
