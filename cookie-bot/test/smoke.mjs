// Kiểm tra nhanh: phần logic + gọi thử server local (npm run dev phải đang chạy).
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import { norm, pickRule, render, displayName, samePost } from '../src/logic.js';

const BASE = process.env.BASE || 'http://localhost:8787';
const APP_SECRET = 'app-secret-thu';
const PASSWORD = 'mat-khau-thu';
let passed = 0;
const ok = (name) => { passed++; console.log('  ✓', name); };

console.log('Logic');
assert.equal(norm('Tham Gia ạ!!'), 'tham gia a'); ok('bỏ dấu, viết thường');
assert.equal(norm('Đăng ký'), 'dang ky'); ok('đ → d');
assert.ok(samePost('100000000000000_123', '123')); ok('so khớp ID bài');

const R = (o) => ({ id: 1, active: 1, match_any: 0, post_id: '', keywords: '', comment_reply: 'x', message_text: '', button_url: '', file_key: '', ...o });
const rules = [
  R({ id: 1, name: 'dk', keywords: 'tham gia, đăng ký, tg' }),
  R({ id: 2, name: 'tl', keywords: 'tài liệu' }),
  R({ id: 3, name: 'bai-rieng', keywords: 'tham gia', post_id: '999' }),
  R({ id: 4, name: 'moi-comment', match_any: 1, post_id: '777' }),
];
assert.equal(pickRule(rules, 'Em xin THAM GIA ạ', 'p_1').id, 1); ok('khớp "tham gia" không phân biệt hoa thường');
assert.equal(pickRule(rules, 'thamgia', 'p_1').id, 1); ok('khớp khi viết liền');
assert.equal(pickRule(rules, 'dang ky', 'p_1').id, 1); ok('khớp khi gõ không dấu');
assert.equal(pickRule(rules, 'tg', 'p_1').id, 1); ok('từ khoá ngắn đứng riêng');
assert.equal(pickRule(rules, 'tgian nào', 'p_1'), null); ok('từ khoá ngắn không khớp lẫn trong từ khác');
assert.equal(pickRule(rules, 'cho xin tài liệu', 'p_1').id, 2); ok('khớp "tài liệu"');
assert.equal(pickRule(rules, 'tham gia', 'pg_999').id, 3); ok('kịch bản riêng của bài được ưu tiên');
assert.equal(pickRule(rules, 'hay quá', 'pg_777').id, 4); ok('"mọi comment" chỉ chạy ở đúng bài');
assert.equal(pickRule(rules, 'tham gia', 'pg_777').id, 4); ok('bài cài riêng thắng từ khoá chung');
const all = [...rules, R({ id: 5, name: 'chung', match_any: 1 })];
assert.equal(pickRule(all, 'hay quá', 'pg_1').id, 5); ok('bài chưa cài gì → kịch bản chung');
assert.equal(pickRule(all, 'hay quá', 'pg_777').id, 4); assert.equal(pickRule(all, 'tham gia', 'pg_1').id, 1); ok('kịch bản chung xếp cuối cùng');
assert.equal(pickRule(rules, 'hay quá', 'pg_1'), null); ok('comment thường thì im lặng');
assert.equal(pickRule(rules, 'hay quá', '', 'message'), null); ok('inbox không dùng "mọi comment"');

assert.deepEqual(displayName('Trần Anh Sơn'), { ten: 'Sơn', ho_ten: 'Trần Anh Sơn' }); ok('tên Việt: Trần Anh Sơn → Sơn');
assert.equal(displayName('Hoa Nguyễn').ten, 'Hoa'); ok('tên đảo: Hoa Nguyễn → Hoa');
assert.equal(displayName('').ten, 'anh/chị'); ok('không có tên → anh/chị');
assert.equal(displayName('John Smith').ten, 'John Smith'); ok('tên nước ngoài → gọi đủ');
const seen = new Set();
for (let i = 0; i < 40; i++) seen.add(render('Dạ {ten} ơi [a|b|c]', displayName('Lê Thị Mai')));
assert.ok([...seen].every((s) => s.startsWith('Dạ Mai ơi ')) && seen.size > 1); ok('xoay câu [a|b|c] + thay {ten}');

