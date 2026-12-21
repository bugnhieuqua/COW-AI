---
name: Slide-Video
description: Quy trình chuẩn dựng Slide bảo vệ (.pptx nhân bản giữ nguyên thiết kế mẫu gốc hoặc tạo mới 16:9) và dựng Video Demo Full HD 1080p 30fps có đủ Intro chào mừng, Giới thiệu thành viên, Tổng quan kiến trúc, Demo trực tiếp từng chức năng, Mời gọi đóng góp QR GitHub, Outro tổng kết, phụ đề ASS, nhạc nền Auto-Ducking và thuyết minh TTS 48kHz khớp hình-tiếng (A/V Sync <= 0.05s).
argument-hint: "[slide|video|both] [duong-dan-du-an]"
user-invocable: true
---

# KỸ NĂNG: DỰNG SLIDE BẢO VỆ & VIDEO DEMO FULL HD (`Slide-Video`)

Kỹ năng **Slide-Video** chuẩn hóa trọn bộ quy trình sản xuất **Slide bảo vệ (`.pptx`)** và **Video Demo Full HD (`1920×1080 @ 30fps`, `48kHz Stereo`)** tái sử dụng cho mọi dự án phần mềm và đồ án (đồ án cơ sở ngành, đồ án tốt nghiệp, sản phẩm khởi nghiệp, dự án mã nguồn mở).

---

## 0. NGUYÊN TẮC BẮT BUỘC (KHÔNG ĐƯỢC VI PHẠM)

1. **Video Demo BẮT BUỘC đủ 6 khối nội dung (Cấm cắt bỏ phần Mở đầu / Tổng quan / Thành viên / Kết thúc):**
   Mọi video demo sản phẩm/đồ án dựng bằng skill này **phải có đầy đủ 6 khối** (trừ khi người dùng ghi rõ bỏ khối nào):
   - **Khối 1 — Intro chào mừng (`intro`):** Tên sản phẩm, tên đề tài, trường/khoa/đơn vị, GVHD (nếu là đồ án), câu mô tả giá trị tổng quan.
   - **Khối 2 — Giới thiệu thành viên / đội ngũ (`team`):** Giới thiệu ngắn gọn **Họ tên** từng thành viên (không dài dòng liệt kê mô tả công việc chi tiết từng người; giữ thời lượng gọn ~5–10 giây).
   - **Khối 3 — Giới thiệu tổng quan & Kiến trúc (`overview`):** Bài toán thực tế đặt ra, giải pháp tổng quan, ngăn xếp công nghệ & sơ đồ kiến trúc.
   - **Khối 4 — Demo sơ qua từng chức năng chính (`demo_01`..`demo_N`):** Quay trực tiếp trên ứng dụng đang chạy bằng Playwright (`1920×1080`) hoặc dùng ảnh chụp giao diện thật Full HD kèm zoom mượt vào vùng thao tác, có thanh nhãn bước (`Step Badge`) ở góc trên trái và phụ đề tiếng Việt.
   - **Khối 5 — Kết quả thực nghiệm & Mời gọi đóng góp Mã nguồn mở (`open_source_cta`):** Số liệu đo kiểm thật + giấy phép + **Mã QR GitHub/Demo** lớn dễ quét + các hạng mục mời cộng đồng đóng góp.
   - **Khối 6 — Tổng kết & Outro cảm ơn (`outro`):** 4 chỉ số tổng kết (KPI cards), link dự án/QR và lời cảm ơn Hội đồng / người xem.
2. **Slide `.pptx` Clone-in-Place:** Khi người dùng cung cấp file `.pptx` mẫu, **tuyệt đối không vẽ lại slide mới từ đầu**. Mở trực tiếp file mẫu, giữ nguyên nền, bảng màu, font, hình đồ họa vector; chỉ thay chữ bằng `set_text_keep_style()` và thay ảnh đúng tỷ lệ bằng `replace_shape_with_image()`.
3. **Audio-First (Khớp hình–tiếng tuyệt đối `Δ <= 0.05s`):** Luôn sinh toàn bộ tệp âm thanh thuyết minh 48kHz trước (`gen-vo`), đo thời lượng thật từ `vo_durations.json`, rồi mới quay/render từng phân cảnh khớp đúng độ dài âm thanh + biên đệm chuyển cảnh (`xfade 0.45s`).
4. **Kiểm chứng thị giác bắt buộc (Visual QA):** Phải chạy `slide_tools.py preview` (cho `.pptx`) và `video_tools.py verify` + `video_tools.py frames` (cho `.mp4`), mở xem trực tiếp ảnh đầu ra để kiểm tra không lỗi font tiếng Việt, không chồng chữ, không khung đen, không sót tên dự án cũ.
5. **Zero Trust & Không đường dẫn cứng:** Không ghi cứng đường dẫn máy cá nhân (`C:\Users\...`, `G:\...`) hay API key vào script/tài liệu chia sẻ; dùng tham số CLI hoặc biến môi trường (`FFMPEG_PATH`, `FFPROBE_PATH`, `VIENEU_SRC_DIR`, `BGM_SFX_DIR`).

