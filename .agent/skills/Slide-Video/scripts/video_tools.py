# -*- coding: utf-8 -*-
r"""
video_tools.py — Bộ công cụ dựng Video Demo Full HD (1920x1080 @ 30fps, Audio 48kHz AAC)
theo quy trình Audio-First, chống lệch tiếng-hình (A/V Sync <= 0.05s) và trích khung QA.

Các lệnh hỗ trợ:
  python video_tools.py probe <media>
  python video_tools.py compose-scene --image <img.png> --audio <seg.wav> --out <seg.mp4> [--zoom 1.03]
  python video_tools.py concat --out <final.mp4> <seg_01.mp4> <seg_02.mp4> ...
  python video_tools.py verify <final.mp4> [--max-av-delta 0.05]
  python video_tools.py frames <final.mp4> <out_dir> [--count 5]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def resolve_bin(name: str, env_key: str, override: str | None = None) -> str:
    if override:
        return override
    env_val = os.environ.get(env_key, "").strip()
    if env_val and Path(env_val).exists():
        return env_val
    found = shutil.which(name)
    if found:
        return found
    raise SystemExit(f"[ERROR] Không tìm thấy '{name}'. Cài vào PATH hoặc đặt biến môi trường {env_key}.")


def probe_media(media_path: Path, ffprobe_bin: str) -> dict:
    cmd = [
        ffprobe_bin,
        "-v", "error",
        "-show_format",
        "-show_streams",
        "-of", "json",
        str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True, encoding="utf-8", errors="replace")
    data = json.loads(out)

    v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    fmt_dur = float(data.get("format", {}).get("duration", 0.0) or 0.0)

    def parse_fps(stream) -> float:
        if not stream:
            return 0.0
        rate = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "0/1"
        if "/" in rate:
            num, den = rate.split("/", 1)
            return round(float(num) / float(den), 3) if float(den) else 0.0
        return round(float(rate), 3)

    v_dur = float(v_stream.get("duration", fmt_dur) or fmt_dur) if v_stream else 0.0
    a_dur = float(a_stream.get("duration", fmt_dur) or fmt_dur) if a_stream else 0.0

    return {
        "file": str(media_path),
        "size_mb": round(media_path.stat().st_size / (1024 * 1024), 2),
        "format_duration_s": round(fmt_dur, 3),
        "video": {
            "codec": v_stream.get("codec_name"),
            "width": int(v_stream.get("width", 0)),
            "height": int(v_stream.get("height", 0)),
            "fps": parse_fps(v_stream),
            "duration_s": round(v_dur, 3),
        } if v_stream else None,
        "audio": {
            "codec": a_stream.get("codec_name"),
            "sample_rate": int(a_stream.get("sample_rate", 0)),
            "channels": int(a_stream.get("channels", 0)),
            "duration_s": round(a_dur, 3),
        } if a_stream else None,
        "av_delta_s": round(abs(v_dur - a_dur), 4) if (v_stream and a_stream) else 0.0,
    }


def cmd_compose_scene(
    image: Path,
    audio: Path,
    out: Path,
    fps: int,
    zoom: float,
    loudnorm: bool,
    ffmpeg_bin: str,
    ffprobe_bin: str,
) -> int:
    info = probe_media(audio, ffprobe_bin)
    dur = info["audio"]["duration_s"] if info["audio"] else info["format_duration_s"]
    if dur <= 0.1:
        raise SystemExit(f"[ERROR] Tệp âm thanh không hợp lệ hoặc quá ngắn: {audio}")

    total_frames = max(1, int(round(dur * fps)))
    out.parent.mkdir(parents=True, exist_ok=True)

    # Fit chính xác vào khung 1920x1080 (giữ tỷ lệ, đệm đen tối giản nếu lệch khung) + Ken Burns mượt nếu zoom > 1.0
    base_scale = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=#0B0F19"
    if zoom > 1.001:
        step = (zoom - 1.0) / total_frames
        vf = (
            f"{base_scale},scale=3840:2160,"
            f"zoompan=z='min(zoom+{step:.6f},{zoom:.4f})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={total_frames}:s=1920x1080:fps={fps},format=yuv420p"
        )
    else:
        vf = f"{base_scale},fps={fps},format=yuv420p"

    af = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000" if loudnorm else "aresample=48000"

    cmd = [
        ffmpeg_bin, "-y",
        "-loop", "1", "-i", str(image),
        "-i", str(audio),
        "-vf", vf,
        "-af", af,
        "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps),
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        "-shortest",
        str(out),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    res = probe_media(out, ffprobe_bin)
    print(f"[OK] {out.name} | {res['format_duration_s']}s | ΔA/V={res['av_delta_s']}s | {res['size_mb']} MB")
    return 0


def cmd_concat(segments: list[Path], out: Path, ffmpeg_bin: str, ffprobe_bin: str) -> int:
    if not segments:
        raise SystemExit("[ERROR] Cần ít nhất 1 tệp phân cảnh để nối.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
        for seg in segments:
            safe = str(seg.resolve()).replace("'", "'\\''")
            tf.write(f"file '{safe}'\n")
        list_path = Path(tf.name)
    try:
        cmd = [
            ffmpeg_bin, "-y",
            "-f", "concat", "-safe", "0", "-i", str(list_path),
            "-c", "copy",
            "-movflags", "+faststart",
            str(out),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    finally:
        list_path.unlink(missing_ok=True)
    res = probe_media(out, ffprobe_bin)
    print(f"[OK] Đã nối {len(segments)} phân cảnh -> {out} ({res['format_duration_s']}s | {res['size_mb']} MB | ΔA/V={res['av_delta_s']}s)")
    return 0


def cmd_verify(video: Path, max_av_delta: float, ffprobe_bin: str) -> int:
    info = probe_media(video, ffprobe_bin)
    v = info["video"]
    a = info["audio"]
    failures = []

    if not v:
        failures.append("Thiếu luồng video")
    else:
        if (v["width"], v["height"]) != (1920, 1080):
            failures.append(f"Độ phân giải {v['width']}x{v['height']} != 1920x1080")
        if abs(v["fps"] - 30.0) > 0.5:
            failures.append(f"FPS {v['fps']} != 30")
    if not a:
        failures.append("Thiếu luồng âm thanh")
    else:
        if a["sample_rate"] != 48000:
            failures.append(f"Sample rate {a['sample_rate']} Hz != 48000 Hz")
    if info["av_delta_s"] > max_av_delta:
        failures.append(f"Lệch tiếng-hình Δ={info['av_delta_s']}s > {max_av_delta}s")

    print(f"=== KIỂM ĐỊNH VIDEO FULL HD: {video.name} ===")
    print(f"  Kích thước / Thời lượng : {info['size_mb']} MB | {info['format_duration_s']}s")
    if v:
        print(f"  Video                   : {v['codec']} | {v['width']}x{v['height']} @ {v['fps']} fps | {v['duration_s']}s")
    if a:
        print(f"  Audio                   : {a['codec']} | {a['sample_rate']} Hz | {a['channels']} ch | {a['duration_s']}s")
    print(f"  A/V Sync Delta          : {info['av_delta_s']}s (ngưỡng <= {max_av_delta}s)")

    if failures:
        print(f"  [FAIL] {', '.join(failures)}")
        return 1
    print("  [PASS] Đạt 100% chuẩn Full HD 1080p 30fps / 48kHz / A/V Sync!")
    return 0


def cmd_frames(video: Path, out_dir: Path, count: int, ffmpeg_bin: str, ffprobe_bin: str) -> int:
    info = probe_media(video, ffprobe_bin)
    dur = info["format_duration_s"]
    if dur <= 0:
        raise SystemExit("[ERROR] Không đọc được thời lượng video.")
    out_dir.mkdir(parents=True, exist_ok=True)
    ratios = [0.08 + i * (0.84 / max(1, count - 1)) for i in range(count)] if count > 1 else [0.5]
    for idx, r in enumerate(ratios, 1):
        ts = dur * r
        out_png = out_dir / f"qa_frame_{idx:02d}.png"
        cmd = [ffmpeg_bin, "-y", "-ss", f"{ts:.2f}", "-i", str(video), "-frames:v", "1", str(out_png)]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    print(f"[OK] Đã trích {count} khung hình QA tại: {out_dir}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Công cụ dựng và kiểm định Video Demo Full HD 1080p (Audio-First).")
    parser.add_argument("--ffmpeg", default=None, help="Đường dẫn ffmpeg (mặc định dùng PATH hoặc env FFMPEG_PATH)")
    parser.add_argument("--ffprobe", default=None, help="Đường dẫn ffprobe (mặc định dùng PATH hoặc env FFPROBE_PATH)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pr = sub.add_parser("probe", help="Đo thông số kỹ thuật video/audio (JSON)")
    p_pr.add_argument("media", type=Path)

    p_cs = sub.add_parser("compose-scene", help="Ghép 1 ảnh + 1 audio thành phân cảnh 1080p 30fps")
    p_cs.add_argument("--image", type=Path, required=True)
    p_cs.add_argument("--audio", type=Path, required=True)
    p_cs.add_argument("--out", type=Path, required=True)
    p_cs.add_argument("--fps", type=int, default=30)
    p_cs.add_argument("--zoom", type=float, default=1.0, help="Mức zoom nhẹ Ken Burns (vd: 1.03; 1.0 = tĩnh)")
    p_cs.add_argument("--no-loudnorm", action="store_true", help="Tắt chuẩn hóa âm lượng loudnorm")

    p_cc = sub.add_parser("concat", help="Nối danh sách phân cảnh MP4 thành video hoàn chỉnh")
    p_cc.add_argument("--out", type=Path, required=True)
    p_cc.add_argument("segments", nargs="+", type=Path)

    p_vf = sub.add_parser("verify", help="Kiểm định độ phân giải, FPS, 48kHz và độ lệch A/V Sync")
    p_vf.add_argument("video", type=Path)
    p_vf.add_argument("--max-av-delta", type=float, default=0.05)

    p_fr = sub.add_parser("frames", help="Trích khung hình đại diện để kiểm tra thị giác (QA)")
    p_fr.add_argument("video", type=Path)
    p_fr.add_argument("out_dir", type=Path)
    p_fr.add_argument("--count", type=int, default=5)

    args = parser.parse_args()
    ffprobe_bin = resolve_bin("ffprobe", "FFPROBE_PATH", args.ffprobe)

    if args.cmd == "probe":
        print(json.dumps(probe_media(args.media, ffprobe_bin), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "verify":
        return cmd_verify(args.video, args.max_av_delta, ffprobe_bin)

    ffmpeg_bin = resolve_bin("ffmpeg", "FFMPEG_PATH", args.ffmpeg)
    if args.cmd == "compose-scene":
        return cmd_compose_scene(args.image, args.audio, args.out, args.fps, args.zoom, not args.no_loudnorm, ffmpeg_bin, ffprobe_bin)
    if args.cmd == "concat":
        return cmd_concat(args.segments, args.out, ffmpeg_bin, ffprobe_bin)
    if args.cmd == "frames":
        return cmd_frames(args.video, args.out_dir, args.count, ffmpeg_bin, ffprobe_bin)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
