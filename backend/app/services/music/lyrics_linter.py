"""
app/services/music/lyrics_linter.py
───────────────────────────────────
Soát lời bài hát bằng code: những lỗi đo được (đếm chữ, dấu thanh cuối câu, lặp vần, thiếu đoạn)
Gemini hay mắc mà không tự thấy. Danh sách lỗi được gửi lại cho Gemini để biên tập lần hai.

Thanh bằng: không dấu, huyền. Thanh trắc: sắc, hỏi, ngã, nặng.
"""
import re
import unicodedata

MIN_SYLLABLES = 5
MAX_SYLLABLES = 10
MAX_FLAT_RUN = 2  # không quá 2 câu liền nhau kết bằng thanh bằng

# Dấu thanh tiếng Việt sau khi tách Unicode (NFD); mũ/móc/trăng của nguyên âm không phải dấu thanh
_TRAC_MARKS = {"\u0301", "\u0309", "\u0303", "\u0323"}  # sắc, hỏi, ngã, nặng
_VIET_MARKS = _TRAC_MARKS | {"\u0300", "\u0302", "\u0306", "\u031b"}  # + huyền, mũ, trăng, móc

# Hư từ, đại từ: lặp trong một câu là bình thường
_COMMON_WORDS = {
    "anh", "em", "ta", "tôi", "mình", "con", "người", "ai", "nhau", "là", "và", "với", "một", "những", "các",
    "có", "không", "chẳng", "cho", "của", "bên", "trong", "ngoài", "trên", "dưới", "đi", "về", "đến", "lại",
    "mãi", "vẫn", "đã", "sẽ", "đang", "còn", "như", "thì", "mà", "để", "khi", "nào", "này", "kia", "đó",
    "ơi", "ôi", "à", "ừ", "nhé", "thôi", "bao", "rồi", "cũng", "được", "chỉ", "hãy", "đừng", "the", "a",
    "to", "you", "i", "me", "my", "and", "of", "in", "we", "oh", "la", "yeah",
}


def syllables(line: str) -> list[str]:
    """Các chữ được hát trong câu (bỏ tiếng đệm trong ngoặc tròn và dấu câu)."""
    line = re.sub(r"\([^)]*\)", " ", line)
    return [w.lower() for w in re.findall(r"[^\W_]+", line)]


def is_trac(syllable: str) -> bool:
    return any(ch in _TRAC_MARKS for ch in unicodedata.normalize("NFD", syllable))


def is_vietnamese(lyrics: str) -> bool:
    words = syllables(lyrics)
    if not words:
        return False
    viet = sum(1 for w in words if "đ" in w or any(ch in _VIET_MARKS for ch in unicodedata.normalize("NFD", w)))
    return viet / len(words) >= 0.25


def parse_sections(lyrics: str) -> list[tuple[str, list[str]]]:
    sections: list[tuple[str, list[str]]] = []
    for raw in (lyrics or "").split("\n"):
        line = raw.strip()
        tag = re.fullmatch(r"\[\s*([^\]]+?)\s*\]", line)
        if tag:
            sections.append((tag.group(1), []))
        elif line:
            if not sections:
                sections.append(("Verse", []))
            sections[-1][1].append(line)
    return sections


def _key(text: str) -> str:
    return " ".join(syllables(text))


def lint_lyrics(lyrics: str, length: str = "medium", title: str = "") -> list[str]:
    """Trả về danh sách lỗi (tiếng Việt, đủ cụ thể để Gemini sửa). Rỗng = đạt."""
    issues: list[str] = []
    sections = parse_sections(lyrics)
    names = [name for name, _ in sections]
    viet = is_vietnamese(lyrics)

    # ── Cấu trúc ──
    if "Verse" not in names:
        issues.append("Thiếu đoạn [Verse].")
    if "Chorus" not in names:
        issues.append("Thiếu đoạn [Chorus].")
    if length in ("medium", "full"):
        for need in ("Pre-Chorus", "Bridge"):
            if need not in names:
                issues.append(f"Thiếu đoạn [{need}] (bắt buộc với bài vừa/đầy đủ).")
        if names.count("Chorus") < 2:
            issues.append("Chorus phải xuất hiện ít nhất 2 lần.")

    choruses = [lines for name, lines in sections if name == "Chorus" and lines]
    if len({tuple(_key(line) for line in c) for c in choruses}) > 1:
        issues.append("Các lần [Chorus] không giống nhau: điệp khúc phải lặp lại nguyên văn.")

    # ── Từng đoạn có lời (Chorus/Pre-Chorus lặp lại chỉ soát lần đầu) ──
    seen: set[tuple[str, str]] = set()
    for name, lines in sections:
        if not lines:
            continue
        sig = (name, "\n".join(_key(line) for line in lines))
        if sig in seen:
            continue
        seen.add(sig)

        counts = [len(syllables(line)) for line in lines]
        for line, n in zip(lines, counts):
            if n and not MIN_SYLLABLES <= n <= MAX_SYLLABLES:
                issues.append(f"[{name}] câu \"{line}\" có {n} chữ (nên {MIN_SYLLABLES}–{MAX_SYLLABLES}).")
        if len(lines) >= 3 and len(set(counts)) == 1:
            issues.append(f"[{name}] mọi câu đều {counts[0]} chữ: đều như thơ, cần xen câu ngắn câu dài.")

        endings = [syllables(line)[-1] for line in lines if syllables(line)]
        repeated = sorted({w for w in endings if endings.count(w) > 1})
        for w in repeated:
            issues.append(f"[{name}] chữ cuối câu \"{w}\" lặp lại trong cùng đoạn: đổi chữ gieo vần.")

        if viet and endings:
            run = 0
            for line, w in zip([l for l in lines if syllables(l)], endings):
                run = 0 if is_trac(w) else run + 1
                if run == MAX_FLAT_RUN + 1:
                    issues.append(f"[{name}] từ câu \"{line}\" có hơn {MAX_FLAT_RUN} câu liền nhau kết thanh bằng: "
                                  "đan xen thanh trắc.")
            if name == "Chorus" and is_trac(endings[-1]):
                issues.append(f"[Chorus] câu cuối kết bằng chữ thanh trắc \"{endings[-1]}\": "
                              "chữ ngân dài cuối điệp khúc nên là thanh bằng, nguyên âm mở.")

        for line in lines:
            words = syllables(line)
            for i, w in enumerate(words):
                if w in _COMMON_WORDS or len(w) < 2:
                    continue
                # Lặp cả cụm ("thương em thương em") là điệp ngữ có chủ ý, không tính
                def in_phrase(j: int) -> bool:
                    same_next = j + 1 < len(words) and i + 1 < len(words) and words[j + 1] == words[i + 1]
                    same_prev = i > 0 and words[j - 1] == words[i - 1]
                    return same_next or same_prev

                if any(words[j] == w and not in_phrase(j) for j in range(i + 2, len(words))):
                    issues.append(f"[{name}] câu \"{line}\" lặp chữ \"{w}\": kiểm tra lại nghĩa, tránh lặp.")
                    break

    # ── Câu móc ──
    title_key = _key(title)
    if title_key and choruses and title_key not in _key("\n".join(choruses[0])):
        issues.append(f"Tên bài \"{title}\" không có trong [Chorus]: điệp khúc cần câu móc chứa tên bài "
                      "(hoặc đổi tên bài theo câu móc).")
    return issues
