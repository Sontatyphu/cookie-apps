// Phần "bộ não" thuần: dò từ khoá, chọn kịch bản, thay tên, xoay câu. Không gọi mạng, dễ test.

export function norm(s) {
  return String(s || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/đ/g, 'd')
    .replace(/[^\p{L}\p{N}\s]/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export const splitKw = (s) => String(s || '').split(/[,\n;]/).map((k) => k.trim()).filter(Boolean);

// "123_456" và "456" là cùng một bài (webhook gửi dạng PAGEID_POSTID).
export function samePost(a, b) {
  if (!a || !b) return false;
  const tail = (x) => String(x).split('_').pop();
  return a === b || tail(a) === tail(b);
}

function kwMatch(rule, text) {
  const t = ' ' + norm(text) + ' ';
  const tc = t.replace(/\s+/g, '');
  return splitKw(rule.keywords).some((k) => {
    const nk = norm(k);
    if (!nk) return false;
    // từ khoá ngắn (vd "tg") phải đứng riêng một từ; từ khoá dài cho phép viết liền ("thamgia")
    if (nk.length <= 3) return t.includes(' ' + nk + ' ');
    return t.includes(nk) || tc.includes(nk.replace(/\s+/g, ''));
  });
}

/**
 * Bài cài riêng luôn thắng: (bài cụ thể + từ khoá) → (bài cụ thể + mọi comment) → (mọi bài + từ khoá) → (mọi bài + mọi comment).
 * Với tin nhắn inbox: chỉ xét kịch bản có từ khoá, bỏ qua "mọi comment" để không trả lời mọi tin.
 */
export function pickRule(rules, text, postId, kind = 'comment') {
  const inScope = rules.filter((r) => r.active && (!r.post_id || kind === 'message' || samePost(r.post_id, postId)));
  const kw = inScope.filter((r) => !r.match_any && kwMatch(r, text));
  if (kind === 'message') return kw[0] || null;
  return (
    kw.find((r) => r.post_id) ||
    inScope.find((r) => r.match_any && r.post_id) ||
    kw.find((r) => !r.post_id) ||
    inScope.find((r) => r.match_any && !r.post_id) ||
    null
  );
}

// [a|b|c] → chọn ngẫu nhiên một; {ten} → tên gọi; {ho_ten} → họ tên đầy đủ.
export function render(tpl, who) {
  const name = typeof who === 'string' ? { ten: who, ho_ten: who } : who;
  return String(tpl || '')
    .replace(/\[([^\[\]]*\|[^\[\]]*)\]/g, (_, g) => {
      const opts = g.split('|');
      return opts[Math.floor(Math.random() * opts.length)];
    })
    .replace(/\{(ten|first_name|tên)\}/g, name.ten)
    .replace(/\{(ho_ten|full_name)\}/g, name.ho_ten);
}

const SURNAMES = new Set(
  ('nguyen tran le pham hoang huynh phan vu vo dang bui do ho ngo duong ly dinh mai trinh dao cao lam ta ha to luong truong ' +
    'chau thai quach kieu tang la tu khuc lai doan mac quan thach giang luu tong trieu vuong nghiem diep kim')
    .split(' ')
);

/** Lấy tên gọi kiểu Việt: "Trần Anh Sơn" → "Sơn", "Sơn Trần" → "Sơn". Không có tên → "anh/chị". */
export function displayName(full) {
  const clean = String(full || '').replace(/[^\p{L}\s]/gu, ' ').replace(/\s+/g, ' ').trim();
  if (!clean) return { ten: 'anh/chị', ho_ten: 'anh/chị' };
  const parts = clean.split(' ');
  if (parts.length === 1) return { ten: parts[0], ho_ten: clean };
  const first = norm(parts[0]);
  const last = norm(parts[parts.length - 1]);
  let ten;
  if (SURNAMES.has(first)) ten = parts[parts.length - 1];
  else if (SURNAMES.has(last)) ten = parts[0];
  else ten = clean; // tên nước ngoài / không đoán được → gọi đủ
  return { ten, ho_ten: clean };
}
