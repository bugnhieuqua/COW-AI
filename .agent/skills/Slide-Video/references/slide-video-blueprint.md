# Khung dàn ý chuẩn Slide bảo vệ & Video Demo Full HD

## 1. Dàn ý chuẩn 15 Slide bảo vệ đồ án (7–10 phút)

| Slide | Mục tiêu | Nội dung gọn (<= 45 từ) | Hình ảnh đề xuất |
| :---: | :--- | :--- | :--- |
| **01** | Trang bìa | Tên đề tài, tên sản phẩm, nhóm thực hiện, lớp/khoa, GVHD, thời gian | Logo dự án + phong cách mẫu gốc |
| **02** | Giới thiệu nhóm | Chỉ nêu gọn Họ tên từng thành viên và GVHD (không dài dòng) | Thẻ tên thành viên gọn đẹp |
| **03** | Đặt vấn đề | 3–4 hạn chế thực tế của giải pháp hiện có | Biểu tượng/thẻ trực quan ngắn |
| **04** | Mục tiêu & Giải pháp | Mục tiêu cốt lõi sản phẩm giải quyết | Sơ đồ tóm tắt 1 nhìn |
| **05** | So sánh giải pháp | Bảng 4–5 tiêu chí so với công cụ phổ biến | Bảng gọn ít chữ, tô nổi cột dự án |
| **06** | Kiến trúc tổng thể | Tầng Frontend, Backend, CSDL, dịch vụ phụ trợ | Sơ đồ C4 / Component nền trắng |
| **07** | Phân tích chức năng | Các nhóm tác nhân và ca sử dụng chính | Sơ đồ Use Case (UML 2.5) |
| **08** | Cơ sở dữ liệu | Các bảng chính và quan hệ dữ liệu | Sơ đồ ERD rõ nét |
| **09** | Demo nhóm chức năng 1 | 3–4 điểm mạnh nổi bật nhất của giao diện chính | Ghép 2–4 ảnh chụp UI thật |
| **10** | Demo tính năng trọng tâm | Luồng nghiệp vụ khó/giá trị nhất của đề tài | 1 ảnh Full HD to, rõ chữ |
| **11** | Demo nhóm tính năng mở rộng | Các tiện ích bổ trợ hoàn thiện sản phẩm | Ghép 2–4 ảnh chụp UI thật |
| **12** | Kiểm thử & Hiệu năng | Tỷ lệ pass test, tốc độ thực đo trên máy thật | Biểu đồ thực nghiệm 300 DPI |
| **13** | Bảo mật & An toàn | Các lớp bảo vệ chính (Auth, OWASP, Zero Trust...) | Bảng/biểu đồ ngắn gọn |
| **14** | Mã nguồn mở & Đóng góp | Giấy phép (Apache 2.0/MIT), hướng phát triển, lời mời tham gia | Mã QR GitHub + link repo ngắn |
| **15** | Kết thúc & Cảm ơn | Lời cảm ơn Hội đồng, thông tin liên hệ / QR truy cập nhanh | Mã QR + lời chào Q&A |

---

## 2. Dàn ý chuẩn 10–13 phân cảnh Video Demo Full HD (3–5 phút)

1. **Intro chào mừng (12–18s):** Tên đề tài, tên sản phẩm, trường/khoa và thông điệp ngắn.
2. **Giới thiệu thành viên (5–10s):** Nêu gọn Họ tên từng thành viên (và GVHD nếu có), không đọc dài dòng phần phân công.
3. **Bối cảnh & Bài toán (15–20s):** Vì sao cần xây dựng sản phẩm này.
4. **Kiến trúc & Công nghệ chính (18–25s):** Sơ đồ kiến trúc tổng quan + công nghệ nền.
5. **Demo 1 — Giao diện chính & Xác thực (20–30s):** Đăng nhập, Dark/Light Mode, thao tác cơ bản.
6. **Demo 2 — Luồng cốt lõi (25–35s):** Chức năng trung tâm chạy thực tế có kết quả thật.
7. **Demo 3 — Tính năng nâng cao / Tự động hóa (25–35s):** Luồng kỹ thuật nổi bật nhất.
8. **Demo 4 — Các tiện ích phụ trợ (20–30s):** Bổ trợ đa phương thức hoặc báo cáo/xuất dữ liệu.
9. **Thực nghiệm & Kiểm thử (18–25s):** Biểu đồ hiệu năng đo thật + bảo mật.
10. **Mã nguồn mở & Kêu gọi đóng góp (15–20s):** Giấy phép, cách clone/fork, hiển thị **QR Code GitHub** lớn dễ quét.
11. **Outro cảm ơn (10–15s):** Lời cảm ơn thầy cô, bạn bè và thông tin dự án.

