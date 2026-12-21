# -*- coding: utf-8 -*-
r"""
render_cards.py — Bộ dựng hình 1920x1080 chuẩn đồ họa cho các khối BẮT BUỘC của Video Demo:
  - intro           : Trang chào mừng, tên sản phẩm, tên đề tài, đơn vị, GVHD
  - team            : Thẻ giới thiệu thành viên & phân công vai trò
  - overview        : Tổng quan bài toán, kiến trúc, công nghệ (+ tùy chọn sơ đồ UML/C4)
  - demo_slide      : Khung trình chiếu ảnh giao diện thật Full HD kèm nhãn trạng thái & hiệu ứng pan
  - open_source_cta : Kêu gọi đóng góp mã nguồn mở + 4 thẻ hạng mục + Mã QR GitHub lớn tự sinh
  - outro           : 4 thẻ KPI tổng kết + thông tin nhóm + Mã QR + lời cảm ơn

Tự động sinh `timeline_events.json` khớp từng mili giây với `vo_durations.json`.
Chạy:
  python render_cards.py script_manifest.json --vo-durations assets/vo/vo_durations.json --out-dir raw_captures --timeline-out timeline_events.json
"""
import argparse
import base64
import html as html_lib
import json
import os
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def esc(v: object) -> str:
    return html_lib.escape(str(v or ""))


def file_to_data_uri(path_str: str, base_dir: Path) -> str:
    if not path_str:
        return ""
    p = Path(path_str)
    if not p.is_absolute():
        p = (base_dir / p).resolve()
    if not p.exists():
        return ""
    ext = p.suffix.lower().lstrip(".") or "png"
    if ext == "jpg":
        ext = "jpeg"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:image/{ext};base64,{b64}"


def generate_qr_data_uri(url: str) -> str:
    if not url:
        return ""
    try:
        import io
        import qrcode
    except ImportError:
        return ""
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def base_css(accent: str, highlight: str) -> str:
    return f"""
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; width: 1920px; height: 1080px; overflow: hidden;
      font-family: 'Be Vietnam Pro', 'Segoe UI', system-ui, sans-serif;
      background: radial-gradient(circle at 18% 20%, #0f2557 0%, #07122b 52%, #03091a 100%);
      color: #f8fafc;
    }}
    .grid-bg {{
      position: fixed; inset: 0; opacity: 0.16; pointer-events: none;
      background-image: radial-gradient({accent} 1.4px, transparent 1.4px);
      background-size: 36px 36px;
    }}
    .pill-tag {{
      display: inline-block; padding: 10px 24px; border-radius: 999px;
      background: {highlight}; color: #031029; font-weight: 800;
      font-size: 20px; letter-spacing: 0.6px; text-transform: uppercase;
    }}
    .accent {{ color: {accent}; }}
    .fade-up {{ animation: fadeUp 0.9s cubic-bezier(0.16, 1, 0.3, 1) forwards; }}
    @keyframes fadeUp {{ from {{ opacity: 0; transform: translateY(24px); }} to {{ opacity: 1; transform: translateY(0); }} }}
    """