---

## 1. CHỐT THÔNG TIN DỰ ÁN TRƯỚC KHI CHẠY

Trước khi sinh kịch bản, thu thập nhanh (nếu đang ở `/plan`, dùng Form `ask_question` để người dùng chọn):
- **Đầu ra:** Chỉ Slide (`.pptx`), chỉ Video (`.mp4`), hay trọn bộ cả hai.
- **Hồ sơ dự án:** Tên dự án, tên đề tài/mô tả ngắn, trường/khoa/đơn vị, GVHD, danh sách thành viên + vai trò, link GitHub/Demo (để sinh QR), các chỉ số tổng kết nổi bật.
- **Danh sách 4–8 chức năng chính cần demo sơ qua:** URL ứng dụng đang chạy (nếu quay live Playwright) hoặc thư mục ảnh chụp giao diện Full HD.
- **Mẫu Slide & Giọng đọc Video:** File `.pptx` mẫu (nếu có); giọng đọc ưu tiên (`VieNeu-TTS 48kHz` offline / `edge-tts` / file WAV sẵn) và có trộn nhạc nền BGM Auto-Ducking + SFX chuyển cảnh hay không.

---

## 2. QUY TRÌNH DỰNG VIDEO DEMO FULL HD CHUẨN CINEMA (6 BƯỚC)

```
[1. MANIFEST 6 KHỐI] ─▶ [2. VOICEOVER 48kHz] ─▶ [3. RENDER CARDS & DEMO] ─▶ [4. MIX 3-TRACK AUDIO] ─▶ [5. FFMPEG CINEMA RENDER] ─▶ [6. VERIFY & QA]
 script_manifest.json    video_tools gen-vo      render_cards + Playwright    VO + SFX + BGM Ducking   xfade + Zoom + ASS Subs     Δ<=0.05s + frames
```

### Bước 1 — Tạo `script_manifest.json` đủ 6 khối (tối thiểu 8–13 phân cảnh)
Sao chép mẫu [templates/script_manifest.example.json](./templates/script_manifest.example.json) vào thư mục làm việc của dự án (ví dụ `<project>/video_studio/script_manifest.json`) và điền đủ:
- `meta`: thông tin dự án, nhóm, GVHD, repo GitHub, 4 chỉ số KPI, danh sách thành viên, 4 hạng mục đóng góp.
- `segments`: đầy đủ `intro`, `team`, `overview`, các phân cảnh `demo_*`, `open_source_cta`, `outro`. Mỗi phân cảnh gồm `id`, `key`, `badge`, `tts_text` (phiên âm tiếng Việt cho TTS), `captions` (2–3 câu phụ đề chuẩn kỹ thuật), `sfx_cues`, và `card` (hoặc nguồn quay demo).
- Tham khảo dàn ý & bảng phiên âm tiếng Việt tại [references/slide-video-blueprint.md](./references/slide-video-blueprint.md).

### Bước 2 — Sinh toàn bộ Voiceover 48kHz (`gen-vo`)
```powershell
python "<skill-dir>/scripts/video_tools.py" gen-vo "<work_dir>/script_manifest.json" --out-dir "<work_dir>/assets/vo" --engine vieneu
```
- Hỗ trợ `--engine vieneu` (tự bật `HF_HUB_OFFLINE=1` & `TRANSFORMERS_OFFLINE=1`, cắt khoảng lặng `silenceremove`, lọc ồn `highpass=f=70`, chuẩn hóa `48000 Hz stereo`) hoặc `--engine edge` (`edge-tts` miễn phí nếu máy không có VieNeu-TTS).
- Sinh ra `vo_durations.json` làm nguồn thời lượng chuẩn cho toàn bộ các bước sau.

### Bước 3 — Dựng hình ảnh / clip 1920×1080 cho đủ 6 khối (`render_cards.py` + Demo thật)
1. **Tự động dựng các thẻ đồ họa Full HD (`intro`, `team`, `overview`, `demo_slide`, `open_source_cta` kèm QR Code, `outro`):**
   ```powershell
   python "<skill-dir>/scripts/render_cards.py" "<work_dir>/script_manifest.json" --vo-durations "<work_dir>/assets/vo/vo_durations.json" --out-dir "<work_dir>/raw_captures" --timeline-out "<work_dir>/timeline_events.json"
   ```
   - Tự động sinh QR Code từ `meta.github_url`, render từng cảnh bằng Playwright ở đúng khung `1920×1080` có hiệu ứng mượt và tự ghi sẵn `timeline_events.json`.
