# -*- coding: utf-8 -*-
r"""
audit_ai_signs.py — Công cụ kiểm định dấu hiệu văn phong AI theo chuẩn Wikipedia
(Wikipedia:Signs of AI writing / WP:AISIGNS) cho thuyết minh, báo cáo đồ án và luận văn tiếng Việt.

Hỗ trợ đầu vào:
  - Tệp Microsoft Word (.docx) — cần gói `python-docx`
  - Tệp văn bản / Markdown (.md, .txt) — chỉ dùng thư viện chuẩn Python

Cách dùng:
  python audit_ai_signs.py <duong-dan-tep>
  python audit_ai_signs.py report.docx --ignore-title "Ten de tai chinh thuc" --max-sent-words 45
  python audit_ai_signs.py draft.md --json
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

AI_VOCAB_PAT = re.compile(
    r"\b(?:đột phá|vượt trội|toàn diện|khép kín|then chốt|cốt lõi|vững chắc|khẳng định|minh chứng|"
    r"ưu việt|tối tân|tiên phong|mượt mà|triệt để|tuyệt đối|hệ sinh thái|liền mạch|trơn tru|"
    r"hiện thực hóa|nâng tầm|lan tỏa|bước chuyển mình lịch sử|bài bản|tính hợp nhất|tối ưu hóa|"
    r"mạnh mẽ|tường minh|bền vững|đẳng cấp|bậc nhất|xuyên suốt)\b",
    re.I,
)

NEG_PARALLEL_PAT = re.compile(
    r"(?:không chỉ|không đơn thuần|không dừng lại ở|không chỉ dừng ở|thay vì chỉ)[^.\n]{0,140}(?:mà còn|mà đã|mà là|nhưng còn)",
    re.I,
)

SUPERFICIAL_TAIL_PAT = re.compile(
    r"(?:qua đó|từ đó|nhờ đó|đồng thời)\s+(?:giúp|góp phần|tạo nền tảng|tạo tiền đề|khẳng định|nâng cao|nâng tầm|mang lại|thúc đẩy)",
    re.I,
)

COPULA_AVOID_PAT = re.compile(
    r"(?:đóng vai trò(?:\s+(?:là|như|quan trọng|then chốt|cốt lõi))?|được ví như|vận hành như một)",
    re.I,
)

FORMULAIC_OPENER_PAT = re.compile(
    r"(?:^|\.\s+)(?:Trong bối cảnh|Trước thực trạng|Trước bối cảnh|Giai đoạn từ năm \d{4}[^.]{0,40}chứng kiến|"
    r"Nhằm lan tỏa|Nhằm đáp ứng nhu cầu ngày càng|Có thể thấy rằng|Tổng hợp lại|Nhìn chung lại|"
    r"Sau quá trình nghiên cứu nghiêm túc)",
    re.I,
)

EM_DASH_PAT = re.compile(r"—")

SKIP_PREFIXES = (
    "CHƯƠNG ",
    "Bảng ",
    "Hình ",
    "MỤC LỤC",
    "DANH MỤC",
    "LỜI ",
    "TÓM TẮT",
    "ABSTRACT",
    "MỞ ĐẦU",
    "TÀI LIỆU THAM KHẢO",
    "[",
    "TRƯỜNG ",
    "KHOA ",
    "BÁO CÁO",
    "ĐỒ ÁN",
    "Đề tài:",
    "Sinh viên",
    "Giảng viên",
    "using ",
    "public ",
    "private ",
    "var ",
    "if (",
    "async ",
    "return ",
    "SELECT ",
    "CREATE ",
    "FROM ",
    "curl ",
    "dotnet ",
    "ollama ",
    "git ",
)

VN_DIACRITIC_PAT = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)


def is_vietnamese_prose(text: str) -> bool:
    t = text.strip()
    if len(t) < 55:
        return False
    if t.startswith(SKIP_PREFIXES):
        return False
    if re.match(r"^\d+(?:\.\d+)+\.?\s+", t) and len(t) < 120:
        return False
    if not VN_DIACRITIC_PAT.search(t):
        return False
    return True


def extract_paragraphs(path: Path) -> list[tuple[int, str]]:
    ext = path.suffix.lower()
    if ext == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise SystemExit("Thiếu thư viện python-docx. Cài bằng: pip install python-docx") from exc
        doc = Document(str(path))
        result = []
        for idx, p in enumerate(doc.paragraphs, 1):
            style_name = (p.style.name or "") if p.style else ""
            if style_name.startswith("Heading") or "Caption" in style_name or "Title" in style_name:
                continue
            is_code = any(
                run.font and run.font.name and run.font.name.lower() in ("consolas", "courier new", "cascadia code", "jetbrains mono")
                for run in p.runs
            )
            if is_code:
                continue
            text = (p.text or "").strip()
            if is_vietnamese_prose(text):
                result.append((idx, text))
        return result

    # Plain text / Markdown: ignore fenced code blocks, headings, and table lines
    raw = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    result = []
    in_fence = False
    buf: list[str] = []
    buf_start = 1

    def flush():
        if not buf:
            return
        joined = " ".join(x.strip() for x in buf).strip()
        if is_vietnamese_prose(joined):
            result.append((buf_start, joined))
        buf.clear()

    for lineno, line in enumerate(raw, 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not stripped or stripped.startswith("#") or stripped.startswith("|") or stripped.startswith(">"):
            flush()
            continue
        if not buf:
            buf_start = lineno
        buf.append(stripped)
    flush()
    return result


def split_sentences(text: str) -> list[str]:
    protected = re.sub(r"(?i)\b(TS|ThS|PGS|GS|TP|Mr|Dr|v|e\.g|i\.e)\.", r"\1<DOT>", text)
    protected = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", protected)
    protected = re.sub(r"\.(NET|cs|py|js|ts|css|md|json|sql|html|docx|pptx|zip|env|trash|Sdk|Agent|Core|AI)\b", r"<DOT>\1", protected)
    return [s.replace("<DOT>", ".").strip() for s in re.split(r"(?<=[.!?])\s+", protected) if s.strip()]


def audit_file(path: Path, max_sent_words: int = 45, max_ai_vocab: int = 3, ignore_title: str | None = None) -> dict:
    prose_paras = extract_paragraphs(path)

    ai_vocab_hits = []
    neg_parallel_hits = []
    superficial_hits = []
    copula_hits = []
    opener_hits = []
    emdash_hits = []
    long_sents = []
    semicolon_chains = []
    all_sent_lens = []

    title_pat = re.compile(re.escape(ignore_title.strip()), re.I) if ignore_title and ignore_title.strip() else None

    for p_idx, text in prose_paras:
        body_for_vocab = title_pat.sub("", text) if title_pat else text
        for m in AI_VOCAB_PAT.finditer(body_for_vocab):
            ai_vocab_hits.append({"loc": p_idx, "match": m.group(0), "snippet": text[:110]})
        for m in NEG_PARALLEL_PAT.finditer(text):
            neg_parallel_hits.append({"loc": p_idx, "match": m.group(0)[:100]})
        for m in SUPERFICIAL_TAIL_PAT.finditer(text):
            superficial_hits.append({"loc": p_idx, "match": m.group(0)[:100]})
        for m in COPULA_AVOID_PAT.finditer(text):
            copula_hits.append({"loc": p_idx, "match": m.group(0)[:100]})
        for m in FORMULAIC_OPENER_PAT.finditer(text):
            opener_hits.append({"loc": p_idx, "match": m.group(0)[:100]})
        if EM_DASH_PAT.search(text):
            emdash_hits.append({"loc": p_idx, "snippet": text[:100]})

        for s in split_sentences(text):
            wc = len(s.split())
            if wc >= 4:
                all_sent_lens.append(wc)
            if wc >= max_sent_words:
                long_sents.append({"loc": p_idx, "words": wc, "snippet": s[:120]})
            if s.count(";") >= 2:
                semicolon_chains.append({"loc": p_idx, "semicolons": s.count(";"), "snippet": s[:120]})

    avg_len = sum(all_sent_lens) / len(all_sent_lens) if all_sent_lens else 0.0
    var = sum((x - avg_len) ** 2 for x in all_sent_lens) / len(all_sent_lens) if all_sent_lens else 0.0
    std_len = math.sqrt(var)
    max_len = max(all_sent_lens) if all_sent_lens else 0

    failures = []
    if len(ai_vocab_hits) > max_ai_vocab:
        failures.append(f"WP-01/02 AI vocab ({len(ai_vocab_hits)} > {max_ai_vocab})")
    if neg_parallel_hits:
        failures.append(f"WP-03 Negative parallelism ({len(neg_parallel_hits)})")
    if superficial_hits:
        failures.append(f"WP-04 Superficial tail ({len(superficial_hits)})")
    if copula_hits:
        failures.append(f"WP-05 Copula avoidance ({len(copula_hits)})")
    if long_sents:
        failures.append(f"WP-07a Long sentences >={max_sent_words}w ({len(long_sents)})")
    if semicolon_chains:
        failures.append(f"WP-07b Semicolon chains ({len(semicolon_chains)})")
    if opener_hits:
        failures.append(f"WP-08 Formulaic openers ({len(opener_hits)})")
    if emdash_hits:
        failures.append(f"WP-09 Em-dash ({len(emdash_hits)})")
    if all_sent_lens and not (14.0 <= avg_len <= 28.0):
        failures.append(f"Avg sentence length out of 14-28w ({avg_len:.1f})")
    if len(all_sent_lens) >= 10 and std_len < 5.5:
        failures.append(f"Burstiness Std too uniform ({std_len:.1f} < 5.5)")

    return {
        "file": str(path),
        "passed": len(failures) == 0,
        "paragraphs": len(prose_paras),
        "sentences": len(all_sent_lens),
        "avg_words": round(avg_len, 1),
        "max_words": max_len,
        "burstiness_std": round(std_len, 1),
        "counts": {
            "ai_vocab": len(ai_vocab_hits),
            "neg_parallel": len(neg_parallel_hits),
            "superficial_tail": len(superficial_hits),
            "copula_avoid": len(copula_hits),
            "long_sentences": len(long_sents),
            "semicolon_chains": len(semicolon_chains),
            "formulaic_openers": len(opener_hits),
            "em_dash": len(emdash_hits),
        },
        "failures": failures,
        "details": {
            "ai_vocab": ai_vocab_hits[:20],
            "neg_parallel": neg_parallel_hits[:10],
            "superficial_tail": superficial_hits[:10],
            "copula_avoid": copula_hits[:10],
            "long_sentences": long_sents[:20],
            "semicolon_chains": semicolon_chains[:10],
            "formulaic_openers": opener_hits[:10],
            "em_dash": emdash_hits[:10],
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Kiểm định dấu hiệu văn phong AI theo chuẩn Wikipedia (WP:AISIGNS).")
    parser.add_argument("target", help="Đường dẫn tệp .docx, .md hoặc .txt cần kiểm định")
    parser.add_argument("--ignore-title", default="", help="Tên đề tài chính thức cần bỏ qua khi quét từ sáo rỗng")
    parser.add_argument("--max-sent-words", type=int, default=45, help="Ngưỡng câu siêu dài (mặc định: 45 từ)")
    parser.add_argument("--max-ai-vocab", type=int, default=3, help="Ngưỡng tối đa từ sáo rỗng AI (mặc định: 3)")
    parser.add_argument("--json", action="store_true", help="Xuất kết quả dạng JSON")
    args = parser.parse_args()

    path = Path(args.target)
    if not path.exists():
        print(f"[ERROR] Không tìm thấy tệp: {path}", file=sys.stderr)
        return 2

    res = audit_file(path, max_sent_words=args.max_sent_words, max_ai_vocab=args.max_ai_vocab, ignore_title=args.ignore_title)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    c = res["counts"]
    print(f"=== KIỂM ĐỊNH THUYẾT MINH (WIKIPEDIA WP:AISIGNS): {path.name} ===")
    print(f"  Đoạn văn kiểm tra         : {res['paragraphs']} đoạn | {res['sentences']} câu")
    print(f"  Độ dài câu TB / Max / Std : {res['avg_words']} từ | Max: {res['max_words']} từ | Burstiness: {res['burstiness_std']} từ")
    print(f"  [WP-01/02] Từ sáo rỗng AI : {c['ai_vocab']} (ngưỡng <= {args.max_ai_vocab})")
    print(f"  [WP-03]    Song song phủ đ: {c['neg_parallel']} (ngưỡng = 0)")
    print(f"  [WP-04]    Mệnh đề đuôi   : {c['superficial_tail']} (ngưỡng = 0)")
    print(f"  [WP-05]    Né động từ nối : {c['copula_avoid']} (ngưỡng = 0)")
    print(f"  [WP-07a]   Câu >={args.max_sent_words} từ    : {c['long_sentences']} (ngưỡng = 0)")
    print(f"  [WP-07b]   Chuỗi >=2 ';'  : {c['semicolon_chains']} (ngưỡng = 0)")
    print(f"  [WP-08]    Mở khuôn mẫu   : {c['formulaic_openers']} (ngưỡng = 0)")
    print(f"  [WP-09]    Dấu em-dash    : {c['em_dash']} (ngưỡng = 0)")

    for key, label in [
        ("ai_vocab", "WP-01/02 Từ sáo rỗng AI"),
        ("neg_parallel", "WP-03 Song song phủ định"),
        ("superficial_tail", "WP-04 Mệnh đề đuôi rỗng"),
        ("copula_avoid", "WP-05 Né động từ nối"),
        ("long_sentences", f"WP-07a Câu >={args.max_sent_words} từ"),
        ("semicolon_chains", "WP-07b Chuỗi >=2 dấu ';'"),
        ("formulaic_openers", "WP-08 Mở đoạn khuôn mẫu"),
        ("em_dash", "WP-09 Dấu em-dash (—)"),
    ]:
        items = res["details"][key]
        if items:
            print(f"\n  --- {label} ({len(items)}) ---")
            for it in items[:10]:
                print(f"    • {it}")

    if not res["passed"]:
        print(f"\n  [FAIL] Còn vi phạm: {', '.join(res['failures'])}")
        return 1
    print("\n  [PASS] Đạt 100% chuẩn ThuyetMinh / Wikipedia WP:AISIGNS!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