def build_intro_html(meta: dict, accent: str, highlight: str, logo_uri: str) -> str:
    logo_html = f'<img src="{logo_uri}" style="width:116px;height:116px;border-radius:24px;object-fit:contain;background:rgba(255,255,255,.08);padding:12px;border:1px solid rgba(255,255,255,.16);margin-bottom:26px;"/>' if logo_uri else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {base_css(accent, highlight)}
    .wrap {{ position:relative; z-index:2; height:100%; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; padding:80px 140px; }}
    h1 {{ font-size:74px; margin:24px 0 18px; line-height:1.12; letter-spacing:-0.8px; }}
    .title {{ font-size:34px; color:#e2e8f0; max-width:1420px; line-height:1.4; margin:0 0 22px; font-weight:600; }}
    .tag {{ font-size:24px; color:#94a3b8; max-width:1280px; margin:0 0 42px; }}
    .meta-bar {{ display:flex; gap:18px; flex-wrap:wrap; justify-content:center; }}
    .chip {{ background:rgba(255,255,255,.07); border:1px solid rgba(56,189,248,.35); border-radius:14px; padding:14px 26px; font-size:22px; color:#e2e8f0; }}
    </style></head><body><div class="grid-bg"></div><div class="wrap fade-up">
      {logo_html}
      <div class="pill-tag">VIDEO DEMO TỔNG QUAN &amp; TRÌNH DIỄN SẢN PHẨM</div>
      <h1><span class="accent">{esc(meta.get("product_name", "DỰ ÁN"))}</span></h1>
      <div class="title">{esc(meta.get("project_title", ""))}</div>
      <div class="tag">{esc(meta.get("tagline", ""))}</div>
      <div class="meta-bar">
        <div class="chip">{esc(meta.get("organization", ""))}</div>
        {f'<div class="chip">{esc(meta.get("advisor"))}</div>' if meta.get("advisor") else ''}
      </div>
    </div></body></html>"""


def build_team_html(meta: dict, accent: str, highlight: str) -> str:
    members = meta.get("members", [])
    cols = min(4, max(1, len(members)))
    cards = []
    for idx, m in enumerate(members, 1):
        name = m if isinstance(m, str) else m.get("name", "")
        msv = "" if isinstance(m, str) else m.get("id", "")
        cards.append(f"""
        <div class="mcard">
          <div class="num">0{idx}</div>
          <h3>{esc(name)}</h3>
          {f'<div class="msv">{esc(msv)}</div>' if msv else ''}
        </div>""")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {base_css(accent, highlight)}
    .wrap {{ position:relative; z-index:2; height:100%; display:flex; flex-direction:column; justify-content:center; padding:72px 100px; }}
    h1 {{ font-size:56px; margin:20px 0 12px; }}
    .sub {{ font-size:24px; color:#cbd5e1; margin:0 0 48px; }}
    .grid {{ display:grid; grid-template-columns:repeat({cols}, 1fr); gap:26px; }}
    .mcard {{ background:rgba(255,255,255,.06); border:1px solid rgba(56,189,248,.32); border-top:6px solid {accent}; border-radius:22px; padding:44px 28px; text-align:center; display:flex; flex-direction:column; align-items:center; justify-content:center; min-height:240px; }}
    .num {{ font-size:20px; font-weight:800; color:{highlight}; margin-bottom:16px; }}
    .mcard h3 {{ font-size:32px; margin:0; color:#fff; line-height:1.3; }}
    .msv {{ display:inline-block; font-size:20px; color:{accent}; font-weight:700; margin-top:12px; }}
    </style></head><body><div class="grid-bg"></div><div class="wrap fade-up">
      <div class="pill-tag">THÀNH VIÊN THỰC HIỆN</div>
      <h1>Nhóm thực hiện <span class="accent">{esc(meta.get("product_name", ""))}</span></h1>
      <div class="sub">{esc(meta.get("organization", ""))} {(' · ' + esc(meta.get("advisor"))) if meta.get("advisor") else ''}</div>
      <div class="grid">{''.join(cards)}</div>
    </div></body></html>"""


def build_overview_html(meta: dict, card: dict, accent: str, highlight: str, diag_uri: str) -> str:
    points = card.get("points") or meta.get("overview_points", [])
    items = "".join(
        f'<div class="ocard"><h3>{esc(pt.get("title"))}</h3><p>{esc(pt.get("desc"))}</p></div>'
        for pt in points[:4]
    )
    if diag_uri:
        right_block = f'<div class="diag"><img src="{diag_uri}"/></div>'
        layout_css = "display:grid; grid-template-columns:1fr 1.15fr; gap:44px; align-items:center;"
        grid_css = "display:grid; grid-template-columns:1fr; gap:18px;"
    else:
        right_block = ""
        layout_css = "display:block;"
        grid_css = "display:grid; grid-template-columns:1fr 1fr; gap:26px;"
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {base_css(accent, highlight)}
    .wrap {{ position:relative; z-index:2; height:100%; display:flex; flex-direction:column; justify-content:center; padding:64px 92px; }}
    h1 {{ font-size:52px; margin:18px 0 34px; }}
    .body {{ {layout_css} }}
    .pts {{ {grid_css} }}
    .ocard {{ background:rgba(255,255,255,.06); border:1px solid rgba(56,189,248,.32); border-radius:20px; padding:24px 28px; }}
    .ocard h3 {{ margin:0 0 10px; font-size:26px; color:{accent}; }}
    .ocard p {{ margin:0; font-size:21px; color:#cbd5e1; line-height:1.48; }}
    .diag {{ background:#ffffff; border-radius:22px; padding:22px; display:flex; align-items:center; justify-content:center; height:640px; box-shadow:0 24px 70px rgba(0,0,0,.45); }}
    .diag img {{ max-width:100%; max-height:100%; object-fit:contain; }}
    </style></head><body><div class="grid-bg"></div><div class="wrap fade-up">
      <div class="pill-tag">TỔNG QUAN &amp; KIẾN TRÚC</div>
      <h1>Bức tranh tổng quan <span class="accent">{esc(meta.get("product_name", ""))}</span></h1>
      <div class="body"><div class="pts">{items}</div>{right_block}</div>
    </div></body></html>"""


def build_demo_slide_html(seg: dict, card: dict, accent: str, highlight: str, img_uri: str) -> str:
    pill = card.get("pill") or seg.get("badge", "Demo thực tế")
    if img_uri:
        inner = f'<img src="{img_uri}"/>'
    else:
        inner = f'<div class="placeholder"><h2>{esc(seg.get("badge"))}</h2><p>{esc(" ".join(seg.get("captions", [])))}</p></div>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {base_css(accent, highlight)}
    body {{ display:flex; align-items:center; justify-content:center; }}
    .frame {{ position:relative; z-index:2; width:1836px; height:996px; border-radius:22px; overflow:hidden; border:2px solid {accent}; background:#0b1224; box-shadow:0 28px 90px rgba(0,0,0,.6); display:flex; align-items:center; justify-content:center; }}
    .frame img {{ width:100%; height:100%; object-fit:contain; animation:pan 16s ease-in-out infinite alternate; }}
    @keyframes pan {{ 0% {{ transform:scale(1.0); }} 100% {{ transform:scale(1.05); }} }}
    .badge-pill {{ position:absolute; top:24px; right:26px; background:{highlight}; color:#04122b; font-weight:800; font-size:21px; padding:11px 22px; border-radius:999px; box-shadow:0 8px 24px rgba(0,0,0,.35); }}
    .placeholder {{ text-align:center; padding:80px; }}
    .placeholder h2 {{ font-size:46px; color:{accent}; margin:0 0 22px; }}
    .placeholder p {{ font-size:26px; color:#cbd5e1; max-width:1200px; line-height:1.5; }}
    </style></head><body><div class="grid-bg"></div><div class="frame">{inner}<div class="badge-pill">✓ {esc(pill)}</div></div></body></html>"""


def build_oss_cta_html(meta: dict, accent: str, highlight: str, qr_uri: str) -> str:
    items = meta.get("contribute_items", [])[:4]
    cards = "".join(
        f'<div class="ccard"><h3>{esc(it.get("title"))}</h3><p>{esc(it.get("desc"))}</p></div>'
        for it in items
    )
    repo_label = meta.get("github_url", "").replace("https://", "").replace("http://", "")
    qr_html = (
        f'<div class="qrbox"><img src="{qr_uri}"/><div class="url">{esc(repo_label)}</div><div class="sub">Quét QR · Star · Fork · Clone &amp; Run</div></div>'
        if qr_uri else ""
    )
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {base_css(accent, highlight)}
    .wrap {{ position:relative; z-index:2; height:100%; display:flex; align-items:center; justify-content:center; gap:56px; padding:68px 86px; }}
    .left {{ flex:1.25; }}
    h1 {{ font-size:56px; margin:22px 0 20px; line-height:1.15; }}
    .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:20px; margin-top:26px; }}
    .ccard {{ background:rgba(255,255,255,.07); border:1px solid rgba(56,189,248,.35); border-radius:18px; padding:22px 24px; }}
    .ccard h3 {{ margin:0 0 8px; font-size:24px; color:{accent}; }}
    .ccard p {{ margin:0; font-size:19px; color:#cbd5e1; line-height:1.45; }}
    .qrbox {{ width:490px; background:#fff; color:#030d34; border-radius:26px; padding:34px; text-align:center; box-shadow:0 24px 80px rgba(14,165,233,.35); }}
    .qrbox img {{ width:380px; height:380px; }}
    .qrbox .url {{ font-size:23px; font-weight:800; margin-top:14px; word-break:break-all; }}
    .qrbox .sub {{ font-size:19px; color:#334155; margin-top:8px; }}
    </style></head><body><div class="grid-bg"></div><div class="wrap fade-up">
      <div class="left">
        <div class="pill-tag">MÃ NGUỒN MỞ · {esc(meta.get("license", "OPEN SOURCE"))}</div>
        <h1>Cùng phát triển <span class="accent">{esc(meta.get("product_name", ""))}</span><br/>trên GitHub ngay hôm nay!</h1>
        <div class="grid">{cards}</div>
      </div>
      {qr_html}
    </div></body></html>"""


def build_outro_html(meta: dict, accent: str, highlight: str, qr_uri: str) -> str:
    kpis = meta.get("kpis", [])[:4]
    kpi_html = "".join(
        f'<div class="k"><b>{esc(k.get("value"))}</b><span>{esc(k.get("label"))}</span></div>'
        for k in kpis
    )
    repo_label = meta.get("github_url", "").replace("https://", "").replace("http://", "")
    qr_html = (
        f'<div class="qr"><img src="{qr_uri}"/><b>Quét QR · Trải nghiệm {esc(meta.get("product_name", ""))}</b></div>'
        if qr_uri else ""
    )
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    {base_css(accent, highlight)}
    .wrap {{ position:relative; z-index:2; height:100%; display:flex; align-items:center; justify-content:center; gap:64px; padding:72px 86px; }}
    .main {{ flex:1.3; }}
    h1 {{ font-size:56px; margin:0 0 18px; }}
    .kpis {{ display:grid; grid-template-columns:repeat({max(1, len(kpis))}, 1fr); gap:18px; margin:28px 0 32px; }}
    .k {{ background:rgba(255,255,255,.06); border:1px solid rgba(56,189,248,.32); border-top:5px solid {accent}; border-radius:18px; padding:24px 16px; text-align:center; }}
    .k b {{ display:block; font-size:36px; color:{accent}; }}
    .k span {{ font-size:18px; color:#cbd5e1; }}
    p {{ font-size:24px; color:#cbd5e1; line-height:1.55; margin:0; }}
    .qr {{ width:410px; background:#fff; color:#030d34; border-radius:24px; padding:28px; text-align:center; box-shadow:0 24px 70px rgba(0,0,0,.45); }}
    .qr img {{ width:330px; height:330px; }}
    .qr b {{ display:block; margin-top:12px; font-size:21px; }}
    </style></head><body><div class="grid-bg"></div><div class="wrap fade-up">
      <div class="main">
        <h1>Cảm ơn Quý Thầy Cô &amp; các bạn!</h1>
        <div class="kpis">{kpi_html}</div>
        <p>{esc(meta.get("organization", ""))}<br/>{esc(meta.get("advisor", ""))}{(' · ' + esc(repo_label)) if repo_label else ''}</p>
      </div>
      {qr_html}
    </div></body></html>"""


def launch_browser(p):
    chrome_env = os.environ.get("CHROME_PATH", "").strip()
    if chrome_env and Path(chrome_env).exists():
        return p.chromium.launch(executable_path=chrome_env, headless=True, args=["--window-size=1920,1080"])
    for channel in ("chrome", "msedge", None):
        try:
            kwargs = {"headless": True, "args": ["--window-size=1920,1080"]}
            if channel:
                kwargs["channel"] = channel
            return p.chromium.launch(**kwargs)
        except Exception:
            continue
    raise SystemExit("[ERROR] Không khởi chạy được Chromium/Chrome/Edge qua Playwright.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render bộ thẻ 1920x1080 cho đủ 6 khối Video Demo từ script_manifest.json.")
    parser.add_argument("manifest", type=Path, help="Đường dẫn script_manifest.json")
    parser.add_argument("--vo-durations", type=Path, default=None, help="Đường dẫn vo_durations.json để khóa thời lượng thật")
    parser.add_argument("--out-dir", type=Path, required=True, help="Thư mục lưu ảnh/clip đã render")
    parser.add_argument("--timeline-out", type=Path, default=None, help="Đường dẫn xuất timeline_events.json")
    parser.add_argument("--mode", choices=["png", "webm"], default="png", help="Xuất ảnh PNG tĩnh (nhanh, dùng zoom FFmpeg) hoặc WebM động")
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    base_dir = args.manifest.parent.resolve()
    meta = manifest.get("meta", {})
    accent = manifest.get("accent_color", "#38bdf8")
    highlight = manifest.get("highlight_color", "#46ff00")

    vo_map = {}
    if args.vo_durations and args.vo_durations.exists():
        vo_map = json.loads(args.vo_durations.read_text(encoding="utf-8")).get("segments", {})

    logo_uri = file_to_data_uri(meta.get("logo_path", ""), base_dir)
    qr_uri = generate_qr_data_uri(meta.get("github_url", ""))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    tl_segments = []

    with sync_playwright() as p:
        browser = launch_browser(p)
        for seg in manifest["segments"]:
            sid = seg["id"]
            key = seg["key"]
            card = seg.get("card") or {}
            ctype = card.get("type") or key
            vo_dur = float(vo_map.get(sid, {}).get("duration", 10.0))
            seg_dur = round(vo_dur + 1.1, 3)

            # Nếu phân cảnh đã có sẵn file video quay live, giữ nguyên không ghi đè
            existing_vid = seg.get("source_video")
            if existing_vid and Path(existing_vid).exists():
                tl_segments.append({
                    "id": sid,
                    "key": key,
                    "source_video": str(Path(existing_vid).resolve()),
                    "trim_start": float(seg.get("trim_start", 0.2)),
                    "duration": seg_dur,
                    "vo_offset_in_seg": float(seg.get("vo_offset_in_seg", 0.35)),
                    "clicks": seg.get("clicks", []),
                    "zooms": seg.get("zooms", []),
                })
                print(f"[SKIP] {sid} ({key}): dùng video quay live có sẵn -> {existing_vid}")
                continue

            if ctype == "intro":
                html_str = build_intro_html(meta, accent, highlight, logo_uri)
            elif ctype == "team":
                html_str = build_team_html(meta, accent, highlight)
            elif ctype == "overview":
                diag_uri = file_to_data_uri(card.get("diagram_path", ""), base_dir)
                html_str = build_overview_html(meta, card, accent, highlight, diag_uri)
            elif ctype == "open_source_cta":
                html_str = build_oss_cta_html(meta, accent, highlight, qr_uri)
            elif ctype == "outro":
                html_str = build_outro_html(meta, accent, highlight, qr_uri)
            else:
                img_uri = file_to_data_uri(card.get("image_path", ""), base_dir)
                html_str = build_demo_slide_html(seg, card, accent, highlight, img_uri)

            if args.mode == "webm":
                tmp_dir = args.out_dir / f"_tmp_{sid}"
                tmp_dir.mkdir(parents=True, exist_ok=True)
                ctx = browser.new_context(viewport={"width": 1920, "height": 1080}, record_video_dir=str(tmp_dir), record_video_size={"width": 1920, "height": 1080})
                page = ctx.new_page()
                page.set_content(html_str, wait_until="load")
                time.sleep(max(2.5, seg_dur + 0.8))
                raw_vid = Path(page.video.path())
                ctx.close()
                out_file = args.out_dir / f"{sid}_{key}.webm"
                if out_file.exists():
                    out_file.unlink()
                raw_vid.replace(out_file)
                for f in tmp_dir.glob("*"):
                    f.unlink(missing_ok=True)
                tmp_dir.rmdir()
                source_entry = {"source_video": str(out_file.resolve()), "trim_start": 0.15}
            else:
                ctx = browser.new_context(viewport={"width": 1920, "height": 1080})
                page = ctx.new_page()
                page.set_content(html_str, wait_until="load")
                time.sleep(0.35)
                out_file = args.out_dir / f"{sid}_{key}.png"
                page.screenshot(path=str(out_file))
                ctx.close()
                source_entry = {"source_image": str(out_file.resolve()), "trim_start": 0.0}

            tl_segments.append({
                "id": sid,
                "key": key,
                **source_entry,
                "duration": seg_dur,
                "vo_offset_in_seg": 0.35,
                "clicks": [],
                "zooms": seg.get("zooms", []),
            })
            print(f"[OK] {out_file.name} ({ctype}, dur={seg_dur:.2f}s)")

        browser.close()

    if args.timeline_out:
        args.timeline_out.parent.mkdir(parents=True, exist_ok=True)
        args.timeline_out.write_text(json.dumps({"segments": tl_segments}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n[DONE] Đã xuất timeline đủ {len(tl_segments)} phân cảnh tại: {args.timeline_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
