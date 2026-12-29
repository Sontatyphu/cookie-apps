"""Tách văn bản thành câu và áp từ điển phát âm riêng."""
from __future__ import annotations

import re

MAX_CHARS = 220
MIN_CHARS = 40

_SENT_END = re.compile(r"(?<=[.!?…])\s+|(?<=[.!?…][\"”’)])\s+")
_SOFT_BREAK = re.compile(r"(?<=[,;:])\s+")


def apply_dictionary(text: str, entries: list[dict]) -> str:
    """Thay từ theo từ điển. Phân biệt hoa/thường (để "AI" khác "ai"), khớp nguyên từ."""
    for e in entries:
        src, dst = (e.get("from") or "").strip(), (e.get("to") or "").strip()
        if not src or not dst:
            continue
        flags = 0 if e.get("case_sensitive", True) else re.IGNORECASE
        text = re.sub(rf"(?<!\w){re.escape(src)}(?!\w)", dst, text, flags=flags)
    return text


def _split_long(sentence: str) -> list[str]:
    if len(sentence) <= MAX_CHARS:
        return [sentence]
    parts, cur = [], ""
    for piece in _SOFT_BREAK.split(sentence):
        if cur and len(cur) + 1 + len(piece) > MAX_CHARS:
            parts.append(cur)
            cur = piece
        else:
            cur = f"{cur} {piece}".strip()
    if cur:
        parts.append(cur)
    # Mảnh vẫn quá dài (không có dấu phẩy) → cắt theo từ
    out = []
    for p in parts:
        while len(p) > MAX_CHARS:
            cut = p.rfind(" ", 0, MAX_CHARS)
            cut = cut if cut > 0 else MAX_CHARS
            out.append(p[:cut].strip())
            p = p[cut:].strip()
        if p:
            out.append(p)
    return out


def split_segments(text: str) -> list[dict]:
    """Trả về danh sách đoạn {text, para_end}. para_end=True nếu là câu cuối đoạn văn."""
    segments: list[dict] = []
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    for para in paragraphs:
        sentences = [s.strip() for s in _SENT_END.split(para) if s.strip()]
        pieces: list[str] = []
        for s in sentences:
            pieces.extend(_split_long(s))
        # Gộp câu quá ngắn với câu sau cho tự nhiên
        merged: list[str] = []
        for p in pieces:
            if merged and len(merged[-1]) < MIN_CHARS and len(merged[-1]) + 1 + len(p) <= MAX_CHARS:
                merged[-1] = f"{merged[-1]} {p}"
            else:
                merged.append(p)
        for i, m in enumerate(merged):
            segments.append({"text": m, "para_end": i == len(merged) - 1})
    return segments
