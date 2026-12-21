using System.Security.Claims;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using COW_AI.Data;
using COW_AI.Models;

namespace COW_AI.Controllers;

[ApiController]
[Route("api/chat/sessions")]
public class ChatSessionController : ControllerBase
{
    private readonly AppDbContext _db;
    private readonly ILogger<ChatSessionController> _logger;

    public ChatSessionController(AppDbContext db, ILogger<ChatSessionController> logger)
    {
        _db = db;
        _logger = logger;
    }

    private int? CurrentUserId
    {
        get
        {
            var idClaim = User.FindFirstValue(ClaimTypes.NameIdentifier);
            return int.TryParse(idClaim, out var id) ? id : null;
        }
    }

    private bool IsAuthenticated => User.Identity?.IsAuthenticated == true && CurrentUserId.HasValue;

    [HttpGet]
    public async Task<IActionResult> GetSessions()
    {
        if (!IsAuthenticated)
        {
            return Unauthorized(new { error = "Vui lòng đăng nhập để truy cập lịch sử trò chuyện bảo mật." });
        }

        var userId = CurrentUserId!.Value;
        var sessions = await _db.ChatSessions
            .Where(s => s.UserId == userId)
            .OrderByDescending(s => s.UpdatedAt)
            .Select(s => new
            {
                s.Id,
                s.Title,
                s.WorkspacePath,
                s.DefaultModel,
                s.CreatedAt,
                s.UpdatedAt,
                MessageCount = s.Messages.Count
            })
            .ToListAsync();

        return Ok(sessions);
    }

    [HttpGet("{id:int}")]
    public async Task<IActionResult> GetSessionDetails(int id)
    {
        if (!IsAuthenticated)
        {
            return Unauthorized(new { error = "Vui lòng đăng nhập." });
        }

        var userId = CurrentUserId!.Value;
        var session = await _db.ChatSessions
            .Include(s => s.Messages.OrderBy(m => m.CreatedAt))
            .FirstOrDefaultAsync(s => s.Id == id && s.UserId == userId);

        if (session == null)
        {
            return NotFound(new { error = "Không tìm thấy phiên trò chuyện." });
        }

        return Ok(new
        {
            session.Id,
            session.Title,
            session.WorkspacePath,
            session.DefaultModel,
            session.CreatedAt,
            session.UpdatedAt,
            Messages = session.Messages.Select(m => new
            {
                m.Id,
                m.Role,
                m.Content,
                m.Model,
                m.MetadataJson,
                m.CreatedAt
            })
        });
    }

    [HttpPost]
    public async Task<IActionResult> CreateSession([FromBody] CreateSessionDto dto)
    {
        if (!IsAuthenticated)
        {
            return Unauthorized(new { error = "Vui lòng đăng nhập để tạo phiên trò chuyện." });
        }

        var title = string.IsNullOrWhiteSpace(dto.Title) ? "Phiên trò chuyện mới" : dto.Title.Trim();
        var userId = CurrentUserId!.Value;
        var cleanWsPath = string.IsNullOrWhiteSpace(dto.WorkspacePath) ? null : Path.GetFullPath(dto.WorkspacePath.Trim()).TrimEnd('\\', '/');

        if (!string.IsNullOrWhiteSpace(cleanWsPath))
        {
            var existing = (await _db.ChatSessions
                .Where(s => s.UserId == userId && !string.IsNullOrWhiteSpace(s.WorkspacePath))
                .ToListAsync())
                .FirstOrDefault(s => Path.GetFullPath(s.WorkspacePath!).TrimEnd('\\', '/').Equals(cleanWsPath, StringComparison.OrdinalIgnoreCase));
            if (existing != null)
            {
                return Ok(new
                {
                    existing.Id,
                    existing.Title,
                    existing.WorkspacePath,
                    existing.DefaultModel,
                    existing.CreatedAt,
                    existing.UpdatedAt
                });
            }
        }

        var session = new ChatSession
        {
            UserId = userId,
            Title = title,
            WorkspacePath = cleanWsPath,
            DefaultModel = string.IsNullOrWhiteSpace(dto.DefaultModel) ? "cow-ai:latest" : dto.DefaultModel.Trim(),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };

        _db.ChatSessions.Add(session);
        await _db.SaveChangesAsync();

        return CreatedAtAction(nameof(GetSessionDetails), new { id = session.Id }, new
        {
            session.Id,
            session.Title,
            session.WorkspacePath,
            session.DefaultModel,
            session.CreatedAt,
            session.UpdatedAt
        });
    }

