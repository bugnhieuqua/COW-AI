# Chính Sách Bảo Mật (Security Policy)

## 1. Phiên Bản Được Hỗ Trợ
| Phiên bản | Trạng thái hỗ trợ vá lỗi bảo mật |
| :--- | :---: |
| `v2.x (.NET 10 + PostgreSQL 18 + Local-First)` | Đang hỗ trợ tích cực |
| `v1.x (Legacy LocalStorage Prototype)` | Ngừng hỗ trợ |

## 2. Nguyên Tắc Bảo Mật Cốt Lõi Của COW.AI
- **Local-First Privacy:** Toàn bộ suy luận LLM (`Ollama`), giọng nói (`VieNeu-TTS`) và sinh ảnh (`SDXL Turbo`) ưu tiên chạy 100% nội bộ trên máy trạm GPU, không gửi mã nguồn lên máy chủ bên ngoài.
- **Bảo vệ Sandbox AI Agent:** Chặn tuyệt đối truy cập thư mục hệ thống (`C:\Windows`, `Program Files`, ổ đĩa gốc) và kiểm tra Path Traversal bằng `Path.GetFullPath` trong `WorkspaceRagService` và `KodeWorkspaceAgentService`.
- **Xác thực & Chống lạm dụng:** Mật khẩu băm bằng `PasswordHasher<User>` (PBKDF2-HMAC-SHA512), chống CSRF với `AntiForgeryToken` và giới hạn tần suất (Rate Limiting) trên tầng ASP.NET Core Middleware.
- **Bảo mật Bí mật Môi trường:** Các tệp `.env`, `Key.env` và `appsettings.json` chứa thông tin nhạy cảm được chặn tự động trong `.gitignore`.

## 3. Quy Trình Báo Cáo Lỗ Hổng Bảo Mật
Nếu bạn phát hiện lỗ hổng bảo mật (XSS, SQL Injection, Path Traversal trong AI Agent, lộ khóa bí mật...), **vui lòng không mở Public Issue ngay lập tức**. Hãy:
1. Gửi báo cáo qua tính năng **GitHub Security Advisories (Private Vulnerability Reporting)** của kho lưu trữ.
2. Mô tả rõ phiên bản, tệp mã nguồn bị ảnh hưởng, bước tái lập và mức độ tác động.
3. Nhóm duy trì dự án sẽ phản hồi xác nhận trong vòng **48 giờ** và phát hành bản vá kèm ghi nhận đóng góp (Credit) nếu bạn đồng ý.
