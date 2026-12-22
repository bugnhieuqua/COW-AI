<div align="center">

<img src="wwwroot/images/logo.png" alt="COW.AI Logo" width="110" />

# COW.AI — Hệ Sinh Thái Trợ Lý AI Đa Phương Thức & AI Agent Tự Trị Cục Bộ

[![License](https://img.shields.io/badge/License-Apache_2.0-0369A1.svg)](LICENSE)
[![.NET](https://img.shields.io/badge/.NET-10.0-512BD4.svg)](https://dotnet.microsoft.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-336791.svg)](https://www.postgresql.org/)
[![Ollama Local](https://img.shields.io/badge/Local_AI-Ollama_RTX_4060-06B6D4.svg)](https://ollama.com/)
[![Kode Agent SDK](https://img.shields.io/badge/Agent-Kode.Agent.Sdk_0.1.3-10B981.svg)](https://github.com/JinFanZheng/kode-sdk-csharp)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-38BDF8.svg)](CONTRIBUTING.md)

**Nền tảng Trợ lý Trí tuệ Nhân tạo Local-First vận hành trên ASP.NET Core 10, PostgreSQL 18 và GPU cục bộ — tích hợp Chat SSE thời gian thực, AI Agent tự trị thao tác thư mục dự án có thùng rác hoàn tác, Tạo ảnh SDXL Turbo, Giọng đọc phòng thu VieNeu-TTS 48kHz, Tóm tắt tài liệu MarkItDown, Sinh mã nguồn và Video Studio AI.**

[Tính năng nổi bật](#-1-tổng-quan--tính-năng-cốt-lõi) ·
[Kiến trúc hệ thống](#-2-kiến-trúc-hệ-thống--số-liệu-mã-nguồn) ·
[Cài đặt nhanh](#-3-hướng-dẫn-cài-đặt-nhanh-quick-start) ·
[Hướng mở rộng](#-7-hướng-mở-rộng--lộ-trình-phát-triển-roadmap) ·
[Đóng góp mã nguồn](#-6-đóng-góp--mã-nguồn-mở-apache-20)

</div>

---

## 1. Tổng Quan & Tính Năng Cốt Lõi

**COW.AI** được nghiên cứu và phát triển bởi **Nhóm 10 (Lớp K11A2, Khoa Công nghệ Thông tin, Trường Đại học Nghệ An)** dưới sự hướng dẫn của **TS. Nguyễn Công Nhật**. Dự án giải quyết đồng thời bài toán bảo mật dữ liệu nội bộ, chi phí API đám mây và sự phân mảnh công cụ bằng kiến trúc **Local-First ưu tiên cao nhất GPU nội bộ**:

| Phân hệ chức năng | Công nghệ & Mô hình lõi | Điểm nổi bật |
| :--- | :--- | :--- |
| **Chat Local AI & SSE** | `cow-ai:latest`, `deepseek-r1:latest` (8.2B), `qwen2.5-coder:7b`, `qwen2.5:7b` | Ưu tiên cao nhất Local Ollama (`localhost:11434`), tự động khởi động `ollama serve` ngầm, streaming SSE mượt mà, Prism.js & KaTeX. |
| **AI Agent Tự Trị Thư Mục** | `Kode.Agent.Sdk v0.1.3` + Node.js RAG (`MiniSearch` + `jscpd`) | Khóa Sandbox 1-1 vào thư mục dự án thật, khôi phục Tool Call cho model 7B, xóa mềm vào `.cowai_trash` và hoàn tác 1 chạm. |
| **Tạo Ảnh AI Cục Bộ (`/imags`)** | `SDXL Turbo` (`127.0.0.1:7860`) + Pollinations Fallback | Tự giải phóng VRAM Ollama trước khi vẽ ảnh tốc độ cao; lưu bền vững ảnh vào PostgreSQL sau khi tải lại trang. |
| **Giọng Nói Studio & STT** | `VieNeu-TTS` 48kHz (Hải Đăng, Lan Nhi, Bình) + Edge Neural + Web Speech STT | Đọc phản hồi tiếng Việt chuẩn phòng thu ngay trên từng bong bóng chat và hỗ trợ nhập liệu giọng nói trực tiếp. |
| **Tài Liệu & Sinh Mã Nguồn** | `ManagedCode.MarkItDown 10.0.8` + Local LLM | Chuyển đổi `.pdf`, `.docx`, `.pptx`, `.xlsx` sang Markdown để tóm tắt; sinh mã nguồn C#, Python, JS, TS, SQL kèm unit test. |
| **Video Studio AI (`/Studio`)** | `AutoVideoService` + `VieNeu-TTS` + `FFmpeg` | Lên kịch bản phân cảnh tự động, ghép giọng đọc 48kHz, quản lý dự án & cảnh quay trên PostgreSQL (`Projects`, `Scenes`). |
| **Giao Diện & Bảo Mật** | Cybernetic Glass 3D (Three.js), WCAG 2.2 AA, Cookie Auth + PBKDF2 | Chuyển đổi Dark/Light Mode sắc nét, Zero Hardcoded Prompts (14 tệp trong `Prompts/`), đối soát OWASP Top 10. |

---

## 2. Kiến Trúc Hệ Thống & Số Liệu Mã Nguồn

- **Backend:** ASP.NET Core MVC `.NET 10.0` · **7** Controllers · **73** HTTP/API Endpoints · **31** Services · **17** Razor Views
- **Cơ sở dữ liệu:** PostgreSQL 18 (`cowai_db`) · **6** bảng thực thể (`Users`, `ChatSessions`, `ChatMessages`, `WorkspaceSessions`, `Projects`, `Scenes`)
- **Dynamic Prompts:** **14** tệp chỉ thị tách rời trong `Prompts/` (Zero Hardcoded Prompts)
- **Tài liệu & Báo cáo:** Sơ đồ kiến trúc UML 2.5, Báo cáo đồ án và Video demo nằm trong `docs/output/`.

```
D:\COW-AI/
├── Controllers/            # 7 MVC & API Controllers (73 HTTP Endpoints)
├── Data/                   # AppDbContext (Entity Framework Core 10 + Npgsql)
├── Models/                 # 6 thực thể PostgreSQL & ViewModels
├── Prompts/                # 14 tệp Dynamic Prompts, CowAi.Modelfile & VideoSkills
├── Services/               # 31 Services (Ollama, KodeWorkspaceAgent, LocalImage, VieNeuTts, AutoVideo...)
├── Tools/agent-mcp/        # Node.js Hybrid RAG (MiniSearch BM25 + Trigram Cosine + jscpd)
├── Views/                  # 17 Razor Views (Home, Account, Document, Image, Studio)
├── wwwroot/                # Vanilla JS, Cybernetic Glass CSS, Three.js, Prism.js
├── scripts/report/         # Pipeline dựng Báo cáo Word chuẩn Nghị định 30/2020/NĐ-CP
├── video_studio/           # Pipeline quay Playwright & dựng Video Demo Full HD giọng Hải Đăng
├── LICENSE                 # Giấy phép Mã nguồn mở Apache License 2.0
├── CONTRIBUTING.md         # Quy trình đóng góp mã nguồn & Pull Request
├── CODE_OF_CONDUCT.md      # Quy tắc ứng xử cộng đồng Contributor Covenant v2.1
└── SECURITY.md             # Chính sách bảo mật & báo cáo lỗ hổng
```

---

## 3. Hướng Dẫn Cài Đặt Nhanh (Quick Start)

### Yêu cầu hệ thống
- **.NET 10.0 SDK**, **PostgreSQL 18**, **Node.js ≥ 18**, **Ollama** (khuyến nghị GPU NVIDIA RTX 8GB VRAM trở lên).

### Bước 1: Clone kho mã nguồn & cấu hình môi trường
```powershell
git clone https://github.com/bugnhieuqua/COW-AI.git
cd COW-AI
Copy-Item appsettings.example.json appsettings.json
Copy-Item .env.example .env
```
*Cập nhật mật khẩu PostgreSQL trong `.env` (mặc định `pass postgres=postgres`).*

### Bước 2: Cài đặt gói phụ thuộc .NET & Node.js RAG Worker
```powershell
dotnet restore
cd Tools\agent-mcp
npm install
cd ..\..
```

### Bước 3: Tải các mô hình Local AI trên Ollama
```powershell
ollama pull qwen2.5-coder:7b
ollama pull qwen2.5:7b
ollama pull deepseek-r1:latest
ollama create cow-ai -f Prompts/CowAi.Modelfile
```

### Bước 4: Khởi chạy ứng dụng
```powershell
dotnet run
```
Truy cập trình duyệt tại **`http://localhost:5223`**. Hệ thống tự động khởi tạo cơ sở dữ liệu `cowai_db`, 6 bảng thực thể và tạo tài khoản quản trị khi biến môi trường `DEFAULT_ADMIN_PASSWORD` được cấu hình trong `.env` (hoặc đăng ký trực tiếp tại `/Account/Register`).

---

## 4. Nhóm Thực Hiện

- **Trường:** Trường Đại học Nghệ An — Khoa Công nghệ Thông tin
- **Lớp / Nhóm:** Lớp `K11A2` — **Nhóm 10**
- **Giảng viên hướng dẫn:** **TS. Nguyễn Công Nhật**
- **Thành viên:**
  1. **Nguyễn Đại Thắng** (`24ATT244`) — Nhóm trưởng (Kiến trúc ASP.NET Core 10, PostgreSQL 18, Local AI & AI Agent)
  2. **Nguyễn Bá Bổng** (`24ATT206`) — Giao diện Cybernetic Glass 3D, Streaming SSE, Dark/Light Mode & UX
  3. **Nguyễn Văn Khang** (`24ATT228`) — Đa phương thức (SDXL Turbo `/imags`, VieNeu-TTS 48kHz, Summary/CodeGen, Video Studio AI)
  4. **Cao Thị Quỳnh Như** (`24ATT239`) — Kiểm thử hệ thống, Bảo mật OWASP, Dynamic Prompts & Báo cáo đồ án
  5. **Đường Thị Thuỳ Dương** (`24ATT211`) — Dữ liệu mẫu Prompts, kiểm thử giao diện đa màn hình (Dark/Light Mode), tổng hợp tư liệu & báo cáo/slide bảo vệ

---

## 5. Bảo Mật

Vui lòng xem [SECURITY.md](SECURITY.md) để nắm rõ các cơ chế bảo vệ Sandbox, xác thực PBKDF2 và quy trình báo cáo lỗ hổng bảo mật riêng tư.

---

## 6. Đóng Góp & Mã Nguồn Mở (Apache 2.0)

COW.AI luôn hoan nghênh mọi đóng góp từ cộng đồng lập trình viên và sinh viên công nghệ thông tin!
- Đọc kỹ hướng dẫn tại [CONTRIBUTING.md](CONTRIBUTING.md) và [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- Sử dụng các mẫu Issue / Pull Request trong `.github/` khi báo lỗi hoặc gửi tính năng mới.
- Dự án được cấp phép theo **[Apache License 2.0](LICENSE)** — bạn được tự do sử dụng, sửa đổi, phân phối và phát triển các tác phẩm phái sinh với điều kiện giữ nguyên thông báo bản quyền và giấy phép gốc.

---

## 7. Hướng Mở Rộng & Lộ Trình Phát Triển (Roadmap)

Bản **v1.0** giữ ưu tiên ổn định trên GPU phổ thông **8 GB VRAM** (chưa ép chạy QLoRA 8.2B cục bộ để tránh tràn VRAM). Chi tiết lộ trình theo chuẩn SDLC, số liệu đo thực tế giữa `qwen2.5-coder:7b` / `cow-ai:latest` / `deepseek-r1:latest` và tiêu chí nghiệm thu xem tại **[docs/08-huong-phat-trien-sdlc.md](docs/08-huong-phat-trien-sdlc.md)**.

Tóm tắt các hướng mở rộng tiếp theo:
- **Fine-Tuning Tool Calling (`FineTune-Ollama`):** Huấn luyện QLoRA 4-bit cho `DeepSeek-R1-0528-Qwen3-8B` / `Qwen2.5-Coder` trên Colab/Kaggle (16 GB+ VRAM) bằng [unslothai/unsloth](https://github.com/unslothai/unsloth) hoặc [hiyouga/LLaMA-Factory](https://github.com/hiyouga/LLaMA-Factory) với tập mẫu hỗn hợp [Salesforce/xlam-function-calling-60k](https://huggingface.co/datasets/Salesforce/xlam-function-calling-60k) + mẫu tiếng Việt đặc thù của COW.AI (kèm guard chống xóa nhầm).
- **Kiểm định tự động trước khi cập nhật model:** Bổ sung `audit_dataset.py` (lọc schema/Zero Trust/wildcard `*`) và `eval_tool_calls.py` (20 ca kiểm thử vàng trên Ollama) trước khi promote lên `cow-ai:latest`.
- **Nâng cấp tầng .NET & RAG:** Áp dụng [OllamaSharp](https://github.com/awaescher/OllamaSharp) + `Microsoft.Extensions.AI` (`ForJsonSchema`) để siết chặt đầu ra JSON, tách `Tools/agent-mcp/` sang chuẩn MCP đầy đủ và mở rộng `pgvector` với `bge-m3:latest` trên PostgreSQL 18.
- **Agent Skills tham chiếu (`skills.sh`):** `huggingface/skills@huggingface-llm-trainer`, `orchestra-research/ai-research-skills@unsloth`, `orchestra-research/ai-research-skills@llama-factory`, `wshobson/agents@dataset-curation`.
