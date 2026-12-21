---
name: ThuyetMinh
description: >-
  Tiêu chuẩn viết và biên tập thuyết minh đồ án, báo cáo kỹ thuật và luận văn theo đúng phong cách sinh viên CNTT Việt Nam,
  kết hợp bộ lọc khử dấu hiệu văn phong AI chuẩn Wikipedia (Wikipedia:Signs of AI writing / WP:AISIGNS).
  Dùng khi cần rà soát, khử văn AI, viết mới hoặc viết lại báo cáo/thuyết minh/luận văn (.docx, .md, .txt) cho tự nhiên,
  mạch lạc, khiêm tốn, loại bỏ từ sáo rỗng quảng cáo, câu ghép siêu dài, cấu trúc "không chỉ... mà còn" và chạy kiểm định tự động bằng audit_ai_signs.py.
---

# KỸ NĂNG: SOẠN & BIÊN TẬP THUYẾT MINH CHUẨN PHONG CÁCH SINH VIÊN (KHỬ DẤU HIỆU AI `WP:AISIGNS`)

Kỹ năng **ThuyetMinh** chuẩn hóa giọng văn thuyết minh đồ án/báo cáo kỹ thuật theo phong cách sinh viên CNTT thực tế, đối chiếu trực tiếp với hệ thống nhận diện văn phong máy sinh của cộng đồng **WikiProject AI Cleanup** ([`Wikipedia:Signs of AI writing`](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) — `WP:AISIGNS`).

> **Phối hợp với `/BaoCao`:** `/BaoCao` kiểm soát hình thức (Nghị định 30/2020/NĐ-CP, Times New Roman 13pt, giãn dòng 1.3–1.5, 6pt/6pt, không tô đậm giữa đoạn, UML 2.5); **`ThuyetMinh`** kiểm soát **giọng văn, cấu trúc câu và độ tự nhiên học thuật** để văn bản đọc như sinh viên tự viết từ quá trình làm đồ án thật.

---

## 1. 10 DẤU HIỆU VĂN PHONG AI THEO WIKIPEDIA (`WP:AISIGNS`) CẦN LOẠI BỎ

| Mã | Nhóm tiêu chí (`WP:AISIGNS`) | Dấu hiệu thường gặp trong tiếng Việt | Cách xử lý chuẩn sinh viên CNTT |
| :--- | :--- | :--- | :--- |
| **WP-01** | **Inflated Significance / Puffery** (Thổi phồng) | *"bước chuyển mình lịch sử"*, *"khẳng định tính hợp nhất toàn diện"*, *"đột phá"*, *"đẳng cấp"*, *"vượt trội"*, *"lan tỏa giá trị"* | Viết khiêm tốn, nêu đúng phạm vi đồ án và mục tiêu kỹ thuật cụ thể |
| **WP-02** | **AI Vocabulary** (Từ sáo rỗng lặp dày) | Lặp nhiều: `hệ sinh thái`, `đồng bộ`, `cốt lõi`, `then chốt`, `tuyệt đối`, `vững chắc`, `khép kín`, `triệt để`, `hiện thực hóa`, `mượt mà`, `tối ưu hóa`, `mạnh mẽ`, `tường minh` | Dùng từ kỹ thuật thẳng thắn: *ứng dụng, phần mềm, cài đặt, viết mã, xử lý, kiểm tra, tách riêng, sửa lỗi* (tra đầy đủ tại [wp-aisigns-vn-lexicon.md](./references/wp-aisigns-vn-lexicon.md)) |
| **WP-03** | **Negative Parallelisms** (Song song phủ định) | *"không chỉ dừng ở X mà còn Y"*, *"không đơn thuần là X mà là Y"*, *"thay vì chỉ X mà còn Y"* | Nêu thẳng chức năng hoặc kết quả đạt được, bỏ vế đòn bẩy *"không chỉ... mà còn"* |
| **WP-04** | **Superficial `-ing` / Trailing Clauses** (Đuôi rỗng) | *"...qua đó góp phần nâng cao..."*, *"...đồng thời tạo nền tảng vững chắc..."*, *"...nhằm đảm bảo vận hành trơn tru..."* | Cắt bỏ vế đuôi sáo rỗng; nếu cần nêu hệ quả, tách thành câu riêng kèm con số hoặc cơ chế thật |
| **WP-05** | **Copula Avoidance** (Né động từ nối đơn giản) | *"đóng vai trò then chốt như một..."*, *"vận hành như một..."*, *"được ví như..."* | Dùng động từ trực tiếp: *"là..."*, *"đảm nhận..."*, *"nhóm cài đặt bằng..."* |
| **WP-06** | **Rule of Three** (Ép bộ ba liên tục) | Mọi câu đều liệt kê 3 tính từ/cụm từ song song (*"nghiên cứu nghiêm túc, thiết kế bài bản và triển khai liên tục"*) | Liệt kê đúng số ý thực tế (1, 2 hoặc 4 ý), tránh câu nào cũng nhịp 3 vế đều tăm tắp |
| **WP-07** | **Semicolon Chains & Uniform Rhythm** (Câu siêu dài) | Câu ghép dài 50–170 từ nhồi 3–5 vế ngăn bằng dấu `;` và `:`; mọi đoạn chỉ có 1–2 câu dài bằng nhau | Giới hạn `< 45` từ/câu; trung bình **14–28 từ/câu**; xen kẽ câu ngắn 8–13 từ với câu kỹ thuật 22–34 từ (*burstiness* `Std >= 5.5` từ); `0` câu có $\ge 2$ dấu `;` |
| **WP-08** | **Formulaic Openers & Closers** (Khuôn mẫu mở/kết) | *"Trong bối cảnh..."*, *"Giai đoạn 202x chứng kiến..."*, *"Nhằm đáp ứng nhu cầu ngày càng..."*, *"Sau quá trình nghiên cứu nghiêm túc..."*, *"hướng tới tương lai đầy hứa hẹn"* | Vào thẳng bài toán thực tế nhóm gặp (chi phí, độ trễ, rò rỉ dữ liệu, giới hạn phần cứng); kết đoạn bằng nhận xét kỹ thuật gọn |
| **WP-09** | **Mechanical Formatting & Em-Dash** | Tô đậm từ khóa giữa đoạn văn, gạch đầu dòng kiểu `**Tiêu đề:** ...`, lạm dụng dấu gạch ngang dài `—`, chèn emoji | Tuyệt đối `0` tô đậm inline trong thân đoạn/bullet, `0` dấu `—` trong văn xuôi, `0` emoji |
| **WP-10** | **Lack of Authentic Student Trade-offs** | Giọng văn "hoàn hảo tuyệt đối", không hề nhắc đến lỗi hay giới hạn phần cứng | Nêu trung thực vướng mắc thực tế khi code/test (ví dụ: tràn VRAM, lỗi khóa DB, lỗi CSS vỡ khung, độ trễ cold-start) và cách nhóm xử lý |

