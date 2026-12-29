// Cookie Bot — tự trả lời comment fanpage + nhắn inbox (link / file) qua API chính thức của Meta.
import { APP_HTML, PRIVACY_HTML, MANIFEST, ICON_SVG, SW_JS } from './ui.js';
import { norm, pickRule, render, displayName, samePost } from './logic.js';
import { isDbDown, saveSnapshot, loadSnapshot, commentKey, giftKey, seen, saveEvent, saveOptin, ruleFromBackup, ruleFromMessages, replayBackup } from './backup.js';

const enc = new TextEncoder();
const MAX_FILE = 20 * 1024 * 1024;

export default {
  // Mỗi giờ: chép nhật ký tạm về D1 (nếu D1 đã chạy lại) và làm mới bản sao kịch bản.
  async scheduled(_ev, env, ctx) {
    ctx.waitUntil((async () => { await replayBackup(env); await saveSnapshot(env); })().catch((e) => console.warn('scheduled', e.message)));
  },
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const p = url.pathname;
    try {
      if (p === '/webhook') {
        return req.method === 'GET' ? verifyWebhook(url, env) : await receiveWebhook(req, url, env, ctx);
      }
      if (p === '/') return Response.redirect(url.origin + '/app', 302);
      if (p === '/app') return page(APP_HTML);
      if (p === '/privacy') return page(PRIVACY_HTML);
      if (p === '/manifest.json') return json(MANIFEST);
      if (p === '/icon.svg') return new Response(ICON_SVG, { headers: { 'content-type': 'image/svg+xml', 'cache-control': 'public, max-age=86400' } });
      if (p === '/sw.js') return new Response(SW_JS, { headers: { 'content-type': 'application/javascript' } });
      if (p.startsWith('/f/')) return await serveFile(p, env);
      if (p === '/health') return await health(env);
      if (p.startsWith('/api/')) {
        try {
          const res = await api(req, url, env);
          if (req.method !== 'GET' && res.ok && /^\/api\/(rules|toggle)/.test(p)) ctx.waitUntil(saveSnapshot(env).catch((e) => console.warn('snapshot', e.message)));
          return res;
        } catch (e) {
          if (!isDbDown(e)) throw e;
          if (p === '/api/state') { const s = await loadSnapshot(env); return json({ enabled: s.enabled, dryRun: env.DRY_RUN === '1', pageId: env.PAGE_ID, rules: s.rules, events: [], stats: [], dbDown: true }); }
          return json({ error: 'Kho dữ liệu đang hết hạn mức trong ngày, mở lại lúc 7:00 sáng. Bot vẫn trả lời khách bằng chế độ dự phòng.' }, 503);
        }
      }
      return new Response('Not found', { status: 404 });
    } catch (e) {
      console.error(e);
      return json({ error: String(e?.message || e) }, 500);
    }
  },
};

/* Kiểm tra kết nối (chỉ đọc, không gửi gì). Chỉ trả về đúng/sai, không lộ bí mật. */
async function health(env) {
  const out = { token_ok: false, app_secret_ok: false, page_ok: false, subscribed: [] };
  if (!env.PAGE_TOKEN || !env.APP_SECRET) return json(out);
  const proof = await hmacHex(env.APP_SECRET, env.PAGE_TOKEN);
  const v = env.GRAPH_VERSION || 'v26.0';
  const get = async (path, withProof) => {
    const r = await fetch(`https://graph.facebook.com/${v}${path}${withProof ? (path.includes('?') ? '&' : '?') + 'appsecret_proof=' + proof : ''}`,
      { headers: { authorization: `Bearer ${env.PAGE_TOKEN}` } });
    return r.json().catch(() => ({}));
  };
  const me = await get('/me?fields=id', false);
  out.token_ok = !!me.id;
  out.page_ok = me.id === env.PAGE_ID;
  if (out.token_ok) {
    out.app_secret_ok = !!(await get('/me?fields=id', true)).id;
    const subs = await get(`/${env.PAGE_ID}/subscribed_apps`, false);
    out.subscribed = (subs.data || []).flatMap((a) => a.subscribed_fields || []);
  }
  return json(out);
}

/* ───────────── Webhook ───────────── */

function verifyWebhook(url, env) {
  const q = url.searchParams;
  if (q.get('hub.mode') === 'subscribe' && env.VERIFY_TOKEN && q.get('hub.verify_token') === env.VERIFY_TOKEN) {
    return new Response(q.get('hub.challenge') || '', { status: 200 });
  }
  return new Response('Forbidden', { status: 403 });
}

async function receiveWebhook(req, url, env, ctx) {
  const raw = await req.text();
  const sig = req.headers.get('x-hub-signature-256') || '';
  if (!env.APP_SECRET || !safeEqual(sig, 'sha256=' + (await hmacHex(env.APP_SECRET, raw)))) {
    return new Response('Bad signature', { status: 403 });
  }
  let body;
  try { body = JSON.parse(raw); } catch { return new Response('Bad JSON', { status: 400 }); }
  if (body.object === 'page') {
    ctx.waitUntil(handlePageEvent(body, env, url.origin).catch((e) => console.error('handlePageEvent', e)));
  }
  // Trả 200 ngay, Facebook không phải chờ.
  return new Response('EVENT_RECEIVED');
}

async function handlePageEvent(body, env, origin) {
  let rules;
  try {
    if ((await getSetting(env, 'enabled', '1')) !== '1') return;
    rules = (await env.DB.prepare('SELECT * FROM rules WHERE active = 1 ORDER BY id').all()).results;
  } catch (e) {
    if (!isDbDown(e)) throw e;
    return handleWithoutDb(body, env, origin);
  }
  for (const entry of body.entry || []) {
    for (const ch of entry.changes || []) {
      const v = ch.value || {};
      if (ch.field === 'feed' && v.item === 'comment' && v.verb === 'add') await handleComment(v, rules, env, origin);
    }
    for (const m of entry.messaging || []) {
      if (m.message?.is_echo) continue;
      if (m.sender?.id && m.sender.id !== env.PAGE_ID) await touchContact(env, m.sender.id, '', 'inbox');
      if (m.postback) await handlePostback(m, rules, env, origin, false);
      else if (m.optin) await handleOptin(m, env);
      else if (m.message?.text) await handleMessage(m, rules, env, origin);
    }
    // Khi Meta AI đang giữ cuộc trò chuyện, Facebook gửi sự kiện cho Cookie Bot dưới dạng "standby".
    for (const m of entry.standby || []) {
      if (m.message?.is_echo || !m.sender?.id || m.sender.id === env.PAGE_ID) continue;
      await touchContact(env, m.sender.id, '', 'inbox');
      // Qua kênh standby, Facebook KHÔNG gửi kèm payload của nút, nên không được lọc theo payload ở đây.
      if (m.postback) await handlePostback(m, rules, env, origin, true);
      else if (m.optin) await handleOptin(m, env);
    }
  }
}

