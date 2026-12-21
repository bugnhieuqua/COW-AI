## Mô tả thay đổi
Tóm tắt rõ ràng những thay đổi bạn đã thực hiện trong Pull Request này và Issue liên quan (`Closes #...`).

## Loại thay đổi
- [ ] Sửa lỗi (Bug fix)
- [ ] Tính năng mới (New feature)
- [ ] Cải tiến hiệu năng / Tối ưu VRAM / Kiến trúc
- [ ] Cập nhật tài liệu / Dynamic Prompts (`Prompts/`)

## Danh mục kiểm tra (Checklist)
- [ ] Đã chạy `dotnet build` đạt 0 Error, 0 Warning.
- [ ] Đã kiểm tra cú pháp JavaScript (`node -c`) trên các tệp chỉnh sửa.
- [ ] Không hardcode prompt trong C# (đã tách vào thư mục `Prompts/`).
- [ ] Không commit tệp chứa bí mật (`.env`, `Key.env`, API key, mật khẩu).
- [ ] Đảm bảo tương thích Local AI (`localhost:11434`) và không phá vỡ Sandbox AI Agent.
- [ ] Đã kiểm tra giao diện ở cả Dark Mode và Light Mode (chuẩn WCAG 2.2 AA).
