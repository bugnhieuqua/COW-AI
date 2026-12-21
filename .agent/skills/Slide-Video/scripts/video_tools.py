# -*- coding: utf-8 -*-
r"""
video_tools.py — Bộ công cụ dựng Video Demo Full HD chuẩn Cinema (1920x1080 @ 30fps, 48kHz AAC)
hỗ trợ đầy đủ 6 khối (Intro, Team, Overview, Demo, Open-Source QR CTA, Outro):

  1. probe         : Đo thông số kỹ thuật video/audio (JSON)
  2. gen-vo        : Sinh Voiceover 48kHz Stereo từ script_manifest.json (VieNeu-TTS offline hoặc edge-tts)
  3. mix-master    : Trộn Master Audio 3 Track (VO + SFX whoosh/click/hit/victory + BGM Auto-Ducking 0.105/0.22)
  4. render-master : Dựng FFmpeg hoàn chỉnh (Smooth Cosine Zoom/Pan + xfade 0.45s + phụ đề & Step Badge ASS)
  5. compose-scene : Ghép nhanh 1 ảnh + 1 audio thành 1 phân cảnh 1080p 30fps
  6. concat        : Nối nhanh danh sách phân cảnh MP4
  7. verify        : Kiểm định chuẩn 1920x1080, 30fps, 48000Hz và Δ A/V Sync <= 0.05s
  8. frames        : Trích N khung hình QA (Intro, Team, Demo, QR CTA, Outro)
"""
import argparse
import asyncio
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

SAMPLE_RATE = 48000
FPS = 30
W, H = 1920, 1080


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
    cmd = [ffprobe_bin, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(media_path)]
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