/* ───────────── Chạy khi D1 không dùng được ───────────── */

async function handleWithoutDb(body, env, origin) {
  const snap = await loadSnapshot(env);
  if (!snap.enabled) return;
  const rules = snap.rules.filter((r) => r.active);
  for (const entry of body.entry || []) {
    for (const ch of entry.changes || []) {
      const v = ch.value || {};
      if (ch.field === 'feed' && v.item === 'comment' && v.verb === 'add') await backupComment(v, rules, env, origin);
    }
    for (const [list, standby] of [[entry.messaging, false], [entry.standby, true]]) {
      for (const m of list || []) {
        const psid = m.sender?.id;
        if (!psid || psid === env.PAGE_ID || m.message?.is_echo) continue;
        if (m.postback) await backupTap(m, snap.rules, env, origin);
        else if (m.optin) await handleOptin(m, env);
        // Khách nhắn chữ: vẫn nhường cho Meta AI, trừ khi khách đang chờ bấm nút nhận quà.
        else if (m.message && !standby && !(await ruleFromBackup(env, psid, rules))?.gate_label) await handOver(env, psid);
      }
    }
  }
}

async function backupComment(v, rules, env, origin) {
  const fromId = v.from?.id || '';
  // Gửi bù (v.recover): Facebook không trả tên người comment, khi đó chống trùng theo mã comment.
  if (!v.comment_id || (!fromId && !v.recover) || fromId === env.PAGE_ID) return 'bỏ qua';
  const rule = pickRule(rules, v.message || '', v.post_id || '', 'comment');
  if (!rule) return 'không có kịch bản';
  let key = fromId ? commentKey(fromId, rule.id, v.post_id || '') : 'done:' + v.comment_id;
  if (await seen(env, key)) return 'đã trả lời';
  const ev = { at: nowIso(), kind: 'comment', rule_id: rule.id, rule_name: rule.name, user_id: fromId, user_name: v.from?.name || '', post_id: v.post_id || '', ref_id: v.comment_id, text: (v.message || '').slice(0, 500), status: env.DRY_RUN === '1' ? 'dry' : 'ok', error: '' };
  await saveEvent(env, key, ev);
  const name = displayName(v.from?.name);
  const errors = [];
  if (hasInbox(rule)) {
    try {
      const sent = await graph(env, `/${env.PAGE_ID}/messages`, { recipient: { comment_id: v.comment_id }, message: rule.gate_label ? buildGateMessage(rule, name) : buildMessage(rule, name, origin) });
      if (sent.recipient_id && !fromId) { ev.user_id = sent.recipient_id; key = commentKey(ev.user_id, rule.id, v.post_id || ''); await saveEvent(env, key, ev); }
      if (sent.recipient_id && !rule.gate_label) await handOver(env, sent.recipient_id);
    } catch (e) { errors.push('Nhắn inbox: ' + e.message); }
  }
  // Tin inbox đã được gửi từ trước thì comment cũng đã có trả lời, không trả lời thêm lần nữa.
  if (rule.comment_reply.trim() && !/already replied/i.test(errors[0] || '')) {
    try { await graph(env, `/${v.comment_id}/comments`, { message: render(rule.comment_reply, name) }); }
    catch (e) { errors.push('Trả lời comment: ' + e.message); }
  }
  if (errors.length) await saveEvent(env, key, { ...ev, status: 'error', error: errors.join(' | ') });
  return errors.join(' | ') || 'ok';
}

async function readChat(env, psid) {
  const d = await graph(env, `/${env.PAGE_ID}/conversations?platform=messenger&user_id=${psid}&fields=messages.limit(20){message,from,created_time,attachments}`, null, 'GET');
  return d.data?.[0]?.messages?.data || [];
}

async function backupTap(m, rules, env, origin) {
  const psid = m.sender.id;
  const g = (m.postback.payload || '').match(/^CB:GIFT:(\d+)$/);
  const t = norm(m.postback.title);
  const cands = rules.filter((r) => r.gate_label && norm(r.gate_label.slice(0, 20)) === t);
  let rule = g ? rules.find((r) => r.id === Number(g[1])) : null;
  if (!g) {
    if (m.postback.payload || !t || !cands.length) return;
    rule = await ruleFromBackup(env, psid, cands);
    if (!rule) rule = ruleFromMessages((await readChat(env, psid).catch(() => [])).filter((x) => x.from?.id === env.PAGE_ID), cands);
  }
  if (!rule) return saveEvent(env, '', { at: nowIso(), kind: 'gift', user_id: psid, text: m.postback.title, status: 'error', error: 'Khách bấm nhận quà nhưng không tìm ra kịch bản' });
  return backupGift(env, psid, rule, '', m.postback.mid || String(m.timestamp || ''), m.postback.title, origin);
}

async function backupGift(env, psid, rule, fullName, mid, text, origin) {
  const key = giftKey(psid, rule.id);
  const old = await seen(env, key);
  if (old && old.status !== 'error' && (old.ref_id === mid || Date.now() - Date.parse(old.at) < 60e3)) return 'đã gửi';
  let name = fullName;
  if (!name && env.DRY_RUN !== '1') {
    try { const u = await graph(env, `/${psid}?fields=first_name,last_name`, null, 'GET'); name = [u.last_name, u.first_name].filter(Boolean).join(' '); } catch { /* xưng anh/chị */ }
  }
  const ev = { at: nowIso(), kind: 'gift', rule_id: rule.id, rule_name: rule.name, user_id: psid, user_name: name, ref_id: mid, text, status: env.DRY_RUN === '1' ? 'dry' : 'ok', error: '' };
  try { await deliverGift(env, psid, rule, displayName(name), origin); }
  catch (e) { ev.status = 'error'; ev.error = 'Trao quà: ' + e.message; }
  await saveEvent(env, key, ev);
  return ev.error || 'ok';
}

async function claim(env, refId) {
  const r = await env.DB.prepare('INSERT OR IGNORE INTO processed(ref_id, at) VALUES (?, ?)').bind(refId, nowIso()).run();
  return r.meta.changes > 0;
}

