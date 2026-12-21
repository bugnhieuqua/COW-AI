using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Text.Json.Serialization;

namespace COW_AI.Models;

public class ChatMessage
{
    [Key]
    public int Id { get; set; }

    [Required]
    public int SessionId { get; set; }

    [ForeignKey(nameof(SessionId))]
    [JsonIgnore]
    public ChatSession? Session { get; set; }

    [Required]
    [MaxLength(20)]
    public string Role { get; set; } = "user"; // "user", "assistant", "system"

    [Required]
    public string Content { get; set; } = string.Empty;

    [MaxLength(50)]
    public string? Model { get; set; }

    public string? MetadataJson { get; set; }

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
