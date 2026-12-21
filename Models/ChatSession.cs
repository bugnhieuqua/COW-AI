using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Text.Json.Serialization;

namespace COW_AI.Models;

public class ChatSession
{
    [Key]
    public int Id { get; set; }

    [Required]
    public int UserId { get; set; }

    [ForeignKey(nameof(UserId))]
    [JsonIgnore]
    public User? User { get; set; }

    [Required]
    [MaxLength(200)]
    public string Title { get; set; } = "Phiên trò chuyện mới";

    [MaxLength(500)]
    public string? WorkspacePath { get; set; }

    [MaxLength(50)]
    public string? DefaultModel { get; set; } = "cow-ai:latest";

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    public ICollection<ChatMessage> Messages { get; set; } = new List<ChatMessage>();
}