---

## 3. Mẹo soạn lời bình tự nhiên cho TTS tiếng Việt (48kHz)

- **Độ dài câu:** 12–22 từ/câu, dùng dấu phẩy để tạo nhịp nghỉ tự nhiên; tránh câu ghép > 35 từ.
- **Đọc số và đơn vị rõ ràng:** Viết `1920 nhân 1080`, `48 ki-lô-héc`, `8 gi-ga-bai`, `10 trên 10` nếu bộ TTS hay nuốt ký hiệu `x`, `/`, `%`.
- **Phiên âm mẫu cho thuật ngữ CNTT (chỉ áp dụng cho văn bản đưa vào TTS, không sửa phụ đề hiển thị):**
  - `ASP.NET Core` -> `A Ét Pê đót nét Co`
  - `PostgreSQL` -> `Pốt-grét Ét-kiu-eo`
  - `GitHub` -> `Gít-hắp`
  - `Apache` -> `A-pa-che`
  - `VRAM` -> `Vê-ram`
  - `OWASP` -> `Ô-oáp`
  - `Docker` -> `Đốc-cơ`
  - `API` -> `A Pê I`

---

## 4. Checklist Kiểm định Thị giác (Bắt buộc trước khi bàn giao)

### Slide (`.pptx`)
- [ ] Không còn chữ, logo, tên nhóm hoặc ảnh của file mẫu gốc.
- [ ] Không có đoạn chữ tràn ra khỏi thẻ trắng hoặc đè lên hình ảnh/nút trang trí.
- [ ] Tất cả ảnh giữ đúng tỷ lệ gốc (không bị kéo dãn hay bóp méo).
- [ ] Mã QR GitHub/Demo đủ lớn, nền trắng viền rõ, quét được bằng điện thoại.

### Video (`.mp4`)
- [ ] Có đủ 6 khối nội dung bắt buộc: Intro chào mừng, Giới thiệu thành viên, Tổng quan kiến trúc, Demo từng chức năng, Mời gọi đóng góp/QR, và Outro tổng kết & cảm ơn.
- [ ] `video_tools.py verify` đạt `[PASS]`: `1920×1080`, `30 fps`, `48000 Hz`, `|Δ A/V| <= 0.05s`.
- [ ] Có phụ đề tiếng Việt (ASS) rõ nét, thanh nhãn bước góc trên trái (`Step Badge`) ở các cảnh demo, chuyển cảnh `xfade 0.45s` mượt.
- [ ] Âm lượng lời bình đồng đều (nhạc nền có Auto-Ducking hạ xuống khi đọc), không vỡ tiếng, không mất âm cuối câu.
- [ ] Kiểm tra 6 khung hình đại diện (Intro, Team, Overview, Demo, QR CTA, Outro): không màn hình đen, không lỗi font tiếng Việt, không cắt mép giao diện.

---

## 5. Cấu trúc `timeline_events.json` (Hỗ trợ Smooth Cosine Zoom & Click SFX)

```json
{
  "segments": [
    {
      "id": "seg_04",
      "key": "demo_01",
      "source_video": "raw_captures/raw_seg04.webm",
      "trim_start": 0.25,
      "duration": 18.5,
      "vo_offset_in_seg": 0.35,
      "clicks": [
        { "t": 2.4 },
        { "t": 7.8 }
      ],
      "zooms": [
        { "start": 3.0, "end": 8.5, "scale": 1.35, "cx": 1120, "cy": 540 }
      ]
    }
  ]
}
```
- Nếu dùng ảnh chụp tĩnh Full HD thay cho video quay live, thay `"source_video"` bằng `"source_image": "raw_captures/seg_04_demo_01.png"` — lệnh `video_tools.py render-master` tự động hỗ trợ cả hai loại nguồn trong cùng một video.