console.log('\nServer local (' + BASE + ')');
const sign = (body) => 'sha256=' + crypto.createHmac('sha256', APP_SECRET).update(body).digest('hex');
async function hook(payload, sig) {
  const body = JSON.stringify(payload);
  return fetch(BASE + '/webhook', { method: 'POST', headers: { 'content-type': 'application/json', 'x-hub-signature-256': sig ?? sign(body) }, body });
}

let r = await fetch(BASE + '/webhook?hub.mode=subscribe&hub.verify_token=verify-thu&hub.challenge=42');
assert.equal(await r.text(), '42'); ok('Facebook xác minh webhook');
r = await fetch(BASE + '/webhook?hub.mode=subscribe&hub.verify_token=sai&hub.challenge=42');
assert.equal(r.status, 403); ok('sai verify token bị chặn');
r = await hook({ object: 'page', entry: [] }, 'sha256=deadbeef');
assert.equal(r.status, 403); ok('chữ ký giả bị chặn');

r = await fetch(BASE + '/api/state');
assert.equal(r.status, 401); ok('chưa đăng nhập thì không xem được app');
r = await fetch(BASE + '/api/login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ password: PASSWORD }) });
assert.equal(r.status, 200);
const cookie = r.headers.get('set-cookie').split(';')[0];
ok('đăng nhập');
const authed = (path, init = {}) => fetch(BASE + path, { ...init, headers: { ...(init.headers || {}), cookie } });

const run = Date.now();
const comment = (id, msg, from) => ({ object: 'page', entry: [{ id: '100000000000000', time: run, changes: [{ field: 'feed', value: {
  item: 'comment', verb: 'add', comment_id: `post_${run}_${id}`, post_id: `100000000000000_${run}`, parent_id: `100000000000000_${run}`,
  message: msg, from, created_time: Math.floor(run / 1000) } }] }] });

const khach = { id: 'u' + run, name: 'Nguyễn Thị Hoa' };
assert.equal((await hook(comment(1, 'Tham gia ạ', khach))).status, 200);
await hook(comment(1, 'Tham gia ạ', khach)); // Facebook gửi lặp cùng sự kiện
await hook(comment(2, 'tham gia nữa', khach)); // cùng khách comment lần 2
await hook(comment(3, 'Bài hay quá', { id: 'v' + run, name: 'Lê Văn Nam' })); // không khớp
await hook(comment(4, 'tham gia', { id: '100000000000000', name: 'Trần Anh Sơn' })); // chính page
await new Promise((res) => setTimeout(res, 1500));

const st = await (await authed('/api/state')).json();
const mine = st.events.filter((e) => e.ref_id.includes(`_${run}_`));
const byRef = (n) => mine.filter((e) => e.ref_id.endsWith(`_${run}_${n}`));
assert.equal(byRef(1).length, 1); assert.equal(byRef(1)[0].status, 'dry'); ok('comment "Tham gia" → trả lời (chạy thử), không trùng khi Facebook gửi lặp');
assert.equal(byRef(2)[0]?.status, 'skipped'); ok('cùng khách comment lần 2 trên cùng bài → bỏ qua');
assert.equal(byRef(3).length, 0); ok('comment không có từ khoá → im lặng');
assert.equal(byRef(4).length, 0); ok('comment của chính page → không tự trả lời mình');

const pv = await (await authed('/api/preview', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ text: 'tham gia', name: 'Nguyễn Thị Hoa' }) })).json();
assert.ok(pv.comment_reply.startsWith('Dạ Hoa ơi'));
assert.equal(pv.message.attachment.payload.buttons[0].url, 'https://dangky.trananhson.com'); ok('xem trước: "Dạ Hoa ơi…" + nút Đăng ký ngay');

const fd = new FormData();
fd.append('file', new Blob(['%PDF-1.4 test'], { type: 'application/pdf' }), 'Tài liệu thử.pdf');
const up = await (await authed('/api/upload', { method: 'POST', body: fd })).json();
assert.match(up.key, /^[a-f0-9]{32}$/);
r = await fetch(BASE + `/f/${up.key}/x.pdf`);
assert.equal(r.headers.get('content-type'), 'application/pdf'); assert.equal(await r.text(), '%PDF-1.4 test'); ok('tải file PDF lên và khách mở được link');

r = await authed('/api/rules', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name: 'x', keywords: '', match_any: false, comment_reply: 'a' }) });
assert.equal(r.status, 400); ok('lưu kịch bản thiếu từ khoá bị từ chối');

