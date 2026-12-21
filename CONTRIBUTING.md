# Hướng Dẫn Đóng Góp cho COW.AI (Contributing Guide)

Cảm ơn bạn đã quan tâm và muốn đóng góp cho hệ sinh thái **COW.AI**! Dự án được phát hành dưới giấy phép **Apache License 2.0** nhằm khuyến khích cộng đồng sinh viên, kỹ sư phần mềm và nhà nghiên cứu cùng xây dựng nền tảng trợ lý AI Local-First minh bạch và bảo mật.

---

## 1. Các Hình Thức Đóng Góp

Bạn có thể đóng góp cho COW.AI qua nhiều cách:
- **Báo cáo lỗi (Bug Reports):** Mở Issue bằng mẫu `.github/ISSUE_TEMPLATE/bug_report.md`, đính kèm bước tái lập lỗi và nhật ký log.
- **Đề xuất tính năng mới (Feature Requests):** Mở Issue bằng mẫu `.github/ISSUE_TEMPLATE/feature_request.md` (ví dụ: thêm tool mới cho AI Agent, hỗ trợ mô hình Ollama mới, tối ưu hóa giao diện).
- **Cải tiến Dynamic Prompts:** Bổ sung hoặc tinh chỉnh các mẫu chỉ thị trong thư mục `Prompts/` theo triết lý **Zero Hardcoded Prompts**.
- **Đóng góp mã nguồn (Pull Requests):** Sửa lỗi, tối ưu hóa hiệu năng SSE/VRAM, viết thêm unit test hoặc cải tiến giao diện đạt chuẩn WCAG 2.2 AA.

---

## 2. Quy Trình Gửi Pull Request

1. **Fork kho lưu trữ** về tài khoản GitHub cá nhân của bạn.
2. **Tạo nhánh làm việc rõ ràng** từ nhánh `main`:
   ```bash
   git checkout -b feat/ten-tinh-nang
   # hoặc
   git checkout -b fix/mo-ta-loi
   ```
3. **Cài đặt môi trường cục bộ:**
   - Cài đặt `.NET 10.0 SDK`, `PostgreSQL 18`, `Node.js >= 18`, và `Ollama`.
   - Sao chép `appsettings.example.json` thành `appsettings.json` và `.env.example` thành `.env`.
   - Khôi phục thư viện: `dotnet restore` và `npm install` trong `Tools/agent-mcp/`.
4. **Tuân thủ tiêu chuẩn kỹ thuật bắt buộc:**
   - **Zero Hardcoded Prompts:** Mọi prompt hệ thống mới phải lưu trong thư mục `Prompts/` và nạp qua `PromptService`.
   - **Zero Secret Leaks:** Tuyệt đối không commit mật khẩu PostgreSQL, tệp `.env`, `Key.env` hay API Key thật lên Git.
   - **Local-First Priority:** Mọi tính năng AI mới phải hoạt động ưu tiên qua Local Ollama (`localhost:11434`) trước khi fallback sang Cloud.
   - **An toàn Sandbox Agent:** Mọi công cụ thao tác tệp phải kiểm tra `Path.GetFullPath` nằm trong `RootPath` và hỗ trợ hoàn tác `.cowai_trash` nếu là thao tác xóa.
   - **Chuẩn UI/UX Anti-Slop (`AGENTS.md`):** Đạt tương phản WCAG 2.2 AA, giữ vòng `:focus-visible`, không lạm dụng gradient text gây hỏng dấu tiếng Việt.
5. **Kiểm chứng trước khi gửi PR:**
   ```powershell
   dotnet build
   node -c wwwroot/js/chat-logic.js
   node -c wwwroot/js/modules/chat-history-store.js
   node -c wwwroot/js/modules/file-attachment.js
   ```
6. **Commit theo chuẩn Conventional Commits:**
   - `feat(agent): bổ sung tool kiểm tra cấu trúc git`
   - `fix(db): khắc phục trùng lặp WorkspaceSessions khi mở lại thư mục`
   - `docs(readme): cập nhật hướng dẫn cấu hình PostgreSQL 18`
7. **Mở Pull Request** điền đầy đủ checklist trong `.github/PULL_REQUEST_TEMPLATE.md`.

---

## 3. Giấy Phép Đóng Góp

Theo Mục 5 của [Apache License 2.0](LICENSE), mọi đóng góp được bạn chủ động gửi tới kho mã nguồn COW.AI sẽ tự động được phát hành dưới cùng điều khoản Apache License 2.0.