---

## 2. CHUẨN GIỌNG VĂN SINH VIÊN CNTT (STUDENT TECHNICAL VOICE)

1. **Khiêm tốn và khách quan:** Dùng ngôi nhất quán (*"nhóm"*, *"nhóm thực hiện"* trong thân báo cáo; *"chúng em / nhóm"* ở Lời cam đoan và Lời cảm ơn). Không tự khen *"hoàn thành xuất sắc"*, *"đột phá"*, *"vượt yêu cầu"*.
2. **Câu ngắn–vừa xen kẽ tự nhiên:**
   - Câu mở ý ngắn gọn (10–16 từ) nêu thẳng chủ đề đoạn.
   - Câu giải thích cơ chế kỹ thuật rõ ràng (18–32 từ), mỗi câu chỉ mang **1–2 mệnh đề chính**.
   - Nếu một đoạn phải giải thích 4–5 thành phần, tách thành nhiều câu ngắn hoặc bảng đặc tả thay vì nhồi vào một câu dài bằng dấu `;`.
3. **Gắn chặt với dữ kiện và thực nghiệm thật:** Ưu tiên số liệu đo được (ms, MB/GB, số API, số ca test, phiên bản thư viện) và kinh nghiệm gỡ lỗi thực tế thay vì tính từ cảm tính.
4. **Bảo toàn 100% dữ kiện học thuật:** Khi biên tập lại, không được xóa/sửa sai tên thành viên, MSV, tên giảng viên, mã yêu cầu, số liệu đo kiểm, tên bảng/hình, công thức hay tài liệu tham khảo.

---

## 3. QUY TRÌNH 4 BƯỚC KHI KÍCH HOẠT SKILL `ThuyetMinh`

```
[1. QUÉT CHẨN ĐOÁN] ──▶ [2. BIÊN TẬP TỪNG CHƯƠNG] ──▶ [3. KIỂM ĐỊNH WP:AISIGNS] ──▶ [4. ĐỐI CHIẾU HÌNH THỨC]
  audit_ai_signs.py         Tách câu, xóa từ AI           Đạt 0 lỗi & Std >= 5.5        validate_docx / BaoCao
```

1. **Bước 1 — Quét chẩn đoán hiện trạng (Baseline Audit):**
   Chạy script kiểm định đi kèm trên tệp mục tiêu (`.docx`, `.md` hoặc `.txt`):
   ```powershell
   python "<path-to-skill>/scripts/audit_ai_signs.py" "<duong-dan-tep>" --ignore-title "<ten-de-tai-chinh-thuc-neu-co>"
   ```