// ── Bấm nút nhận quà + đăng ký nhận tin + gửi hàng loạt ──
const jpost = (path, body) => authed(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
r = await jpost('/api/rules', { name: 'x', keywords: 'abc', comment_reply: 'a', optin_title: 'Nhận tin?' });
assert.equal(r.status, 400); ok('mời nhận tin mà không có nút nhận quà bị từ chối');
const kw = 'quatang' + run;
const saved = await (await jpost('/api/rules', { name: 'Quà thử ' + run, keywords: kw, comment_reply: 'Dạ {ten} ơi, check inbox nhé', message_text: 'Dạ {ten} ơi, bấm nút nhận quà nhé 👇',
  file_key: up.key, file_name: 'Tài liệu thử.pdf', gate_label: '📥 Nhận tài liệu', gift_text: 'Tài liệu của {ten} đây ạ', optin_title: 'Nhận tài liệu mới mỗi tuần nhé {ten}?', active: true, once_per_user: true })).json();
assert.ok(saved.id); ok('lưu kịch bản có nút nhận quà');

const pv2 = await (await jpost('/api/preview', { text: kw, name: 'Trần Văn Bình' })).json();
const btn = pv2.message.attachment.payload.buttons[0];
assert.equal(btn.type, 'postback'); assert.equal(btn.payload, 'CB:GIFT:' + saved.id); ok('tin đầu tiên chỉ có nút nhận quà (postback)');
assert.equal(pv2.gift[0].attachment.type, 'file'); assert.equal(pv2.gift[1].text, 'Tài liệu của Bình đây ạ'); ok('sau khi bấm: gửi file thật + lời nhắn');
assert.equal(pv2.optin.attachment.payload.template_type, 'notification_messages');
assert.equal(pv2.optin.attachment.payload.title, 'Nhận tài liệu mới mỗi tuần nhé Bình?'); ok('lời mời nhận tin hằng tuần có tên khách');

const psid = 'ps' + run;
const msgEvent = (m) => ({ object: 'page', entry: [{ id: '100000000000000', time: run, messaging: [{ sender: { id: psid }, recipient: { id: '100000000000000' }, timestamp: Date.now(), ...m }] }] });
assert.equal((await hook(msgEvent({ postback: { mid: 'pb' + run, title: '📥 Nhận tài liệu', payload: 'CB:GIFT:' + saved.id } }))).status, 200);
await hook(msgEvent({ postback: { mid: 'pb' + run, title: '📥 Nhận tài liệu', payload: 'CB:GIFT:' + saved.id } })); // gửi lặp
await hook(msgEvent({ optin: { type: 'notification_messages', payload: 'CB:OPTIN:' + saved.id, notification_messages_token: 'tok' + run, token_expiry_timestamp: Date.now() + 180 * 864e5, notification_messages_status: 'RESUME_NOTIFICATIONS' } }));
await new Promise((res) => setTimeout(res, 1500));
const st2 = await (await authed('/api/state')).json();
const gifts = st2.events.filter((e) => e.kind === 'gift' && e.user_id === psid);
assert.equal(gifts.length, 1); assert.equal(gifts[0].status, 'dry'); ok('khách bấm nút → trao quà đúng 1 lần');
assert.ok(st2.events.some((e) => e.kind === 'optin' && e.user_id === psid && e.status === 'ok')); ok('khách bấm nhận tin → vào danh sách đăng ký');

const aud = await (await authed('/api/audience')).json();
assert.ok(aud.h24 >= 1 && aud.subscribers >= 1); ok('đếm được khách trong 24 giờ và khách đã đăng ký');
r = await jpost('/api/broadcast', { audience: 'all', text: 'x' });
assert.equal(r.status, 400); ok('không cho gửi ngoài 2 nhóm hợp lệ');
const bc = await (await jpost('/api/broadcast', { audience: 'subscribers', text: 'Dạ {ten} ơi, lịch tuần này', button_label: 'Xem lịch', button_url: 'https://dangky.trananhson.com' })).json();
let step = { pending: 1 };
while (step.pending > 0) step = await (await jpost('/api/broadcast/step', { id: bc.id })).json();
assert.equal(step.sent, bc.total); assert.equal(step.failed, 0); ok(`gửi hàng loạt theo từng đợt (${bc.total} người, chạy thử)`);
// ── Khách nhắn câu khác trước, rồi bấm nút khi Meta AI đang giữ cuộc chat (standby, không có payload) ──
const p2 = 'sb' + run;
const ev2 = (box, m) => ({ object: 'page', entry: [{ id: '100000000000000', time: run, [box]: [{ sender: { id: p2 }, recipient: { id: '100000000000000' }, timestamp: Date.now(), ...m }] }] });
const settle = () => new Promise((res) => setTimeout(res, 1200));
await hook(comment(9, kw, { id: p2, name: 'Thảo Anh Land' })); await settle();
await hook(ev2('messaging', { message: { mid: 'tx' + run, text: 'Ok tks b' } })); await settle();
const missed = await (await authed('/api/missed')).json();
assert.ok(missed.list.some((x) => x.psid === p2)); ok('khách tương tác mà chưa nhận quà hiện trong danh sách sót');
await hook(ev2('standby', { postback: { mid: 'px' + run, title: 'Nút của app khác' } }));
await hook(ev2('standby', { postback: { mid: 'pc' + run, title: '📥 Nhận tài liệu' } }));
await hook(ev2('messaging', { postback: { mid: 'pc' + run, title: '📥 Nhận tài liệu', payload: 'CB:GIFT:' + saved.id } })); await settle();
const g2 = (await (await authed('/api/state')).json()).events.filter((e) => e.kind === 'gift' && e.user_id === p2);
assert.equal(g2.length, 1); assert.equal(g2[0].rule_id, saved.id); assert.equal(g2[0].status, 'dry'); ok('bấm nút qua standby, thiếu payload → vẫn trao đúng quà, đúng 1 lần');
r = await jpost('/api/resend', { psid: p2, rule_id: saved.id });
assert.equal(r.status, 400); ok('khách đã nhận quà thì không gửi lại lần nữa');
assert.ok(!('notification_messages_frequency' in pv2.optin.attachment.payload)); ok('lời mời nhận tin không còn trường Meta đã bỏ');
await authed('/api/rules/' + saved.id, { method: 'DELETE' });

// ── Kịch bản chung: tin đầu có 2 link + nút mời nhận tin ──
const kw3 = 'chung' + run, p3 = 'lf' + run;
const lf = await (await jpost('/api/rules', { name: 'Chung thử', keywords: kw3, comment_reply: 'a', message_text: 'Chào {ten}', button_label: 'Nhận vé', button_url: 'https://dangky.trananhson.com',
  button2_label: 'Vào nhóm Zalo', button2_url: 'https://zalo.me/g/abc', gate_label: 'Nhận thêm ưu đãi', gift_text: 'Cảm ơn {ten}', optin_title: 'Ưu đãi mới', links_first: true, active: true, once_per_user: true })).json();
const pv3 = await (await jpost('/api/preview', { text: kw3, name: 'Hoa Nguyễn' })).json();
assert.deepEqual(pv3.message.attachment.payload.buttons.map((b) => b.type), ['web_url', 'web_url', 'postback']);
assert.deepEqual(pv3.gift, [{ text: 'Cảm ơn Hoa' }]); assert.ok(pv3.optin); ok('tin đầu có 2 nút link + nút nhận ưu đãi, bấm xong mới mời nhận tin');
const ev3 = (box, m) => ({ object: 'page', entry: [{ id: '100000000000000', time: run, [box]: [{ sender: { id: p3 }, recipient: { id: '100000000000000' }, timestamp: Date.now(), ...m }] }] });
await hook(comment(11, kw3, { id: p3, name: 'Hoa Nguyễn' })); await settle();
await hook(ev3('messaging', { message: { mid: 'lt' + run, text: 'cho hỏi giá' } })); await settle();
assert.ok(!(await (await authed('/api/missed')).json()).list.some((x) => x.psid === p3)); ok('kịch bản gửi link ngay không bị tính là khách sót');
await hook(ev3('standby', { postback: { mid: 'lp' + run, title: 'Nhận thêm ưu đãi' } })); await settle();
assert.equal((await (await authed('/api/state')).json()).events.filter((e) => e.kind === 'gift' && e.user_id === p3 && e.status === 'dry').length, 1); ok('bấm nhận ưu đãi khi Meta AI đang giữ chat vẫn được');
await authed('/api/rules/' + lf.id, { method: 'DELETE' });

console.log(`\n${passed} kiểm tra đều đạt ✅`);