2. **Với các phân cảnh quay trực tiếp ứng dụng (`demo_*` có URL chạy live):**
   - Quay bằng Playwright (`viewport=1920x1080`, `record_video_dir`) thao tác thật trên app và cập nhật đường dẫn `source_video`, `trim_start`, `clicks`, `zooms` vào `timeline_events.json` (hoặc đặt ảnh chụp Full HD `image_path` trong `card` để `render_cards.py` tự dựng hiệu ứng Ken Burns + badge trạng thái).

### Bước 4 — Trộn Master Audio 3 Track 48kHz (`mix-master`)
```powershell
python "<skill-dir>/scripts/video_tools.py" mix-master "<work_dir>/script_manifest.json" --timeline "<work_dir>/timeline_events.json" --vo-dir "<work_dir>/assets/vo" --out-dir "<work_dir>/assets" --global-timeline "<work_dir>/global_timeline.json"
```
- Tùy chọn thêm `--audio-dir "<thu-muc-bgm-sfx>"` (chứa `bgm_48k.wav`, `whoosh_48k.wav`, `click.wav`, `hit_48k.wav`, `sfx_victory.wav` — nếu thiếu tệp nào sẽ tự bỏ qua an toàn, không báo lỗi).
- Tự tính lịch trình toàn cục sau `xfade 0.45s`, đặt **Auto-Ducking** cho nhạc nền (`0.105` khi đang đọc lời bình, `0.22` khi nghỉ), chuẩn hóa đỉnh âm thanh (`-0.5 dBFS`) và xuất `master_audio.m4a` + `global_timeline.json`.

### Bước 5 — Dựng Video Cinema Full HD bằng FFmpeg (`render-master`)
```powershell
python "<skill-dir>/scripts/video_tools.py" render-master "<work_dir>/global_timeline.json" --master-audio "<work_dir>/assets/master_audio.m4a" --out "<deliver_dir>/Demo_FullHD.mp4" --work-dir "<work_dir>"
```
- Tự động xử lý cả đầu vào là video (`.webm`/`.mp4`) lẫn ảnh tĩnh (`.png`/`.jpg`).
- Áp dụng **Smooth Cosine Eased Camera Zoom/Pan**, chuyển cảnh **`xfade` `0.45s`**, tự sinh **phụ đề tiếng Việt + thanh nhãn bước góc trên trái (`Step Badge`) định dạng ASS** (`overlays_and_subs.ass`) và ghép `master_audio.m4a` thành tệp H.264 `yuv420p` `+faststart`.

### Bước 6 — Kiểm định kỹ thuật & Thị giác bắt buộc (`verify` + `frames`)
```powershell
python "<skill-dir>/scripts/video_tools.py" verify "<deliver_dir>/Demo_FullHD.mp4"
python "<skill-dir>/scripts/video_tools.py" frames "<deliver_dir>/Demo_FullHD.mp4" "<work_dir>/qa_frames" --count 6
```
- Yêu cầu đạt `[PASS]`: `1920×1080`, `30 fps`, `48000 Hz`, **`Δ A/V <= 0.05s`**.
- Bắt buộc mở xem các ảnh trong `qa_frames/` (Intro, Team, Demo, QR CTA, Outro) trước khi báo hoàn thành.

---

## 3. QUY TRÌNH DỰNG SLIDE BẢO VỆ (5 BƯỚC)

```
[1. SOI SHAPE MẪU] ──▶ [2. CHỐT DÀN Ý 15 SLIDE] ──▶ [3. TẠO ẢNH & QR] ──▶ [4. NHÂN BẢN PPTX] ──▶ [5. PREVIEW & QA]
```

1. **Soi mẫu `.pptx`:** `python "<skill-dir>/scripts/slide_tools.py" inspect "<template.pptx>"`
2. **Tạo mã QR (nếu có repo/demo):** `python "<skill-dir>/scripts/slide_tools.py" qr "<url>" "<out/qr.png>"`
3. **Nhân bản giữ nguyên thiết kế:** Import `delete_slide`, `remove_shape`, `set_text_keep_style`, `replace_shape_with_image` từ `scripts/slide_tools.py`. Giữ mỗi slide gọn <= 45 từ, không để sót chữ/logo của dự án mẫu.
4. **Xuất ảnh kiểm tra thị giác:** `python "<skill-dir>/scripts/slide_tools.py" preview "<output.pptx>" "<preview_dir>"` và mở xem trực tiếp các slide đại diện.

---

## 4. PHỤ THUỘC & BIẾN MÔI TRƯỜNG

- **Bắt buộc:** Python 3.10+, `ffmpeg` & `ffprobe` (trong `PATH` hoặc `FFMPEG_PATH` / `FFPROBE_PATH`).
- **Dựng thẻ 1080p & quay demo:** `playwright`, `Pillow`, `qrcode[pil]`, `numpy`.
- **Slide `.pptx`:** `python-pptx`, tùy chọn `pywin32` hoặc LibreOffice `soffice` cho `preview`.
- **Giọng đọc TTS:** `VIENEU_SRC_DIR` (VieNeu-TTS 48kHz cục bộ) hoặc gói `edge-tts`.