async function handleComment(v, rules, env, origin) {
  const fromId = v.from?.id || '';
  if (!v.comment_id || fromId === env.PAGE_ID) return; // bỏ qua comment của chính page
  if (!(await claim(env, 'c:' + v.comment_id))) return;

  const rule = pickRule(rules, v.message || '', v.post_id || '', 'comment');
  if (!rule) return;

  const name = displayName(v.from?.name);
  const base = { kind: 'comment', rule, userId: fromId, userName: v.from?.name || '', postId: v.post_id, refId: v.comment_id, text: v.message || '' };

  if (rule.once_per_user && fromId) {
    const seen = await env.DB.prepare(
      "SELECT post_id FROM events WHERE kind = 'comment' AND rule_id = ? AND user_id = ? AND status IN ('ok','dry')"
    ).bind(rule.id, fromId).all();
    if (seen.results.some((r) => samePost(r.post_id, v.post_id))) {
      return logEvent(env, { ...base, status: 'skipped', error: 'Khách đã được trả lời ở bài này' });
    }
  }

  const errors = [];
  if (rule.comment_reply.trim()) {
    try { await graph(env, `/${v.comment_id}/comments`, { message: render(rule.comment_reply, name) }); }
    catch (e) { errors.push('Trả lời comment: ' + e.message); }
  }
  if (hasInbox(rule)) {
    // Private Reply: Facebook cho gửi đúng 1 tin vào inbox của người đã comment.
    try {
      const payload = { recipient: { comment_id: v.comment_id }, message: rule.gate_label ? buildGateMessage(rule, name) : buildMessage(rule, name, origin) };
      let sent;
      try { sent = await graph(env, `/${env.PAGE_ID}/messages`, payload); }
      catch (e) {
        // Meta AI đang giữ cuộc trò chuyện: xin lại quyền rồi gửi lần nữa.
        if (!fromId || !/thread|#10\b/i.test(e.message)) throw e;
        await graph(env, '/me/take_thread_control', { recipient: { id: fromId }, metadata: 'cookie-bot' }).catch(() => {});
        sent = await graph(env, `/${env.PAGE_ID}/messages`, payload);
      }
      if (sent.recipient_id) await touchContact(env, sent.recipient_id, v.from?.name || '', 'comment');
      // Gửi xong thì nhường cuộc trò chuyện cho Meta AI. Nếu đang chờ khách bấm nút nhận quà thì giữ lại.
      if (sent.recipient_id && !rule.gate_label) await handOver(env, sent.recipient_id);
    } catch (e) { errors.push('Nhắn inbox: ' + e.message); }
  }
  await logEvent(env, { ...base, status: errors.length ? 'error' : env.DRY_RUN === '1' ? 'dry' : 'ok', error: errors.join(' | ') });
}

async function handleMessage(m, rules, env, origin) {
  const psid = m.sender?.id;
  if (!psid || psid === env.PAGE_ID) return;
  if (!(await claim(env, 'm:' + (m.message.mid || `${psid}:${m.timestamp}`)))) return;

  const rule = pickRule(rules, m.message.text, '', 'message');
  // Không có từ khoá: Cookie Bot không trả lời, nhường cho Meta AI.
  // Riêng khách chưa bấm nút nhận quà thì giữ cuộc trò chuyện, nếu nhường thì cú bấm sau đó sẽ bị mất.
  if (!rule || !hasInbox(rule)) return (await pendingGift(env, psid)) ? undefined : handOver(env, psid);

  let fullName = '';
  if (env.DRY_RUN !== '1') {
    try { const u = await graph(env, `/${psid}?fields=first_name,last_name`, null, 'GET'); fullName = [u.last_name, u.first_name].filter(Boolean).join(' '); }
    catch { /* không có quyền đọc tên thì xưng "anh/chị" */ }
  }
  const base = { kind: 'message', rule, userId: psid, userName: fullName, postId: '', refId: m.message.mid || '', text: m.message.text };
  try {
    if (fullName) await touchContact(env, psid, fullName, 'inbox');
    if (rule.gate_label) {
      await deliverGift(env, psid, rule, displayName(fullName), origin);
    } else {
      await graph(env, `/${env.PAGE_ID}/messages`, { recipient: { id: psid }, messaging_type: 'RESPONSE', message: buildMessage(rule, displayName(fullName), origin) });
      await handOver(env, psid);
    }
    await logEvent(env, { ...base, status: env.DRY_RUN === '1' ? 'dry' : 'ok' });
  } catch (e) {
    await logEvent(env, { ...base, status: 'error', error: 'Nhắn inbox: ' + e.message });
  }
}

/* Khách bấm nút "Nhận quà": cú bấm này mở cửa sổ 24 giờ, nên gửi được file + lời mời nhận tin. */
async function handlePostback(m, rules, env, origin, standby) {
  const psid = m.sender.id;
  const pl = m.postback.payload || '';
  const g = pl.match(/^CB:GIFT:(\d+)$/);
  // Mất payload (kênh standby): tìm lại quà theo bài khách đã comment và chữ trên nút.
  const ruleId = g ? Number(g[1]) : pl ? null : await ruleIdFromTap(env, psid, m.postback.title, rules);
  if (!ruleId) return;
  if (!(await claim(env, 'p:' + (m.postback.mid || `${psid}:${m.timestamp}`)))) return;
  const rule = (await env.DB.prepare('SELECT * FROM rules WHERE id = ?').bind(ruleId).all()).results[0];
  const c = await env.DB.prepare('SELECT name FROM contacts WHERE psid = ?').bind(psid).first();
  const base = { kind: 'gift', rule, userId: psid, userName: c?.name || '', text: m.postback.title || 'Bấm nhận quà' };
  if (!rule) return logEvent(env, { ...base, status: 'skipped', error: 'Kịch bản đã bị xoá' });
  try {
    if (standby) await takeThread(env, psid);
    await deliverGift(env, psid, rule, displayName(c?.name || ''), origin);
    await logEvent(env, { ...base, status: env.DRY_RUN === '1' ? 'dry' : 'ok' });
  } catch (e) {
    await logEvent(env, { ...base, status: 'error', error: 'Trao quà: ' + e.message });
  }
}

async function takeThread(env, psid) {
  try { await graph(env, '/me/take_thread_control', { recipient: { id: psid }, metadata: 'cookie-bot' }); return ''; }
  catch (e) { console.warn('take_thread_control', psid, e.message); return e.message; }
}

/* Kịch bản có nút nhận quà mà khách đã được nhắn trong 24 giờ qua nhưng chưa nhận quà. */
async function pendingGift(env, psid) {
  return env.DB.prepare(`SELECT e.rule_id FROM events e INDEXED BY idx_events_user JOIN rules r ON r.id = e.rule_id
    WHERE e.kind = 'comment' AND e.rule_id IN (SELECT id FROM rules WHERE gate_label <> '') AND e.status IN ('ok','dry') AND e.user_id = ? AND r.links_first = 0 AND e.at > ${SINCE_24H}
      AND NOT EXISTS (SELECT 1 FROM events g WHERE g.kind = 'gift' AND g.status IN ('ok','dry') AND g.user_id = e.user_id AND g.rule_id = e.rule_id AND g.id > e.id)
    ORDER BY e.id DESC LIMIT 1`).bind(psid).first();
}

async function ruleIdFromTap(env, psid, title, rules) {
  const t = norm(title);
  if (!t || !rules.some((r) => r.gate_label && norm(r.gate_label.slice(0, 20)) === t)) return null;
  const rows = (await env.DB.prepare(`SELECT e.rule_id, r.gate_label FROM events e INDEXED BY idx_events_user JOIN rules r ON r.id = e.rule_id
    WHERE e.kind = 'comment' AND e.rule_id IN (SELECT id FROM rules WHERE gate_label <> '') AND e.status IN ('ok','dry') AND e.user_id = ? ORDER BY e.id DESC LIMIT 10`).bind(psid).all()).results;
  const hit = rows.find((r) => norm(r.gate_label.slice(0, 20)) === t);
  if (!hit) await logEvent(env, { kind: 'gift', userId: psid, text: title, status: 'error', error: 'Khách bấm nhận quà nhưng không tìm ra kịch bản' });
  return hit?.rule_id || null;
}

async function deliverGift(env, psid, rule, name, origin) {
  const post = (message) => graph(env, `/${env.PAGE_ID}/messages`, { recipient: { id: psid }, messaging_type: 'RESPONSE', message });
  const send = async (message) => {
    try { return await post(message); }
    catch (e) {
      if (!/thread|#10\b/i.test(e.message)) throw e;
      const why = await takeThread(env, psid);
      if (why) throw new Error(`${e.message} (lấy lại cuộc chat không được: ${why})`);
      return post(message);
    }
  };
  for (const msg of buildGiftMessages(rule, name, origin)) await send(msg);
  if (rule.optin_title) {
    try { await send(buildOptinMessage(rule, name)); }
    catch (e) { console.warn('optin', e.message); await logEvent(env, { kind: 'optin', rule, userId: psid, userName: '', text: 'Mời nhận tin', status: 'error', error: 'Mời nhận tin: ' + e.message }); }
  }
  await handOver(env, psid);
}

/* Khách bấm "Nhận tin" (hoặc tắt nhận tin) trên lời mời. */
async function handleOptin(m, env) {
  const o = m.optin || {};
  if (o.type !== 'notification_messages') return;
  try { return await storeOptin(m, o, env); }
  catch (e) {
    if (!isDbDown(e)) throw e;
    if (o.notification_messages_token) await saveOptin(env, m.sender.id, { psid: m.sender.id, token: o.notification_messages_token, expires_at: o.token_expiry_timestamp ? new Date(Number(o.token_expiry_timestamp)).toISOString() : '',
      status: o.notification_messages_status === 'STOP_NOTIFICATIONS' ? 'stopped' : 'active', topic: o.payload || '', at: nowIso() });
  }
}

async function storeOptin(m, o, env) {
  const psid = m.sender.id;
  const stopped = o.notification_messages_status === 'STOP_NOTIFICATIONS';
  if (o.notification_messages_token) {
    const exp = o.token_expiry_timestamp ? new Date(Number(o.token_expiry_timestamp)).toISOString() : '';
    await env.DB.prepare(`INSERT INTO subscribers (psid, token, expires_at, status, topic, at) VALUES (?,?,?,?,?,?)
      ON CONFLICT(psid) DO UPDATE SET token = excluded.token, expires_at = excluded.expires_at, status = excluded.status, topic = excluded.topic, at = excluded.at`)
      .bind(psid, o.notification_messages_token, exp, stopped ? 'stopped' : 'active', o.payload || '', nowIso()).run();
  } else if (stopped) {
    await env.DB.prepare("UPDATE subscribers SET status = 'stopped', at = ? WHERE psid = ?").bind(nowIso(), psid).run();
  }
  const c = await env.DB.prepare('SELECT name FROM contacts WHERE psid = ?').bind(psid).first();
  await logEvent(env, { kind: 'optin', userId: psid, userName: c?.name || '', text: stopped ? 'Tắt nhận tin' : 'Đăng ký nhận tin', status: 'ok' });
}

async function touchContact(env, psid, name, source) {
  const t = nowIso();
  await env.DB.prepare(`INSERT INTO contacts (psid, name, first_at, last_at, source) VALUES (?,?,?,?,?)
    ON CONFLICT(psid) DO UPDATE SET last_at = excluded.last_at, name = CASE WHEN excluded.name <> '' THEN excluded.name ELSE contacts.name END`)
    .bind(psid, name || '', t, t, source).run();
}

// Chuyền quyền nhắn tin cho hộp thư page (nơi Meta AI trả lời). Lỗi ở đây không làm hỏng việc đã gửi.
async function handOver(env, psid) {
  if (!env.HANDOVER_APP_ID) return;
  try { await graph(env, '/me/pass_thread_control', { recipient: { id: psid }, target_app_id: env.HANDOVER_APP_ID }); }
  catch (e) { console.warn('pass_thread_control', psid, e.message); }
}

function hasInbox(rule) {
  return !!(rule.gate_label || rule.message_text.trim() || rule.button_url || rule.file_key);
}

export function buildMessage(rule, name, origin) {
  const text = render(rule.message_text || 'Dạ {ten} ơi, em gửi mình thông tin ạ 👇', name).slice(0, 640);
  const buttons = [];
  if (rule.button_url) buttons.push({ type: 'web_url', url: rule.button_url, title: (rule.button_label || 'Mở link').slice(0, 20) });
  if (rule.button2_url) buttons.push(secondLink(rule));
  if (rule.file_key) {
    buttons.push({ type: 'web_url', url: `${origin}/f/${rule.file_key}/${encodeURIComponent(rule.file_name || 'tai-lieu.pdf')}`, title: (rule.file_label || 'Tải tài liệu').slice(0, 20) });
  }
  if (!buttons.length) return { text };
  return { attachment: { type: 'template', payload: { template_type: 'button', text, buttons } } };
}

const secondLink = (rule) => ({ type: 'web_url', url: rule.button2_url, title: (rule.button2_label || 'Mở link').slice(0, 20) });

export function buildGateMessage(rule, name) {
  const text = render(rule.message_text || 'Dạ {ten} ơi, quà của mình đây ạ. Bấm nút bên dưới để nhận nhé 👇', name).slice(0, 640);
  const buttons = [];
  if (rule.links_first) {
    if (rule.button_url) buttons.push({ type: 'web_url', url: rule.button_url, title: (rule.button_label || 'Mở link').slice(0, 20) });
    if (rule.button2_url) buttons.push(secondLink(rule));
  }
  buttons.push({ type: 'postback', title: rule.gate_label.slice(0, 20), payload: 'CB:GIFT:' + rule.id });
  return { attachment: { type: 'template', payload: { template_type: 'button', text, buttons } } };
}

export function buildGiftMessages(rule, name, origin) {
  const out = [];
  if (rule.links_first) return [{ text: render(rule.gift_text || 'Dạ em cảm ơn {ten} ạ!', name).slice(0, 640) }]; // link đã nằm ở tin đầu
  if (rule.file_key) {
    const fname = rule.file_name || 'tai-lieu.pdf';
    const type = /\.(png|jpe?g|gif|webp)$/i.test(fname) ? 'image' : 'file';
    out.push({ attachment: { type, payload: { url: `${origin}/f/${rule.file_key}/${encodeURIComponent(fname)}`, is_reusable: true } } });
  }
  const text = render(rule.gift_text || (rule.file_key ? 'Tài liệu của {ten} đây ạ 📄 Chúc {ten} học vui nhé!' : 'Dạ {ten} ơi, thông tin của mình đây ạ 👇'), name).slice(0, 640);
  if (rule.button_url) {
    const buttons = [{ type: 'web_url', url: rule.button_url, title: (rule.button_label || 'Mở link').slice(0, 20) }];
    if (rule.button2_url) buttons.push(secondLink(rule));
    out.push({ attachment: { type: 'template', payload: { template_type: 'button', text, buttons } } });
  } else {
    out.push({ text });
  }
  return out;
}

export function buildOptinMessage(rule, name) {
  return { attachment: { type: 'template', payload: {
    template_type: 'notification_messages',
    title: render(rule.optin_title, name).slice(0, 65),
    payload: 'CB:OPTIN:' + rule.id,
    notification_messages_timezone: 'Asia/Ho_Chi_Minh',
  } } };
}

async function graph(env, path, body, method = 'POST') {
  if (env.DRY_RUN === '1') {
    console.log('[DRY_RUN]', method, path, body ? JSON.stringify(body) : '');
    return { dry: true };
  }
  const r = await fetch(`https://graph.facebook.com/${env.GRAPH_VERSION || 'v26.0'}${path}`, {
    method,
    headers: { 'content-type': 'application/json', authorization: `Bearer ${env.PAGE_TOKEN}` },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok || data.error) throw new Error(data.error?.message || `HTTP ${r.status}`);
  return data;
}

async function logEvent(env, e) {
  try { await logToDb(env, e); }
  catch (err) {
    if (!isDbDown(err)) throw err;
    await saveEvent(env, '', { at: nowIso(), kind: e.kind, rule_id: e.rule?.id, rule_name: e.rule?.name, user_id: e.userId, user_name: e.userName, post_id: e.postId, ref_id: e.refId, text: (e.text || '').slice(0, 500), status: e.status, error: e.error });
  }
}

async function logToDb(env, e) {
  await env.DB.prepare(
    'INSERT INTO events (at, kind, rule_id, rule_name, user_id, user_name, post_id, ref_id, text, status, error) VALUES (?,?,?,?,?,?,?,?,?,?,?)'
  ).bind(nowIso(), e.kind, e.rule?.id ?? null, e.rule?.name ?? null, e.userId || '', e.userName || '', e.postId || '', e.refId || '',
    (e.text || '').slice(0, 500), e.status, e.error || '').run();
  if (Math.random() < 0.02) {
    await env.DB.batch([
      env.DB.prepare("DELETE FROM events WHERE at < strftime('%Y-%m-%dT%H:%M:%fZ','now','-120 days')"),
      env.DB.prepare("DELETE FROM processed WHERE at < strftime('%Y-%m-%dT%H:%M:%fZ','now','-30 days')"),
    ]);
  }
}

/* ───────────── File tặng khách ───────────── */

async function serveFile(p, env) {
  const key = p.split('/')[2] || '';
  if (!/^[a-f0-9]{32}$/.test(key)) return new Response('Not found', { status: 404 });
  const { value, metadata } = await env.FILES.getWithMetadata('f:' + key, 'stream');
  if (!value) return new Response('File không còn tồn tại', { status: 404 });
  const name = metadata?.name || 'tai-lieu.pdf';
  return new Response(value, {
    headers: {
      'content-type': metadata?.type || 'application/octet-stream',
      'content-disposition': `inline; filename*=UTF-8''${encodeURIComponent(name)}`,
      'cache-control': 'public, max-age=3600',
      'x-content-type-options': 'nosniff',
    },
  });
}

/* ───────────── API cho app quản lý ───────────── */

async function api(req, url, env) {
  const p = url.pathname;

  if (p === '/api/login' && req.method === 'POST') {
    const { password = '' } = await req.json().catch(() => ({}));
    if (!env.ADMIN_PASSWORD || !safeEqual(String(password), env.ADMIN_PASSWORD)) {
      await new Promise((r) => setTimeout(r, 800));
      return json({ error: 'Sai mật khẩu' }, 401);
    }
    const exp = Date.now() + 30 * 864e5;
    const token = `${exp}.${await hmacHex(env.ADMIN_PASSWORD + ':session', String(exp))}`;
    return json({ ok: true }, 200, { 'set-cookie': `cb_session=${token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${30 * 86400}` });
  }
  if (p === '/api/logout') {
    return json({ ok: true }, 200, { 'set-cookie': 'cb_session=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0' });
  }
  if (!(await authed(req, env))) return json({ error: 'Chưa đăng nhập' }, 401);

  if (p === '/api/state' && req.method === 'GET') {
    const [enabled, rules, events, stats] = await Promise.all([
      getSetting(env, 'enabled', '1'),
      env.DB.prepare('SELECT * FROM rules ORDER BY id').all(),
      env.DB.prepare('SELECT * FROM events ORDER BY id DESC LIMIT 80').all(),
      env.DB.prepare("SELECT kind, status, COUNT(*) AS c FROM events WHERE at >= strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '+7 hours', 'start of day', '-7 hours') GROUP BY kind, status").all(),
    ]);
    return json({ enabled: enabled === '1', dryRun: env.DRY_RUN === '1', pageId: env.PAGE_ID, rules: rules.results, events: events.results, stats: stats.results });
  }

  if (p === '/api/toggle' && req.method === 'POST') {
    const { enabled } = await req.json();
    await env.DB.prepare('INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value')
      .bind('enabled', enabled ? '1' : '0').run();
    return json({ ok: true });
  }

  if (p === '/api/rules' && req.method === 'POST') {
    const r = cleanRule(await req.json());
    if (r.error) return json({ error: r.error }, 400);
    const cols = ['name', 'keywords', 'match_any', 'post_id', 'comment_reply', 'message_text', 'button_label', 'button_url', 'file_key', 'file_name', 'file_label', 'once_per_user', 'active', 'gate_label', 'gift_text', 'optin_title', 'button2_label', 'button2_url', 'links_first'];
    const vals = cols.map((c) => r[c]);
    if (r.id) {
      await env.DB.prepare(`UPDATE rules SET ${cols.map((c) => `${c} = ?`).join(', ')} WHERE id = ?`).bind(...vals, r.id).run();
      return json({ ok: true, id: r.id });
    }
    const res = await env.DB.prepare(`INSERT INTO rules (${cols.join(', ')}) VALUES (${cols.map(() => '?').join(', ')})`).bind(...vals).run();
    return json({ ok: true, id: res.meta.last_row_id });
  }

  const del = p.match(/^\/api\/rules\/(\d+)$/);
  if (del && req.method === 'DELETE') {
    await env.DB.prepare('DELETE FROM rules WHERE id = ?').bind(Number(del[1])).run();
    return json({ ok: true });
  }

  if (p === '/api/upload' && req.method === 'POST') {
    const form = await req.formData();
    const file = form.get('file');
    if (!file || typeof file === 'string') return json({ error: 'Chưa chọn file' }, 400);
    if (file.size > MAX_FILE) return json({ error: 'File tối đa 20MB' }, 400);
    const key = crypto.randomUUID().replace(/-/g, '');
    await env.FILES.put('f:' + key, await file.arrayBuffer(), { metadata: { name: file.name, type: file.type || 'application/octet-stream', size: file.size } });
    return json({ ok: true, key, name: file.name, url: `${url.origin}/f/${key}/${encodeURIComponent(file.name)}` });
  }

  if (p === '/api/posts' && req.method === 'GET') {
    if (env.DRY_RUN === '1' || !env.PAGE_TOKEN) return json({ posts: [], note: 'Đang chạy thử nên chưa tải danh sách bài.' });
    try {
      const d = await graph(env, `/${env.PAGE_ID}/posts?fields=id,message,created_time,permalink_url&limit=20`, null, 'GET');
      return json({ posts: d.data || [] });
    } catch (e) {
      return json({ posts: [], note: e.message });
    }
  }

  if (p === '/api/preview' && req.method === 'POST') {
    const { text = '', post_id = '', kind = 'comment', name = '' } = await req.json();
    const rules = (await env.DB.prepare('SELECT * FROM rules WHERE active = 1 ORDER BY id').all()).results;
    const rule = pickRule(rules, text, post_id, kind);
    if (!rule) return json({ rule: null });
    const n = displayName(name);
    return json({
      rule: { id: rule.id, name: rule.name },
      comment_reply: kind === 'comment' && rule.comment_reply ? render(rule.comment_reply, n) : '',
      message: !hasInbox(rule) ? null : rule.gate_label ? buildGateMessage(rule, n) : buildMessage(rule, n, url.origin),
      gift: rule.gate_label ? buildGiftMessages(rule, n, url.origin) : [],
      optin: rule.gate_label && rule.optin_title ? buildOptinMessage(rule, n) : null,
    });
  }

  // Khách có tương tác sau tin mời nhận quà nhưng nhật ký không ghi lượt trao quà nào. Đọc hội thoại thật để biết đã bấm / đã nhận chưa.
  if (p === '/api/missed' && req.method === 'GET') {
    const rows = await missedRows(env);
    const list = [];
    for (const r of rows.slice(0, 35)) {
      const row = { psid: r.psid, name: r.name, rule_id: r.rule_id, rule_name: r.rule_name, at: r.last_at, tapped: false, got: false, open: false, last: [], error: '' };
      try {
        const d = await graph(env, `/${env.PAGE_ID}/conversations?platform=messenger&user_id=${r.psid}&fields=messages.limit(25){message,from,created_time,attachments}`, null, 'GET');
        const msgs = d.data?.[0]?.messages?.data || [];
        const link = r.button_url.replace(/^https?:\/\//, '').replace(/\/+$/, '');
        const mine = (m) => m.from?.id === env.PAGE_ID;
        const since = Date.parse(r.comment_at) - 60e3;
        const recent = msgs.filter((m) => Date.parse(m.created_time) > since);
        row.tapped = recent.some((m) => !mine(m) && norm(m.message) === norm(r.gate_label.slice(0, 20)));
        row.got = recent.some((m) => mine(m) && link && JSON.stringify(m).replace(/\\\//g, '/').includes(link));
        row.open = msgs.some((m) => !mine(m) && Date.now() - Date.parse(m.created_time) < 23.5 * 36e5);
        row.last = recent.slice(0, 6).reverse().map((m) => ({ page: mine(m), text: (m.message || '[tin có nút/tệp]').slice(0, 200) }));
        if (!msgs.length) row.error = 'Không đọc được hội thoại';
      } catch (e) { row.error = e.message; }
      list.push(row);
    }
    return json({ list, total: rows.length });
  }

  if (p === '/api/resend' && req.method === 'POST') {
    const { psid = '', rule_id } = await req.json();
    const r = (await missedRows(env, String(psid))).find((x) => x.psid === String(psid) && x.rule_id === Number(rule_id));
    if (!r) return json({ error: 'Khách này đã nhận quà hoặc không còn trong danh sách' }, 400);
    const rule = await env.DB.prepare('SELECT * FROM rules WHERE id = ?').bind(r.rule_id).first();
    const base = { kind: 'gift', rule, userId: r.psid, userName: r.name, text: 'Gửi lại quà' };
    try {
      await deliverGift(env, r.psid, { ...rule, gift_text: RESEND_TEXT, optin_title: '' }, displayName(r.name), url.origin);
      await logEvent(env, { ...base, status: env.DRY_RUN === '1' ? 'dry' : 'ok' });
      return json({ ok: true });
    } catch (e) {
      await logEvent(env, { ...base, status: 'error', error: 'Gửi lại quà: ' + e.message });
      return json({ error: e.message }, 502);
    }
  }

  // Gửi bù cho thời gian bot dừng. Đọc thẳng từ Facebook, không cần D1.
  if (p === '/api/recover/taps' && req.method === 'GET') {
    const { rules } = await loadSnapshot(env);
    const gates = rules.filter((r) => r.gate_label && !r.links_first);
    const after = url.searchParams.get('after');
    const d = await graph(env, `/${env.PAGE_ID}/conversations?platform=messenger&limit=25&fields=updated_time,participants,messages.limit(12){message,from,created_time,attachments}${after ? '&after=' + encodeURIComponent(after) : ''}`, null, 'GET');
    const out = [];
    for (const c of d.data || []) {
      const msgs = c.messages?.data || [];
      const u = (c.participants?.data || []).find((x) => x.id !== env.PAGE_ID);
      const i = msgs.findIndex((m) => m.from?.id !== env.PAGE_ID && gates.some((r) => norm(r.gate_label.slice(0, 20)) === norm(m.message)));
      if (!u || i < 0) continue;
      const later = JSON.stringify(msgs.slice(0, i)).replace(/\\\//g, '/');
      const rule = ruleFromMessages(msgs.slice(i + 1).filter((m) => m.from?.id === env.PAGE_ID), gates);
      out.push({ psid: u.id, name: u.name, tapped_at: msgs[i].created_time, rule_id: rule?.id || null, rule_name: rule?.name || '', got: /quatang\.trananhson\.com|ebook\.trananhson\.com/.test(later),
        after: msgs.slice(0, i).reverse().map((m) => (m.from?.id === env.PAGE_ID ? 'Page: ' : 'Khách: ') + (m.message || '[nút/tệp] ' + JSON.stringify(m.attachments || '').slice(0, 160)).slice(0, 180)) });
    }
    return json({ taps: out, oldest: d.data?.at(-1)?.updated_time || '', next: d.paging?.next ? d.paging.cursors.after : '' });
  }
  if (p === '/api/recover/tap' && req.method === 'POST') {
    const b = await req.json();
    const rule = (await loadSnapshot(env)).rules.find((r) => r.id === Number(b.rule_id));
    if (!rule || !b.psid) return json({ error: 'Thiếu khách hoặc kịch bản' }, 400);
    return json({ result: await backupGift(env, String(b.psid), { ...rule, gift_text: RESEND_TEXT }, b.name || '', 'recover', 'Gửi bù quà', url.origin) });
  }
  if (p === '/api/recover/comments' && req.method === 'GET') {
    const post = (url.searchParams.get('post') || '').replace(/[^\d_]/g, '');
    const d = await graph(env, `/${post}/comments?filter=stream&order=reverse_chronological&limit=50&fields=id,from,message,created_time,comments.limit(5){from,message}`, null, 'GET');
    return json({ comments: (d.data || []).map((c) => ({ comment_id: c.id, post_id: post, from: c.from, message: c.message || '', created_time: c.created_time,
      mine: c.from?.id === env.PAGE_ID, replied: (c.comments?.data || []).some((x) => x.from?.id === env.PAGE_ID && /trananhson\.com/.test(x.message || '')) })) });
  }
  // Trả lời công khai kèm link, cho comment mà Facebook không cho nhắn inbox nữa. Mỗi comment chỉ một lần.
  if (p === '/api/recover/reply' && req.method === 'POST') {
    const b = await req.json();
    const id = String(b.comment_id || ''), text = String(b.text || '').trim();
    if (!/^[\d_]+$/.test(id) || !text) return json({ error: 'Thiếu comment hoặc nội dung' }, 400);
    const key = 'replied:' + id;
    if (await seen(env, key)) return json({ result: 'đã trả lời' });
    await graph(env, `/${id}/comments`, { message: render(text, '') });
    await saveEvent(env, key, { at: nowIso() });
    return json({ result: 'ok' });
  }
  if (p === '/api/recover/comment' && req.method === 'POST') {
    const v = await req.json();
    return json({ result: await backupComment({ ...v, recover: true }, (await loadSnapshot(env)).rules.filter((r) => r.active), env, url.origin) });
  }

  if (p === '/api/audience' && req.method === 'GET') {
    const [h24, subs, total, hist] = await Promise.all([
      env.DB.prepare(`SELECT COUNT(*) AS c FROM contacts WHERE last_at > ${SINCE_24H}`).first(),
      env.DB.prepare(`SELECT COUNT(*) AS c FROM subscribers WHERE status = 'active' AND (expires_at = '' OR expires_at > ${NOW_ISO})`).first(),
      env.DB.prepare('SELECT COUNT(*) AS c FROM contacts').first(),
      env.DB.prepare('SELECT * FROM broadcasts ORDER BY id DESC LIMIT 20').all(),
    ]);
    return json({ h24: h24.c, subscribers: subs.c, contacts: total.c, history: hist.results });
  }

  if (p === '/api/broadcast' && req.method === 'POST') {
    const b = await req.json();
    const text = String(b.text || '').trim().slice(0, 640);
    const button_url = String(b.button_url || '').trim().slice(0, 1000);
    const button_label = String(b.button_label || '').trim().slice(0, 20) || (button_url ? 'Mở link' : '');
    if (!text) return json({ error: 'Cần nội dung tin nhắn' }, 400);
    if (button_url && !/^https:\/\//i.test(button_url)) return json({ error: 'Link phải bắt đầu bằng https://' }, 400);
    if (!['h24', 'subscribers'].includes(b.audience)) return json({ error: 'Chọn nhóm người nhận' }, 400);
    const res = await env.DB.prepare('INSERT INTO broadcasts (at, audience, text, button_label, button_url) VALUES (?,?,?,?,?)')
      .bind(nowIso(), b.audience, text, button_label, button_url).run();
    const bid = res.meta.last_row_id;
    if (b.audience === 'h24') {
      await env.DB.prepare(`INSERT INTO broadcast_queue (bid, psid, name) SELECT ?, psid, name FROM contacts WHERE last_at > ${SINCE_24H}`).bind(bid).run();
    } else {
      await env.DB.prepare(`INSERT INTO broadcast_queue (bid, psid, name, token)
        SELECT ?, s.psid, COALESCE(c.name, ''), s.token FROM subscribers s LEFT JOIN contacts c ON c.psid = s.psid
        WHERE s.status = 'active' AND (s.expires_at = '' OR s.expires_at > ${NOW_ISO})`).bind(bid).run();
    }
    const total = (await env.DB.prepare('SELECT COUNT(*) AS c FROM broadcast_queue WHERE bid = ?').bind(bid).first()).c;
    await env.DB.prepare('UPDATE broadcasts SET total = ? WHERE id = ?').bind(total, bid).run();
    return json({ id: bid, total });
  }

  // Gửi từng đợt nhỏ (Cloudflare miễn phí giới hạn số lần gọi ra ngoài mỗi lượt), app tự gọi lặp đến khi xong.
  if (p === '/api/broadcast/step' && req.method === 'POST') {
    const { id } = await req.json();
    const bc = await env.DB.prepare('SELECT * FROM broadcasts WHERE id = ?').bind(Number(id)).first();
    if (!bc) return json({ error: 'Không tìm thấy đợt gửi' }, 404);
    const batch = (await env.DB.prepare("SELECT * FROM broadcast_queue WHERE bid = ? AND status = 'pending' LIMIT 12").bind(bc.id).all()).results;
    for (const q of batch) {
      const n = displayName(q.name);
      const text = render(bc.text, n).slice(0, 640);
      const message = bc.button_url
        ? { attachment: { type: 'template', payload: { template_type: 'button', text, buttons: [{ type: 'web_url', url: bc.button_url, title: bc.button_label }] } } }
        : { text };
      const body = q.token ? { recipient: { notification_messages_token: q.token }, message } : { recipient: { id: q.psid }, messaging_type: 'RESPONSE', message };
      let status = 'ok', error = '';
      try {
        try { await graph(env, `/${env.PAGE_ID}/messages`, body); }
        catch (e) {
          if (!/thread|#10\b/i.test(e.message)) throw e;
          await graph(env, '/me/take_thread_control', { recipient: { id: q.psid }, metadata: 'cookie-bot' }).catch(() => {});
          await graph(env, `/${env.PAGE_ID}/messages`, body);
          await handOver(env, q.psid);
        }
      } catch (e) { status = 'error'; error = e.message.slice(0, 300); }
      await env.DB.prepare('UPDATE broadcast_queue SET status = ?, error = ? WHERE bid = ? AND psid = ?').bind(status, error, bc.id, q.psid).run();
    }
    const agg = await env.DB.prepare("SELECT SUM(status = 'ok') AS ok, SUM(status = 'error') AS err, SUM(status = 'pending') AS pend FROM broadcast_queue WHERE bid = ?").bind(bc.id).first();
    await env.DB.prepare('UPDATE broadcasts SET sent = ?, failed = ? WHERE id = ?').bind(agg.ok || 0, agg.err || 0, bc.id).run();
    const lastErr = (await env.DB.prepare("SELECT error FROM broadcast_queue WHERE bid = ? AND status = 'error' LIMIT 1").bind(bc.id).first())?.error || '';
    return json({ total: bc.total, sent: agg.ok || 0, failed: agg.err || 0, pending: agg.pend || 0, lastError: lastErr });
  }

  return json({ error: 'Not found' }, 404);
}

function cleanRule(b) {
  const s = (v, max) => String(v ?? '').trim().slice(0, max);
  const r = {
    id: b.id ? Number(b.id) : null,
    name: s(b.name, 80),
    keywords: s(b.keywords, 500),
    match_any: b.match_any ? 1 : 0,
    post_id: s(b.post_id, 80).replace(/[^\d_]/g, ''),
    comment_reply: s(b.comment_reply, 2000),
    message_text: s(b.message_text, 640),
    button_label: s(b.button_label, 20),
    button_url: s(b.button_url, 1000),
    file_key: s(b.file_key, 32),
    file_name: s(b.file_name, 200),
    file_label: s(b.file_label, 20),
    once_per_user: b.once_per_user ? 1 : 0,
    active: b.active ? 1 : 0,
    gate_label: s(b.gate_label, 20),
    gift_text: s(b.gift_text, 640),
    optin_title: s(b.optin_title, 65),
    button2_label: s(b.button2_label, 20),
    button2_url: s(b.button2_url, 1000),
    links_first: b.links_first && b.gate_label ? 1 : 0,
  };
  if (!r.name) return { error: 'Cần đặt tên kịch bản' };
  if (!r.match_any && !r.keywords) return { error: 'Cần ít nhất một từ khoá (hoặc chọn "mọi comment")' };
  if (r.button_url && !/^https:\/\//i.test(r.button_url)) return { error: 'Link nút phải bắt đầu bằng https://' };
  if (r.button2_url && !/^https:\/\//i.test(r.button2_url)) return { error: 'Link nút thứ hai phải bắt đầu bằng https://' };
  if (r.button2_url && !r.button_url) return { error: 'Hãy điền nút link thứ nhất trước' };
  if (r.links_first && !r.button_url) return { error: 'Gửi link ngay ở tin đầu thì cần có nút link' };
  if (r.links_first && r.file_key) return { error: 'File chỉ gửi được sau khi khách bấm nút, hãy bỏ chọn "Gửi link ngay ở tin đầu"' };
  if (r.button_url && !r.button_label) r.button_label = 'Mở link';
  if (r.file_key && !/^[a-f0-9]{32}$/.test(r.file_key)) return { error: 'File không hợp lệ' };
  if (r.optin_title && !r.gate_label) return { error: 'Lời mời nhận tin chỉ gửi được sau khi khách bấm nút nhận quà. Hãy đặt chữ cho nút nhận quà.' };
  if (r.gate_label && !r.file_key && !r.button_url && !r.gift_text) return { error: 'Nút nhận quà cần có quà: file, link hoặc lời nhắn sau khi bấm.' };
  if (!r.comment_reply && !r.message_text && !r.button_url && !r.file_key) return { error: 'Cần ít nhất một nội dung trả lời' };
  return r;
}

/* ───────────── Tiện ích ───────────── */

const NOW_ISO = "strftime('%Y-%m-%dT%H:%M:%fZ','now')";
// Chừa 30 phút an toàn: chỉ gửi cho khách tương tác trong 23,5 giờ qua.
const SINCE_24H = "strftime('%Y-%m-%dT%H:%M:%fZ','now','-1410 minutes')";

const RESEND_TEXT = 'Dạ {ten} ơi, em gửi lại {ten} link quà tặng đây ạ. {ten} bấm nút bên dưới để tải về nhé 👇';

// Đi theo chỉ mục idx_events_user: bản đầu quét cả bảng cho từng khách, một lần gọi tốn gần 1 triệu lượt đọc và làm hết hạn mức D1.
async function missedRows(env, psid = '') {
  return (await env.DB.prepare(`SELECT c.psid, c.name, c.last_at, e.rule_id, e.at AS comment_at, r.name AS rule_name, r.gate_label, r.button_url
    FROM contacts c JOIN events e ON e.id = (SELECT MAX(x.id) FROM events x INDEXED BY idx_events_user
      WHERE x.kind = 'comment' AND x.rule_id IN (SELECT id FROM rules WHERE gate_label <> '' AND links_first = 0) AND x.user_id = c.psid AND x.status IN ('ok','dry'))
    JOIN rules r ON r.id = e.rule_id
    WHERE c.last_at > ${SINCE_24H} AND c.last_at > e.at AND (?1 = '' OR c.psid = ?1)
      AND NOT EXISTS (SELECT 1 FROM events g WHERE g.kind = 'gift' AND g.status IN ('ok','dry') AND g.user_id = c.psid AND g.rule_id = e.rule_id AND g.id > e.id)
    ORDER BY c.last_at DESC`).bind(psid).all()).results;
}

async function authed(req, env) {
  if (!env.ADMIN_PASSWORD) return false;
  const m = (req.headers.get('cookie') || '').match(/(?:^|;\s*)cb_session=([^;]+)/);
  if (!m) return false;
  const [exp, sig] = m[1].split('.');
  if (!exp || !sig || Number(exp) < Date.now()) return false;
  return safeEqual(sig, await hmacHex(env.ADMIN_PASSWORD + ':session', exp));
}

async function getSetting(env, key, dflt) {
  const r = await env.DB.prepare('SELECT value FROM settings WHERE key = ?').bind(key).first();
  return r ? r.value : dflt;
}

async function hmacHex(key, msg) {
  const k = await crypto.subtle.importKey('raw', enc.encode(key), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const sig = await crypto.subtle.sign('HMAC', k, enc.encode(msg));
  return [...new Uint8Array(sig)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

function safeEqual(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

const nowIso = () => new Date().toISOString();
const json = (d, status = 200, headers = {}) => new Response(JSON.stringify(d), { status, headers: { 'content-type': 'application/json; charset=utf-8', ...headers } });
const page = (h) => new Response(h, { headers: { 'content-type': 'text/html; charset=utf-8', 'x-frame-options': 'DENY' } });
