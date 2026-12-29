// Chế độ dự phòng: khi D1 không dùng được (vd hết hạn mức đọc trong ngày), bot vẫn trả lời khách bằng
// bản sao kịch bản trong KV. Nhật ký ghi tạm vào KV, khi D1 chạy lại thì chép về (replayBackup).
import { norm } from './logic.js';

const SNAP = 'snapshot:rules';
const EV = 'x:ev:';
const OPT = 'x:opt:';
const KEEP = { expirationTtl: 7 * 86400 };

export const isDbDown = (e) => /D1_|D1 |no such table/i.test(String(e?.message || e));

export async function saveSnapshot(env) {
  const rules = (await env.DB.prepare('SELECT * FROM rules ORDER BY id').all()).results;
  const s = await env.DB.prepare("SELECT value FROM settings WHERE key = 'enabled'").first();
  await env.FILES.put(SNAP, JSON.stringify({ enabled: !s || s.value === '1', rules }));
}
export const loadSnapshot = async (env) => (await env.FILES.get(SNAP, 'json')) || { enabled: false, rules: [] };

// Mỗi sự kiện chỉ tốn 1 lượt ghi KV; khoá cũng dùng để chống trả lời trùng.
export const commentKey = (userId, ruleId, postId) => `${EV}c:${userId}:${ruleId}:${String(postId).split('_').pop()}`;
export const giftKey = (psid, ruleId) => `${EV}g:${psid}:${ruleId}`;
// KV gói miễn phí chỉ cho 1.000 lượt ghi/ngày: hết lượt thì mất dòng nhật ký, nhưng khách vẫn phải được trả lời.
const soft = (p, what) => p.catch((e) => { console.warn('KV', what, e.message); return null; });
export const seen = (env, key) => soft(env.FILES.get(key, 'json'), 'đọc');
export const saveEvent = (env, key, ev) => soft(env.FILES.put(key || `${EV}z:${Date.now()}:${crypto.randomUUID().slice(0, 8)}`, JSON.stringify(ev), KEEP), 'ghi');
export const saveOptin = (env, psid, row) => env.FILES.put(OPT + psid, JSON.stringify(row), KEEP);

export async function ruleFromBackup(env, psid, rules) {
  const l = (await soft(env.FILES.list({ prefix: `${EV}c:${psid}:`, limit: 20 }), 'liệt kê')) || { keys: [] };
  const ids = l.keys.map((k) => Number(k.name.split(':')[4])).sort((a, b) => b - a);
  return rules.find((r) => r.id === ids[0]) || null;
}

// Đoạn chữ cố định dài nhất trong tin mời, để nhận ra tin đó thuộc kịch bản nào.
const fixedPart = (tpl) => String(tpl).replace(/\[[^\[\]]*\|[^\[\]]*\]/g, '{ten}').split(/\{[^}]+\}/).map(norm).sort((a, b) => b.length - a.length)[0] || '';
export function ruleFromMessages(pageMessages, rules) {
  for (const m of pageMessages) { // mới nhất trước
    const text = norm(JSON.stringify(m));
    const hit = rules.filter((r) => r.gate_label && fixedPart(r.message_text).length > 12 && text.includes(fixedPart(r.message_text))).sort((a, b) => b.id - a.id)[0];
    if (hit) return hit;
  }
  return null;
}

export async function replayBackup(env) {
  const l = await env.FILES.list({ prefix: 'x:', limit: 150 });
  for (const { name } of l.keys) {
    const v = await env.FILES.get(name, 'json');
    if (v && name.startsWith(OPT)) {
      await env.DB.prepare(`INSERT INTO subscribers (psid, token, expires_at, status, topic, at) VALUES (?,?,?,?,?,?)
        ON CONFLICT(psid) DO UPDATE SET token = excluded.token, expires_at = excluded.expires_at, status = excluded.status, topic = excluded.topic, at = excluded.at`)
        .bind(v.psid, v.token, v.expires_at, v.status, v.topic, v.at).run();
    } else if (v) {
      const stmts = [env.DB.prepare('INSERT INTO events (at, kind, rule_id, rule_name, user_id, user_name, post_id, ref_id, text, status, error) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
        .bind(v.at, v.kind, v.rule_id ?? null, v.rule_name ?? null, v.user_id || '', v.user_name || '', v.post_id || '', v.ref_id || '', v.text || '', v.status, v.error || '')];
      if (v.user_id && v.status === 'ok') stmts.push(env.DB.prepare(`INSERT INTO contacts (psid, name, first_at, last_at, source) VALUES (?,?,?,?,?)
        ON CONFLICT(psid) DO UPDATE SET last_at = MAX(contacts.last_at, excluded.last_at), name = CASE WHEN excluded.name <> '' THEN excluded.name ELSE contacts.name END`)
        .bind(v.user_id, v.user_name || '', v.at, v.at, v.kind === 'comment' ? 'comment' : 'inbox'));
      await env.DB.batch(stmts);
    }
    await env.FILES.delete(name);
  }
  return l.keys.length;
}
