---
name: Slide-Video
description: Quy trình chuẩn dựng Slide bảo vệ (.pptx nhân bản giữ nguyên thiết kế mẫu gốc hoặc tạo mới 16:9) và dựng Video Demo Full HD 1080p 30fps có thuyết minh TTS 48kHz khớp hình-tiếng (A/V Sync <= 0.05s), tái sử dụng cho mọi dự án phần mềm và đồ án.
argument-hint: "[slide|video|both] [duong-dan-du-an]"
user-invocable: true
---

# KỸ NĂNG: DỰNG SLIDE BẢO VỆ & VIDEO DEMO FULL HD (`Slide-Video`)

Kỹ năng **Slide-Video** chuẩn hóa quy trình sản xuất **bộ Slide thuyết trình (`.pptx`)** và **Video Demo Full HD (`1920×1080 @ 30fps`, âm thanh `48kHz`)** tái sử dụng cho nhiều dự án khác nhau (đồ án cơ sở ngành, đồ án tốt nghiệp, sản phẩm phần mềm, dự án mã nguồn mở).

---

## 0. NGUYÊN TẮC CỐT LÕI (BẮT BUỘC TUÂN THỦ)

1. **Giữ đúng thiết kế file mẫu `.pptx` (Clone-in-Place):** Khi người dùng đưa file `.pptx` mẫu, **tuyệt đối không vẽ lại slide mới từ đầu**. Phải mở trực tiếp file mẫu bằng `python-pptx`, giữ nguyên nền, bảng màu, font chữ, đồ họa vector và thẻ bố cục; chỉ thay chữ bằng `set_text_keep_style()` và thay ảnh đúng tỷ lệ bằng `replace_shape_with_image()`.
2. **Audio-First cho Video (Chống lệch tiếng–hình):** Luôn sinh toàn bộ tệp âm thanh thuyết minh từng phân cảnh trước, đo thời lượng thật bằng `ffprobe` (`video_tools.py probe`), rồi mới dựng hình khớp chính xác tới từng mili giây. **Không bao giờ ước lượng thời lượng bằng cách đếm số từ.**
3. **Kiểm chứng thị giác bắt buộc (Visual QA):** Sau khi xuất `.pptx` hoặc `.mp4`, bắt buộc xuất ảnh xem trước (`slide_tools.py preview` / `video_tools.py frames`) và mở ảnh kiểm tra trực tiếp trước khi bàn giao (không tràn chữ, không sót tên dự án cũ, không méo ảnh, không khung đen).
4. **Zero Trust & Tái sử dụng đa dự án:** Không ghi cứng đường dẫn máy cá nhân (`C:\Users\...`, `G:\...`) hay API key trong script dựng slide/video. Truyền đường dẫn qua tham số CLI hoặc biến môi trường (`FFMPEG_PATH`, `VIENEU_REPO`, `VIENEU_PYTHON`); thêm tệp đầu ra nặng (`*.pptx`, `*.mp4`) vào `.gitignore` nếu không cần lưu trên Git.

---

## 1. CHỐT PHẠM VI NHANH TRƯỚC KHI LÀM

Nếu yêu cầu chưa nêu rõ, hỏi ngắn gọn (ưu tiên Form chọn nhiều phương án khi đang ở `/plan`):
- **Đầu ra:** Chỉ Slide `.pptx`, chỉ Video `.mp4`, hay trọn bộ cả Slide + Video.
- **Mẫu thiết kế Slide:** Đường dẫn file `.pptx` mẫu (nếu có) và mục tiêu thời lượng thuyết trình (mặc định 12–15 slide cho 7–10 phút).
- **Kịch bản & Giọng đọc Video:** Độ dài mục tiêu (mặc định 3–5 phút), động cơ giọng đọc (VieNeu-TTS 48kHz cục bộ / Edge-TTS / giọng thu sẵn), có phân cảnh kêu gọi đóng góp GitHub + QR Code hay không.

Xem khung dàn ý chuẩn 15 slide và 10–13 phân cảnh video tại [references/slide-video-blueprint.md](./references/slide-video-blueprint.md).

---

## 2. QUY TRÌNH DỰNG SLIDE BẢO VỆ (5 BƯỚC)

```
[1. SOI SHAPE MẪU] ──▶ [2. CHỐT DÀN Ý] ──▶ [3. TẠO ẢNH & QR] ──▶ [4. NHÂN BẢN PPTX] ──▶ [5. PREVIEW & QA]
  slide_tools inspect    12–15 slide         UI thật, UML, QR     set_text + replace      Xuất PNG nhìn thật
```

1. **Soi cấu trúc file mẫu `.pptx`:**
   ```powershell
   python "<skill-dir>/scripts/slide_tools.py" inspect "<template.pptx>"
   ```
   Ghi lại `slide_idx` cần giữ (xóa slide thừa từ cuối lên đầu bằng `delete_slide()`), `shape_idx` chứa tiêu đề, nội dung và vùng đặt ảnh.
2. **Chuẩn bị tư liệu sạch:**
   - Chụp ảnh giao diện thật Full HD (`1920×1080`) không dính lỗi UI, không lộ thông tin cá nhân/API key.
   - Sơ đồ kiến trúc/UML nền trắng rõ nét (`>= 220 DPI`) và biểu đồ đo thực nghiệm (`300 DPI`).
   - Nếu có link GitHub hoặc link Demo, tạo ảnh mã QR sắc nét:
     ```powershell
     python "<skill-dir>/scripts/slide_tools.py" qr "https://github.com/<org>/<repo>" "<out/qr.png>"
     ```