    [HttpPost("{id:int}/messages")]
    public async Task<IActionResult> AddMessage(int id, [FromBody] AddMessageDto dto)
    {
        if (!IsAuthenticated)
        {
            return Unauthorized(new { error = "Vui lòng đăng nhập." });
        }

        var userId = CurrentUserId!.Value;
        var session = await _db.ChatSessions.FirstOrDefaultAsync(s => s.Id == id && s.UserId == userId);
        if (session == null)
        {
            return NotFound(new { error = "Không tìm thấy phiên trò chuyện." });
        }

        if (string.IsNullOrWhiteSpace(dto.Content))
        {
            return BadRequest(new { error = "Nội dung tin nhắn không được để trống." });
        }

        var message = new ChatMessage
        {
            SessionId = id,
            Role = string.IsNullOrWhiteSpace(dto.Role) ? "user" : dto.Role.Trim().ToLowerInvariant(),
            Content = dto.Content.Trim(),
            Model = dto.Model?.Trim(),
            MetadataJson = dto.MetadataJson,
            CreatedAt = DateTime.UtcNow
        };

        _db.ChatMessages.Add(message);

        // Tự động cập nhật tiêu đề phiên nếu đang là tiêu đề mặc định
        if (session.Title == "Phiên trò chuyện mới" && message.Role == "user")
        {
            var cleanTitle = message.Content.Replace("\n", " ").Replace("\r", " ").Trim();
            session.Title = cleanTitle.Length > 40 ? cleanTitle[..40] + "..." : cleanTitle;
        }

        session.UpdatedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync();

        return Ok(new
        {
            message.Id,
            message.SessionId,
            message.Role,
            message.Content,
            message.Model,
            message.MetadataJson,
            message.CreatedAt
        });
    }

    [HttpPut("{id:int}/workspace")]
    public async Task<IActionResult> UpdateWorkspace(int id, [FromBody] UpdateWorkspaceDto dto)
    {
        if (!IsAuthenticated)
        {
            return Unauthorized(new { error = "Vui lòng đăng nhập." });
        }

        var userId = CurrentUserId!.Value;
        var session = await _db.ChatSessions.FirstOrDefaultAsync(s => s.Id == id && s.UserId == userId);
        if (session == null)
        {
            return NotFound(new { error = "Không tìm thấy phiên trò chuyện." });
        }

        session.WorkspacePath = string.IsNullOrWhiteSpace(dto.WorkspacePath) ? null : dto.WorkspacePath.Trim();
        session.UpdatedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync();

        return Ok(new { success = true, workspacePath = session.WorkspacePath });
    }

    [HttpDelete("{id:int}")]
    public async Task<IActionResult> DeleteSession(int id)
    {
        if (!IsAuthenticated)
        {
            return Unauthorized(new { error = "Vui lòng đăng nhập." });
        }

        var userId = CurrentUserId!.Value;
        var session = await _db.ChatSessions.FirstOrDefaultAsync(s => s.Id == id && s.UserId == userId);
        if (session == null)
        {
            return NotFound(new { error = "Không tìm thấy phiên trò chuyện." });
        }

        _db.ChatSessions.Remove(session);
        await _db.SaveChangesAsync();

        return Ok(new { success = true, message = "Đã xóa phiên trò chuyện khỏi PostgreSQL." });
    }
}

public class CreateSessionDto
{
    public string? Title { get; set; }
    public string? WorkspacePath { get; set; }
    public string? DefaultModel { get; set; }
}

public class AddMessageDto
{
    public string? Role { get; set; }
    public string Content { get; set; } = string.Empty;
    public string? Model { get; set; }
    public string? MetadataJson { get; set; }
}

public class UpdateWorkspaceDto
{
    public string? WorkspacePath { get; set; }
}