2. **Bước 2 — Biên tập lại nội dung theo chuẩn `WP:AISIGNS`:**
   - Thay thế toàn bộ từ thuộc danh sách đen ở [references/wp-aisigns-vn-lexicon.md](./references/wp-aisigns-vn-lexicon.md).
   - Tách mọi câu $\ge 45$ từ và mọi chuỗi $\ge 2$ dấu `;` thành các câu 12–32 từ có độ dài biến thiên tự nhiên.
   - Xóa câu mở khuôn mẫu, xóa cấu trúc *"không chỉ... mà còn"* và vế đuôi phân tích rỗng.
   - Chèn ghi nhận ngắn về các vấn đề kỹ thuật thực tế nhóm gặp và hướng xử lý.
3. **Bước 3 — Chạy lại `audit_ai_signs.py` đến khi `PASS` 100%:**
   Ngưỡng nghiệm thu mặc định:
   - `[WP-01/02]` Từ sáo rỗng AI: `<= 3` (khuyến nghị `0`)
   - `[WP-03]` Song song phủ định: `0`
   - `[WP-04]` Mệnh đề đuôi rỗng: `0`
   - `[WP-05]` Né động từ nối: `0`
   - `[WP-07a]` Câu siêu dài $\ge 45$ từ: `0`
   - `[WP-07b]` Câu chứa $\ge 2$ dấu `;`: `0`
   - `[WP-08]` Mở đoạn khuôn mẫu: `0`
   - `[WP-09]` Dấu em-dash (`—`): `0`
   - Độ dài câu trung bình: `14.0 – 28.0` từ | Độ lệch chuẩn (*Burstiness*): `>= 5.5` từ.
4. **Bước 4 — Đối chiếu hình thức & Zero Trust:**
   - Nếu xuất `.docx`, chạy kèm bộ kiểm định hình thức của `/BaoCao` (`0` inline bold, `6pt/6pt/1.3`, `0` dòng trống dưới bảng, đủ hình/bảng).
   - Đọc rà lại tối thiểu 3 đoạn đại diện (Mở đầu, Chương triển khai, Kết luận) bằng mắt thường để đảm bảo văn mạch tự nhiên, không bị cụt ý sau khi tách câu.

---

## 4. MẪU ĐỐI CHIẾU TRƯỚC / SAU CHUẨN SINH VIÊN

### Mẫu 1 — Mở đầu (Xóa thổi phồng & khuôn mẫu)
- **Trước (AI):** *"Giai đoạn từ năm 2023 đến năm 2026 chứng kiến bước chuyển mình lịch sử của ngành công nghiệp phần mềm dưới tác động mạnh mẽ của trí tuệ nhân tạo tạo sinh."*
- **Sau (Sinh viên):** *"Từ năm 2023 trở lại đây, các mô hình ngôn ngữ lớn (LLM) ngày càng phổ biến trong học tập và lập trình. Sinh viên công nghệ thông tin thường dùng chatbot AI để tra cứu tài liệu, giải thích lỗi biên dịch và tạo mã mẫu."*

### Mẫu 2 — Tách câu ghép siêu dài (120+ từ, chuỗi dấu `;`)
- **Trước (AI):** *"Toàn bộ các lớp bảo vệ đã thiết kế ở Chương 2 được hiện thực hóa đồng bộ trong mã nguồn: lớp xác thực dùng PBKDF2 kèm salt; lớp phiên dùng Cookie HttpOnly; lớp dữ liệu dùng EF Core tham số hóa; lớp AI Agent khóa trong Workspace Jail nhằm đảm bảo an toàn tuyệt đối."*
- **Sau (Sinh viên):** *"Các biện pháp bảo mật ở Chương 2 được cài đặt trực tiếp theo từng lớp trong mã nguồn. Ở lớp xác thực, mật khẩu được băm bằng PBKDF2 kèm salt riêng cho mỗi tài khoản, còn phiên đăng nhập dùng Cookie bật HttpOnly. Ở tầng dữ liệu, toàn bộ truy vấn đi qua EF Core có tham số hóa. Riêng AI Agent bị khóa đường dẫn trong thư mục dự án để tránh truy cập tệp hệ thống."*

### Mẫu 3 — Kết luận (Xóa *"không chỉ... mà còn"* & bộ ba sáo rỗng)
- **Trước (AI):** *"Sau quá trình nghiên cứu nghiêm túc, phân tích thiết kế bài bản và triển khai thực nghiệm liên tục, đồ án không chỉ dừng ở việc ghép nối API mà còn giải quyết đột phá ba bài toán cốt lõi..."*
- **Sau (Sinh viên):** *"Dưới sự hướng dẫn của giảng viên, nhóm đã hoàn thành xây dựng và thử nghiệm ứng dụng trên máy cá nhân. Trong quá trình thực hiện, nhóm xử lý được ba vướng mắc chính khi chạy AI cục bộ..."*