3. **Nhân bản và điền nội dung bằng hàm dùng lại trong `scripts/slide_tools.py`:**
   - Import trực tiếp `delete_slide`, `remove_shape`, `set_text_keep_style`, `replace_shape_with_image`.
   - Rút gọn chữ trên mỗi slide (tối đa 35–50 từ/slide, gạch đầu dòng ngắn 8–14 từ, không chép nguyên đoạn văn dài từ báo cáo).
   - Loại bỏ toàn bộ văn bản/logo còn sót của dự án mẫu cũ.
4. **Kiểm định thị giác bắt buộc:**
   ```powershell
   python "<skill-dir>/scripts/slide_tools.py" preview "<output.pptx>" "<preview_dir>"
   ```
   Mở các ảnh PNG đại diện (Slide bìa, Slide nội dung nhiều chữ nhất, Slide nhiều ảnh nhất, Slide QR/Kết thúc) để kiểm tra không chồng chữ, không cắt ảnh, không lệch khung.

---

## 3. QUY TRÌNH DỰNG VIDEO DEMO FULL HD (6 BƯỚC)

```
[1. KỊCH BẢN & TTS] ──▶ [2. ĐO FFPROBE] ──▶ [3. TẠO VISUAL 1080p] ──▶ [4. GHÉP PHÂN CẢNH] ──▶ [5. NỐI VIDEO] ──▶ [6. VERIFY & QA]
  Lời bình ngắn 48kHz     Khóa dur_sec        UI thật / HTML slide      compose-scene          concat MP4        Δ A/V <= 0.05s
```

1. **Soạn kịch bản phân cảnh (`.json`) & tạo giọng đọc 48kHz:**
   - Chia video thành 8–14 phân cảnh ngắn (mỗi cảnh 12–30 giây), mỗi câu thuyết minh 12–22 từ, tự nhiên như sinh viên trình bày demo.
   - Phiên âm trước các thuật ngữ viết tắt tiếng Anh cho TTS tiếng Việt (tham khảo bảng phiên âm trong [references/slide-video-blueprint.md](./references/slide-video-blueprint.md)).
   - **Lưu ý quan trọng khi chạy VieNeu-TTS cục bộ:** luôn đặt biến môi trường `HF_HUB_OFFLINE=1` và `TRANSFORMERS_OFFLINE=1` trước khi gọi Python để tránh treo do tự động gọi HEAD request lên HuggingFace.
2. **Đo thời lượng thật của từng tệp âm thanh:**
   ```powershell
   python "<skill-dir>/scripts/video_tools.py" probe "<seg_01.wav>"
   ```
3. **Tạo hình ảnh/đoạn quay Full HD (`1920×1080`) cho từng phân cảnh:**
   - Cảnh chào mừng, giới thiệu thành viên, thống kê số liệu, mời gọi đóng góp mã nguồn mở (QR Code), Outro: render bằng HTML/CSS + Playwright ở đúng khung `1920×1080` để chữ tiếng Việt sắc nét tuyệt đối.
   - Cảnh demo chức năng: dùng ảnh chụp thật hoặc video quay thao tác thật trên ứng dụng đang chạy.
4. **Ghép từng phân cảnh chuẩn Full HD 30fps + 48kHz AAC:**
   ```powershell
   python "<skill-dir>/scripts/video_tools.py" compose-scene --image "<seg_01.png>" --audio "<seg_01.wav>" --out "<seg_01.mp4>" --zoom 1.03
   ```
   - Tự khóa đúng thời lượng theo audio, chuẩn hóa định dạng `H.264 (yuv420p)`, `30fps`, âm thanh `AAC 48000 Hz stereo 192 kbps` và tự động cân bằng âm lượng (`loudnorm`).
5. **Nối toàn bộ phân cảnh thành tệp cuối:**
   ```powershell
   python "<skill-dir>/scripts/video_tools.py" concat --out "<final_demo_1080p.mp4>" "<seg_01.mp4>" "<seg_02.mp4>" ...
   ```
6. **Kiểm định kỹ thuật & khung hình bắt buộc:**
   ```powershell
   python "<skill-dir>/scripts/video_tools.py" verify "<final_demo_1080p.mp4>"
   python "<skill-dir>/scripts/video_tools.py" frames "<final_demo_1080p.mp4>" "<qa_frames_dir>" --count 5
   ```
   - Bắt buộc đạt: `1920×1080`, `30 fps`, `48000 Hz`, **`|video_dur - audio_dur| <= 0.05s`** (`[PASS]`).
   - Mở các ảnh trong `<qa_frames_dir>` kiểm tra trực tiếp trước khi bàn giao.

---

## 4. PHỤ THUỘC & MÔI TRƯỜNG

- **Slide (`.pptx`):** Python 3.10+, `python-pptx`, `Pillow`, tùy chọn `qrcode` (tạo QR Code) và `pywin32` (hoặc LibreOffice `soffice`) để xuất PNG kiểm tra.
- **Video (`.mp4`):** `ffmpeg` và `ffprobe` trong `PATH` (hoặc truyền qua `--ffmpeg` / biến môi trường `FFMPEG_PATH`, `FFPROBE_PATH`).
