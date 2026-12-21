# -*- coding: utf-8 -*-
r"""
slide_tools.py — Bộ công cụ nhân bản Slide PowerPoint giữ nguyên thiết kế mẫu gốc (.pptx),
tạo QR Code độ phân giải cao và xuất ảnh PNG kiểm chứng thị giác (Visual QA).

Dùng được cả dạng CLI lẫn import làm thư viện Python trong script dựng slide của từng dự án:
  python slide_tools.py inspect template.pptx
  python slide_tools.py qr "https://github.com/org/repo" out/qr.png
  python slide_tools.py preview deck.pptx out/slide_previews
"""
import argparse
import copy
import shutil
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


# =============================================================================
# Reusable python-pptx helpers (Clone-in-Place without breaking template design)
# =============================================================================

def delete_slide(prs, slide_index_0: int) -> None:
    """Xóa an toàn một slide theo chỉ số 0-based (nên xóa từ chỉ số lớn xuống nhỏ)."""
    sld_id_lst = prs.slides._sldIdLst
    sld_id = sld_id_lst[slide_index_0]
    prs.part.drop_rel(sld_id.rId)
    sld_id_lst.remove(sld_id)


def remove_shape(shape) -> None:
    """Gỡ bỏ hoàn toàn một shape khỏi slide."""
    sp = shape._element
    parent = sp.getparent()
    if parent is not None:
        parent.remove(sp)


def set_text_keep_style(shape, new_text: str) -> None:
    """Thay văn bản của TextBox nhưng bảo toàn nguyên vẹn font, cỡ chữ, màu sắc, căn lề của mẫu gốc."""
    tf = shape.text_frame
    lines = new_text.split("\n")
    if not tf.paragraphs:
        return

    proto_p = tf.paragraphs[0]
    proto_r = None
    for p in tf.paragraphs:
        if p.runs:
            proto_r = p.runs[0]
            break

    proto_pPr = copy.deepcopy(proto_p._p.pPr) if proto_p._p.pPr is not None else None
    proto_rPr = copy.deepcopy(proto_r._r.rPr) if (proto_r is not None and proto_r._r.rPr is not None) else None

    tx_body = tf._txBody
    ns_p = "{http://schemas.openxmlformats.org/drawingml/2006/main}p"
    for p_el in list(tx_body.findall(ns_p))[1:]:
        tx_body.remove(p_el)

    for li, line in enumerate(lines):
        p = tf.paragraphs[0] if li == 0 else tf.add_paragraph()
        if proto_pPr is not None:
            if p._p.pPr is not None:
                p._p.remove(p._p.pPr)
            p._p.insert(0, copy.deepcopy(proto_pPr))
        for child in list(p._p):
            if child.tag.endswith("}r") or child.tag.endswith("}br") or child.tag.endswith("}fld"):
                p._p.remove(child)
        r = p.add_run()
        r.text = line
        if proto_rPr is not None:
            if r._r.rPr is not None:
                r._r.remove(r._r.rPr)
            r._r.insert(0, copy.deepcopy(proto_rPr))


def replace_shape_with_image(slide, shape, img_path: Path, box_override=None):
    """Xóa shape ảnh/placeholder cũ và đặt ảnh mới căn giữa vừa khít đúng tỷ lệ gốc (không méo hình)."""
    from PIL import Image

    if box_override:
        bx, by, bw, bh = box_override
    else:
        bx, by, bw, bh = shape.left, shape.top, shape.width, shape.height

    remove_shape(shape)

    with Image.open(img_path) as im:
        iw, ih = im.size

    scale = min(bw / iw, bh / ih)
    nw = int(iw * scale)
    nh = int(ih * scale)
    nx = int(bx + (bw - nw) / 2)
    ny = int(by + (bh - nh) / 2)
    return slide.shapes.add_picture(str(img_path), nx, ny, width=nw, height=nh)


# =============================================================================
# CLI Commands
# =============================================================================