def trim_and_resample_48k(raw_audio: Path, out_wav: Path, ffmpeg_bin: str) -> None:
    af = (
        "silenceremove=start_periods=1:start_duration=0.04:start_threshold=-45dB:detection=peak,"
        "areverse,"
        "silenceremove=start_periods=1:start_duration=0.04:start_threshold=-45dB:detection=peak,"
        "areverse,"
        "highpass=f=70"
    )
    subprocess.run(
        [ffmpeg_bin, "-y", "-i", str(raw_audio), "-af", af, "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )


def get_wav_duration(wav_path: Path) -> float:
    with contextlib.closing(wave.open(str(wav_path), "r")) as wf:
        return round(wf.getnframes() / float(wf.getframerate()), 3)


# =============================================================================
# Stage 1: Voiceover 48kHz Generator (VieNeu-TTS Offline or Edge-TTS)
# =============================================================================

def cmd_gen_vo(manifest_path: Path, out_dir: Path, engine: str, voice_override: str | None, ffmpeg_bin: str) -> int:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    segments = manifest["segments"]
    out_dir.mkdir(parents=True, exist_ok=True)

    durations = {}
    total_vo = 0.0

    if engine == "vieneu":
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        src_dir = os.environ.get("VIENEU_SRC_DIR", "").strip()
        if src_dir and src_dir not in sys.path:
            sys.path.insert(0, src_dir)
        try:
            from vieneu import Vieneu  # type: ignore
        except ImportError as exc:
            raise SystemExit("Không nạp được VieNeu-TTS. Đặt biến môi trường VIENEU_SRC_DIR hoặc dùng --engine edge.") from exc

        voice_name = voice_override or manifest.get("voice", "Hải Đăng")
        tts = Vieneu()
        voice_data = tts.get_preset_voice(voice_name)
        for seg in segments:
            sid = seg["id"]
            raw_wav = out_dir / f"{sid}_raw.wav"
            final_wav = out_dir / f"{sid}.wav"
            audio = tts.infer(text=seg["tts_text"], voice=voice_data)
            tts.save(audio, str(raw_wav))
            trim_and_resample_48k(raw_wav, final_wav, ffmpeg_bin)
            raw_wav.unlink(missing_ok=True)
            dur = get_wav_duration(final_wav)
            total_vo += dur
            durations[sid] = {"key": seg["key"], "badge": seg["badge"], "duration": dur, "wav": str(final_wav.resolve())}
            print(f"[OK] {final_wav.name} ({voice_name}): {dur:.3f}s")
    else:
        try:
            import edge_tts  # type: ignore
        except ImportError as exc:
            raise SystemExit("Thiếu gói edge-tts. Cài bằng: pip install edge-tts") from exc
        voice_name = voice_override or manifest.get("edge_voice", "vi-VN-NamMinhNeural")

        async def _run_edge():
            nonlocal total_vo
            for seg in segments:
                sid = seg["id"]
                raw_mp3 = out_dir / f"{sid}_raw.mp3"
                final_wav = out_dir / f"{sid}.wav"
                comm = edge_tts.Communicate(seg["tts_text"], voice=voice_name)
                await comm.save(str(raw_mp3))
                trim_and_resample_48k(raw_mp3, final_wav, ffmpeg_bin)
                raw_mp3.unlink(missing_ok=True)
                dur = get_wav_duration(final_wav)
                total_vo += dur
                durations[sid] = {"key": seg["key"], "badge": seg["badge"], "duration": dur, "wav": str(final_wav.resolve())}
                print(f"[OK] {final_wav.name} ({voice_name}): {dur:.3f}s")

        asyncio.run(_run_edge())

    out_json = out_dir / "vo_durations.json"
    out_json.write_text(
        json.dumps({"voice": voice_name, "engine": engine, "total_vo_seconds": round(total_vo, 3), "segments": durations}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\n[DONE] Đã sinh {len(segments)} tệp VO 48kHz ({total_vo:.2f}s) -> {out_json}")
    return 0


# =============================================================================
# Stage 3: Master Audio 3-Track Mixer (VO + SFX + Auto-Ducking BGM)
# =============================================================================

def cmd_mix_master(
    manifest_path: Path,
    timeline_path: Path,
    vo_dir: Path,
    out_dir: Path,
    global_tl_out: Path,
    audio_dir: Path | None,
    ffmpeg_bin: str,
) -> int:
    import numpy as np

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    xfade = float(manifest.get("xfade_duration", 0.45))

    seg_by_id = {s["id"]: s for s in manifest["segments"]}
    tl_segs = timeline["segments"]
    out_dir.mkdir(parents=True, exist_ok=True)
    sfx_cache = out_dir / "_sfx_cache"
    sfx_cache.mkdir(parents=True, exist_ok=True)

    def load_wav_48k(p: Path) -> np.ndarray | None:
        if not p or not p.exists():
            return None
        with wave.open(str(p), "r") as wf:
            ch, sr, n = wf.getnchannels(), wf.getframerate(), wf.getnframes()
            raw = wf.readframes(n)
        if sr != SAMPLE_RATE or ch != 2:
            norm = sfx_cache / f"{p.stem}_48k.wav"
            if not norm.exists():
                subprocess.run([ffmpeg_bin, "-y", "-i", str(p), "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(norm)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            return load_wav_48k(norm)
        return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768.0

    def overlay(track: np.ndarray, clip: np.ndarray | None, start_sec: float, gain: float) -> None:
        if clip is None:
            return
        s = int(round(max(0.0, start_sec) * SAMPLE_RATE))
        if s >= len(track):
            return
        e = min(s + len(clip), len(track))
        if e > s:
            track[s:e] += clip[: e - s] * gain

    def build_looped_bgm(bgm: np.ndarray, total_samples: int) -> np.ndarray:
        out = np.zeros((total_samples, 2), dtype=np.float32)
        cf = int(2.0 * SAMPLE_RATE)
        step = max(1, len(bgm) - cf)
        pos, first = 0, True
        fi = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, cf, dtype=np.float32)))[:, None]
        fo = 1.0 - fi
        while pos < total_samples:
            chunk = bgm.copy()
            if not first and len(chunk) > cf:
                chunk[:cf] *= fi
            if pos + len(chunk) < total_samples and len(chunk) > cf:
                chunk[-cf:] *= fo
            end = min(pos + len(chunk), total_samples)
            out[pos:end] += chunk[: end - pos]
            pos += step
            first = False
        return out

    global_segs = []
    cur = 0.0
    for idx, ts in enumerate(tl_segs):
        dur = float(ts["duration"])
        g_start = 0.0 if idx == 0 else round(cur - xfade, 3)
        g_end = round(g_start + dur, 3)
        mseg = seg_by_id[ts["id"]]
        global_segs.append({
            **ts,
            "badge": mseg.get("badge", ""),
            "show_badge": mseg.get("show_badge", mseg.get("key") not in ("intro", "team", "open_source_cta", "outro")),
            "captions": mseg.get("captions", []),
            "sfx_cues": mseg.get("sfx_cues", []),
            "global_start": g_start,
            "global_end": g_end,
            "xfade_offset": round(cur - xfade, 3) if idx > 0 else 0.0,
        })
        cur = g_end

    total_duration = global_segs[-1]["global_end"]
    total_samples = int(round(total_duration * SAMPLE_RATE))

    sfx_dir = audio_dir or (Path(os.environ["BGM_SFX_DIR"]) if os.environ.get("BGM_SFX_DIR") else None)
    sfx_map = {}
    bgm_arr = None
    if sfx_dir and sfx_dir.exists():
        sfx_map = {
            "click": load_wav_48k(sfx_dir / "click.wav"),
            "whoosh": load_wav_48k(sfx_dir / "whoosh_48k.wav") if (sfx_dir / "whoosh_48k.wav").exists() else load_wav_48k(sfx_dir / "whoosh.wav"),
            "hit": load_wav_48k(sfx_dir / "hit_48k.wav") if (sfx_dir / "hit_48k.wav").exists() else load_wav_48k(sfx_dir / "hit.wav"),
            "victory": load_wav_48k(sfx_dir / "sfx_victory.wav"),
        }
        bgm_arr = load_wav_48k(sfx_dir / "bgm_48k.wav") if (sfx_dir / "bgm_48k.wav").exists() else load_wav_48k(sfx_dir / "bgm.wav")

    vo_track = np.zeros((total_samples, 2), dtype=np.float32)
    sfx_track = np.zeros((total_samples, 2), dtype=np.float32)
    voice_active = np.zeros(total_samples, dtype=np.float32)

    for idx, gs in enumerate(global_segs):
        sid = gs["id"]
        g_start = gs["global_start"]
        vo_arr = load_wav_48k(vo_dir / f"{sid}.wav")
        if vo_arr is None:
            raise SystemExit(f"[ERROR] Thiếu tệp VO: {vo_dir / f'{sid}.wav'}")
        vo_start = g_start + float(gs.get("vo_offset_in_seg", 0.35))
        vo_dur = len(vo_arr) / float(SAMPLE_RATE)
        gs["vo_global_start"] = round(vo_start, 3)
        gs["vo_global_end"] = round(vo_start + vo_dur, 3)

        overlay(vo_track, vo_arr, vo_start, gain=1.06)
        p0 = max(0, int((vo_start - 0.16) * SAMPLE_RATE))
        p1 = min(total_samples, int((vo_start + vo_dur + 0.16) * SAMPLE_RATE))
        voice_active[p0:p1] = 1.0

        if idx > 0:
            overlay(sfx_track, sfx_map.get("whoosh"), max(0.0, g_start - 0.08), gain=0.18)
        for clk in gs.get("clicks", []):
            overlay(sfx_track, sfx_map.get("click"), g_start + float(clk["t"]), gain=0.38)
        for cue in gs.get("sfx_cues", []):
            overlay(sfx_track, sfx_map.get(cue.get("type", "")), g_start + float(cue.get("offset", 0.0)), gain=float(cue.get("gain", 0.16)))

    bgm_track = np.zeros((total_samples, 2), dtype=np.float32)
    if bgm_arr is not None:
        bgm_track = build_looped_bgm(bgm_arr, total_samples)
        target_gain = np.where(voice_active > 0.5, 0.105, 0.22).astype(np.float32)
        ksize = int(0.28 * SAMPLE_RATE)
        smooth_gain = np.convolve(target_gain, np.ones(ksize, dtype=np.float32) / ksize, mode="same")
        fi, fo = min(total_samples, int(0.8 * SAMPLE_RATE)), min(total_samples, int(2.8 * SAMPLE_RATE))
        smooth_gain[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
        smooth_gain[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
        bgm_track *= smooth_gain[:, None]

    master = vo_track + sfx_track + bgm_track
    peak = float(np.max(np.abs(master)))
    if peak > 0.94:
        master *= 0.94 / peak
    elif peak > 1e-4:
        master *= min(1.25, 0.92 / peak)

    out_wav = out_dir / "master_audio.wav"
    out_m4a = out_dir / "master_audio.m4a"
    pcm16 = np.clip(master * 32767.0, -32768.0, 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm16.tobytes())

    subprocess.run([ffmpeg_bin, "-y", "-i", str(out_wav), "-c:a", "aac", "-b:a", "192k", str(out_m4a)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    global_tl_out.parent.mkdir(parents=True, exist_ok=True)
    global_tl_out.write_text(
        json.dumps({"total_duration": round(total_duration, 3), "xfade_duration": xfade, "accent_color": manifest.get("accent_color", "#38bdf8"), "segments": global_segs}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[DONE] Master Audio 48kHz: {out_m4a} ({total_duration:.2f}s | BGM={'ON' if bgm_arr is not None else 'OFF'})")
    return 0


# =============================================================================
# Stage 4: Cinema FFmpeg Renderer (Cosine Zoom + xfade + ASS Subtitles & Badges)
# =============================================================================

def fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    hh, mm, ss = int(sec // 3600), int((sec % 3600) // 60), int(sec % 60)
    cs = min(99, int(round((sec - int(sec)) * 100)))
    return f"{hh}:{mm:02d}:{ss:02d}.{cs:02d}"


def hex_to_ass_bgr(hex_color: str) -> str:
    c = hex_color.lstrip("#")
    if len(c) != 6:
        return "&HF8BD38&"
    return f"&H{c[4:6].upper()}{c[2:4].upper()}{c[0:2].upper()}&"


def build_zoom_expr(zooms: list[dict], ramp: float = 0.55) -> tuple[str, str, str]:
    if not zooms:
        return "1", "0", "0"
    z_terms = []
    cx_expr, cy_expr = f"{W/2:.1f}", f"{H/2:.1f}"
    for zm in reversed(zooms):
        t0, t1 = float(zm["start"]), float(zm["end"])
        if t1 - t0 < 0.4:
            continue
        r = min(ramp, (t1 - t0) * 0.35)
        ds, cx, cy = float(zm["scale"]) - 1.0, float(zm["cx"]), float(zm["cy"])
        t_in, t_out, tvar = t0 + r, t1 - r, f"(on/{FPS})"
        ease_in = f"(0.5-0.5*cos(PI*({tvar}-{t0:.3f})/{r:.3f}))"
        ease_out = f"(0.5+0.5*cos(PI*({tvar}-{t_out:.3f})/{r:.3f}))"
        z_terms.append(
            f"if(between({tvar},{t0:.3f},{t_in:.3f}),{ds:.3f}*{ease_in},"
            f"if(between({tvar},{t_in:.3f},{t_out:.3f}),{ds:.3f},"
            f"if(between({tvar},{t_out:.3f},{t1:.3f}),{ds:.3f}*{ease_out},0)))"
        )
        cx_expr = f"if(between({tvar},{t0:.3f},{t1:.3f}),{cx:.1f},{cx_expr})"
        cy_expr = f"if(between({tvar},{t0:.3f},{t1:.3f}),{cy:.1f},{cy_expr})"
    if not z_terms:
        return "1", "0", "0"
    return "1+" + "+".join(z_terms), f"min(max(({cx_expr})-iw/zoom/2,0),iw-iw/zoom)", f"min(max(({cy_expr})-ih/zoom/2,0),ih-ih/zoom)"


def escape_ffmpeg_path(p: Path) -> str:
    return str(p.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def cmd_render_master(global_tl_path: Path, master_audio: Path, out_mp4: Path, work_dir: Path, font_name: str, ffmpeg_bin: str, ffprobe_bin: str) -> int:
    global_tl = json.loads(global_tl_path.read_text(encoding="utf-8"))
    segs = global_tl["segments"]
    xfade_dur = float(global_tl.get("xfade_duration", 0.45))
    ass_accent = hex_to_ass_bgr(global_tl.get("accent_color", "#38bdf8"))

    seg_dir = work_dir / "rendered_segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    seg_files: list[Path] = []
    for seg in segs:
        sid = seg["id"]
        dur = float(seg["duration"])
        out_seg = seg_dir / f"{sid}.mp4"
        zooms = seg.get("zooms", [])
        if seg.get("source_video"):
            z_expr, x_expr, y_expr = build_zoom_expr(zooms)
            vf = (
                f"fps={FPS},scale={W}:{H}:flags=lanczos,setsar=1,"
                f"tpad=stop_mode=clone:stop_duration=4.0,trim=0:{dur:.3f},setpts=PTS-STARTPTS,"
                f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d=1:s={W}x{H}:fps={FPS},format=yuv420p"
            )
            cmd = [ffmpeg_bin, "-y", "-ss", f"{float(seg.get('trim_start', 0.0)):.3f}", "-i", seg["source_video"], "-vf", vf, "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-r", str(FPS), "-t", f"{dur:.3f}", str(out_seg)]
        else:
            img_path = seg.get("source_image")
            if not img_path:
                raise SystemExit(f"[ERROR] Phân cảnh {sid} thiếu cả source_video lẫn source_image.")
            vf = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=#07122B,fps={FPS},format=yuv420p"
            cmd = [ffmpeg_bin, "-y", "-loop", "1", "-i", img_path, "-vf", vf, "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-r", str(FPS), "-t", f"{dur:.3f}", str(out_seg)]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        seg_files.append(out_seg)
        print(f"[OK] Rendered {out_seg.name} ({dur:.2f}s)")

    # Sinh ASS phụ đề tiếng Việt + thanh nhãn bước góc trên trái
    ass_path = work_dir / "overlays_and_subs.ass"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: BadgeStyle,{font_name},26,&H00FFFFFF,&H000000FF,&H22171B26,&H22171B26,-1,0,0,0,100,100,0.6,0,3,12,0,7,32,32,26,1
Style: SubStyle,{font_name},34,&H00FFFFFF,&H000000FF,&H28090D16,&H28090D16,-1,0,0,0,100,100,0.3,0,3,14,0,2,110,110,42,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for seg in segs:
        g_start, g_end = float(seg["global_start"]), float(seg["global_end"])
        vo_start, vo_end = float(seg["vo_global_start"]), float(seg["vo_global_end"])
        if seg.get("show_badge") and seg.get("badge"):
            b_start = fmt_ass_time(g_start + 0.25)
            b_end = fmt_ass_time(max(g_start + 0.8, g_end - 0.35))
            badge_txt = seg["badge"].replace("\n", " ")
            events.append(f"Dialogue: 2,{b_start},{b_end},BadgeStyle,,0,0,0,,{{\\fad(260,260)\\c{ass_accent}}}● {{\\c&HFFFFFF&}}{badge_txt}")

        caps = [c.strip() for c in seg.get("captions", []) if c.strip()]
        if caps:
            weights = [max(10, len(c)) for c in caps]
            tot_w = float(sum(weights))
            vo_span = max(1.0, vo_end - vo_start)
            cur_t = vo_start
            for i, (cap, w) in enumerate(zip(caps, weights)):
                seg_t = vo_span * (w / tot_w)
                c_start = fmt_ass_time(cur_t)
                c_end = fmt_ass_time(vo_end if i == len(caps) - 1 else cur_t + seg_t)
                events.append(f"Dialogue: 1,{c_start},{c_end},SubStyle,,0,0,0,,{{\\fad(180,180)}}{cap}")
                cur_t += seg_t
    ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")

    # Ghép xfade + ASS + Master Audio
    inputs = []
    for sf in seg_files:
        inputs.extend(["-i", str(sf)])
    audio_idx = len(seg_files)
    inputs.extend(["-i", str(master_audio)])

    filter_parts = [f"[{i}:v]settb=AVTB,fps={FPS},format=yuv420p[v{i}]" for i in range(len(seg_files))]
    actual_durs = [probe_media(sf, ffprobe_bin)["format_duration_s"] for sf in seg_files]
    prev_lbl, acc_dur = "v0", actual_durs[0]
    for i in range(1, len(seg_files)):
        offset = round(max(0.1, acc_dur - xfade_dur), 3)
        out_lbl = f"xf{i}"
        filter_parts.append(f"[{prev_lbl}][v{i}]xfade=transition=fade:duration={xfade_dur:.3f}:offset={offset:.3f}[{out_lbl}]")
        prev_lbl = out_lbl
        acc_dur = offset + actual_durs[i]

    ass_esc = escape_ffmpeg_path(ass_path)
    filter_parts.append(f"[{prev_lbl}]ass=filename='{ass_esc}'[vfinal]")

    cmd = [
        ffmpeg_bin, "-y", *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vfinal]", "-map", f"{audio_idx}:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "copy", "-movflags", "+faststart", "-shortest",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return cmd_verify(out_mp4, 0.05, ffprobe_bin)


# =============================================================================
# Quick helpers (compose-scene, concat, verify, frames)
# =============================================================================

def cmd_compose_scene(image: Path, audio: Path, out: Path, fps: int, zoom: float, loudnorm: bool, ffmpeg_bin: str, ffprobe_bin: str) -> int:
    info = probe_media(audio, ffprobe_bin)
    dur = info["audio"]["duration_s"] if info["audio"] else info["format_duration_s"]
    if dur <= 0.1:
        raise SystemExit(f"[ERROR] Tệp âm thanh không hợp lệ hoặc quá ngắn: {audio}")
    total_frames = max(1, int(round(dur * fps)))
    out.parent.mkdir(parents=True, exist_ok=True)
    base_scale = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=#0B0F19"
    if zoom > 1.001:
        step = (zoom - 1.0) / total_frames
        vf = f"{base_scale},scale=3840:2160,zoompan=z='min(zoom+{step:.6f},{zoom:.4f})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s={W}x{H}:fps={fps},format=yuv420p"
    else:
        vf = f"{base_scale},fps={fps},format=yuv420p"
    af = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000" if loudnorm else "aresample=48000"
    subprocess.run(
        [ffmpeg_bin, "-y", "-loop", "1", "-i", str(image), "-i", str(audio), "-vf", vf, "-af", af, "-t", f"{dur:.3f}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", "-shortest", str(out)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    res = probe_media(out, ffprobe_bin)
    print(f"[OK] {out.name} | {res['format_duration_s']}s | ΔA/V={res['av_delta_s']}s | {res['size_mb']} MB")
    return 0


def cmd_concat(segments: list[Path], out: Path, ffmpeg_bin: str, ffprobe_bin: str) -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
        for seg in segments:
            safe = str(seg.resolve()).replace("'", "'\\''")
            tf.write(f"file '{safe}'\n")
        list_path = Path(tf.name)
    try:
        subprocess.run([ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", str(list_path), "-c", "copy", "-movflags", "+faststart", str(out)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    finally:
        list_path.unlink(missing_ok=True)
    res = probe_media(out, ffprobe_bin)
    print(f"[OK] Đã nối {len(segments)} phân cảnh -> {out} ({res['format_duration_s']}s | {res['size_mb']} MB | ΔA/V={res['av_delta_s']}s)")
    return 0


def cmd_verify(video: Path, max_av_delta: float, ffprobe_bin: str) -> int:
    info = probe_media(video, ffprobe_bin)
    v, a = info["video"], info["audio"]
    failures = []
    if not v:
        failures.append("Thiếu luồng video")
    else:
        if (v["width"], v["height"]) != (W, H):
            failures.append(f"Độ phân giải {v['width']}x{v['height']} != 1920x1080")
        if abs(v["fps"] - 30.0) > 0.5:
            failures.append(f"FPS {v['fps']} != 30")
    if not a:
        failures.append("Thiếu luồng âm thanh")
    elif a["sample_rate"] != SAMPLE_RATE:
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
    dur = probe_media(video, ffprobe_bin)["format_duration_s"]
    if dur <= 0:
        raise SystemExit("[ERROR] Không đọc được thời lượng video.")
    out_dir.mkdir(parents=True, exist_ok=True)
    ratios = [0.05 + i * (0.90 / max(1, count - 1)) for i in range(count)] if count > 1 else [0.5]
    for idx, r in enumerate(ratios, 1):
        out_png = out_dir / f"qa_frame_{idx:02d}.png"
        subprocess.run([ffmpeg_bin, "-y", "-ss", f"{dur * r:.2f}", "-i", str(video), "-frames:v", "1", str(out_png)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    print(f"[OK] Đã trích {count} khung hình QA tại: {out_dir}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Bộ công cụ dựng Video Demo Full HD chuẩn Cinema (Audio-First + 3-Track Mix + ASS).")
    parser.add_argument("--ffmpeg", default=None)
    parser.add_argument("--ffprobe", default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pr = sub.add_parser("probe"); p_pr.add_argument("media", type=Path)

    p_vo = sub.add_parser("gen-vo")
    p_vo.add_argument("manifest", type=Path)
    p_vo.add_argument("--out-dir", type=Path, required=True)
    p_vo.add_argument("--engine", choices=["vieneu", "edge"], default="edge")
    p_vo.add_argument("--voice", default=None)

    p_mx = sub.add_parser("mix-master")
    p_mx.add_argument("manifest", type=Path)
    p_mx.add_argument("--timeline", type=Path, required=True)
    p_mx.add_argument("--vo-dir", type=Path, required=True)
    p_mx.add_argument("--out-dir", type=Path, required=True)
    p_mx.add_argument("--global-timeline", type=Path, required=True)
    p_mx.add_argument("--audio-dir", type=Path, default=None)

    p_rm = sub.add_parser("render-master")
    p_rm.add_argument("global_timeline", type=Path)
    p_rm.add_argument("--master-audio", type=Path, required=True)
    p_rm.add_argument("--out", type=Path, required=True)
    p_rm.add_argument("--work-dir", type=Path, required=True)
    p_rm.add_argument("--font", default="Segoe UI")

    p_cs = sub.add_parser("compose-scene")
    p_cs.add_argument("--image", type=Path, required=True)
    p_cs.add_argument("--audio", type=Path, required=True)
    p_cs.add_argument("--out", type=Path, required=True)
    p_cs.add_argument("--fps", type=int, default=30)
    p_cs.add_argument("--zoom", type=float, default=1.0)
    p_cs.add_argument("--no-loudnorm", action="store_true")

    p_cc = sub.add_parser("concat"); p_cc.add_argument("--out", type=Path, required=True); p_cc.add_argument("segments", nargs="+", type=Path)
    p_vf = sub.add_parser("verify"); p_vf.add_argument("video", type=Path); p_vf.add_argument("--max-av-delta", type=float, default=0.05)
    p_fr = sub.add_parser("frames"); p_fr.add_argument("video", type=Path); p_fr.add_argument("out_dir", type=Path); p_fr.add_argument("--count", type=int, default=6)

    args = parser.parse_args()
    ffprobe_bin = resolve_bin("ffprobe", "FFPROBE_PATH", args.ffprobe)
    if args.cmd == "probe":
        print(json.dumps(probe_media(args.media, ffprobe_bin), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "verify":
        return cmd_verify(args.video, args.max_av_delta, ffprobe_bin)

    ffmpeg_bin = resolve_bin("ffmpeg", "FFMPEG_PATH", args.ffmpeg)
    if args.cmd == "gen-vo":
        return cmd_gen_vo(args.manifest, args.out_dir, args.engine, args.voice, ffmpeg_bin)
    if args.cmd == "mix-master":
        return cmd_mix_master(args.manifest, args.timeline, args.vo_dir, args.out_dir, args.global_timeline, args.audio_dir, ffmpeg_bin)
    if args.cmd == "render-master":
        return cmd_render_master(args.global_timeline, args.master_audio, args.out, args.work_dir, args.font, ffmpeg_bin, ffprobe_bin)
    if args.cmd == "compose-scene":
        return cmd_compose_scene(args.image, args.audio, args.out, args.fps, args.zoom, not args.no_loudnorm, ffmpeg_bin, ffprobe_bin)
    if args.cmd == "concat":
        return cmd_concat(args.segments, args.out, ffmpeg_bin, ffprobe_bin)
    if args.cmd == "frames":
        return cmd_frames(args.video, args.out_dir, args.count, ffmpeg_bin, ffprobe_bin)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