def cmd_inspect(pptx_path: Path) -> int:
    from pptx import Presentation

    prs = Presentation(str(pptx_path))
    w_in = prs.slide_width / 914400
    h_in = prs.slide_height / 914400
    print(f"=== INSPECT PPTX: {pptx_path.name} ({len(prs.slides)} slides | {w_in:.2f}x{h_in:.2f} in) ===")
    for s_idx, slide in enumerate(prs.slides, 1):
        print(f"\n--- Slide {s_idx:02d} (0-based={s_idx - 1}) | {len(slide.shapes)} shapes ---")
        for sh_idx, sh in enumerate(slide.shapes):
            l_in = sh.left / 914400
            t_in = sh.top / 914400
            sw_in = sh.width / 914400
            sh_in = sh.height / 914400
            preview = ""
            if sh.has_text_frame:
                preview = sh.text_frame.text.replace("\n", " | ").strip()[:80]
            print(f"  [{sh_idx:02d}] {str(sh.shape_type):24s} ({l_in:5.2f}, {t_in:5.2f}, {sw_in:5.2f}x{sh_in:5.2f}) | {preview}")
    return 0


def cmd_qr(url: str, out_path: Path, box_size: int = 12, border: int = 2) -> int:
    try:
        import qrcode
    except ImportError as exc:
        raise SystemExit("Thiếu gói qrcode. Cài bằng: pip install qrcode[pil]") from exc

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out_path))
    print(f"[OK] Đã tạo mã QR ({img.size[0]}x{img.size[1]} px): {out_path}")
    return 0


def cmd_preview(pptx_path: Path, out_dir: Path, width: int = 1600) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    pptx_abs = pptx_path.resolve()
    out_abs = out_dir.resolve()

    # 1. Thử PowerPoint COM trên Windows (chất lượng render font/gradient giống bản gốc 100%)
    if sys.platform == "win32":
        try:
            import win32com.client  # type: ignore

            app = win32com.client.Dispatch("PowerPoint.Application")
            pres = app.Presentations.Open(str(pptx_abs), WithWindow=False)
            try:
                for i, slide in enumerate(pres.Slides, 1):
                    out_png = out_abs / f"slide_{i:02d}.png"
                    slide.Export(str(out_png), "PNG", width, int(width * 9 / 16))
                print(f"[OK] Đã xuất {len(pres.Slides)} ảnh preview qua PowerPoint COM tại: {out_abs}")
                return 0
            finally:
                pres.Close()
        except Exception as exc:
            print(f"[INFO] PowerPoint COM không khả dụng ({exc}), chuyển sang LibreOffice...")

    # 2. Fallback LibreOffice headless -> PDF -> PNG (nếu có soffice)
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        print("[ERROR] Cần Microsoft PowerPoint (pywin32) hoặc LibreOffice (soffice) để xuất ảnh preview.", file=sys.stderr)
        return 1

    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(out_abs), str(pptx_abs)], check=True)
    pdf_path = out_abs / f"{pptx_abs.stem}.pdf"
    pdftoppm = shutil.which("pdftoppm")
    if pdftoppm and pdf_path.exists():
        subprocess.run([pdftoppm, "-png", "-r", "150", str(pdf_path), str(out_abs / "slide")], check=True)
        print(f"[OK] Đã xuất ảnh preview qua LibreOffice + pdftoppm tại: {out_abs}")
        return 0
    print(f"[OK] Đã xuất PDF preview tại: {pdf_path} (cài thêm pdftoppm để tách từng PNG)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Công cụ hỗ trợ nhân bản Slide PowerPoint (.pptx) và Visual QA.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="Liệt kê toàn bộ slide và chỉ số shape trong file mẫu .pptx")
    p_ins.add_argument("pptx", type=Path)

    p_qr = sub.add_parser("qr", help="Tạo ảnh mã QR PNG sắc nét từ URL")
    p_qr.add_argument("url")
    p_qr.add_argument("out", type=Path)
    p_qr.add_argument("--box-size", type=int, default=12)

    p_pre = sub.add_parser("preview", help="Xuất từng slide ra ảnh PNG để kiểm tra thị giác")
    p_pre.add_argument("pptx", type=Path)
    p_pre.add_argument("out_dir", type=Path)
    p_pre.add_argument("--width", type=int, default=1600)

    args = parser.parse_args()
    if args.cmd == "inspect":
        return cmd_inspect(args.pptx)
    if args.cmd == "qr":
        return cmd_qr(args.url, args.out, box_size=args.box_size)
    if args.cmd == "preview":
        return cmd_preview(args.pptx, args.out_dir, width=args.width)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
