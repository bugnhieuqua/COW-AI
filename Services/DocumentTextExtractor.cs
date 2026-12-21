using System.Text;
using MarkItDown;

namespace COW_AI.Services;

/// <summary>
/// Bộ chuyển đổi mọi định dạng tài liệu (.pdf, .docx, .pptx, .xlsx, .csv, .html, .epub, .ipynb, .json, .xml, .txt, .md)
/// sang Markdown tối ưu cho LLM bằng thư viện chuẩn ManagedCode.MarkItDown (0.0.8).
/// </summary>
public static class DocumentTextExtractor
{
    private static readonly MarkItDownClient _markItDown = new();

    public static readonly HashSet<string> AllowedExtensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ".pptx", ".docx", ".xlsx", ".pdf", ".csv",
        ".html", ".htm", ".epub", ".ipynb", ".json", ".xml", ".txt", ".md"
    };

    public const long MaxBytes = 100 * 1024 * 1024; // 100 MB
    public const int MaxExtractedChars = 60_000;

    public static bool IsAllowed(string? fileName)
    {
        var ext = Path.GetExtension(fileName ?? string.Empty);
        return !string.IsNullOrWhiteSpace(ext) && AllowedExtensions.Contains(ext);
    }

    public static async Task<(string Content, string? Warning)> ExtractAsync(
        IFormFile file,
        ILogger? logger = null,
        CancellationToken cancellationToken = default)
    {
        var ext = Path.GetExtension(file.FileName).ToLowerInvariant();
        try
        {
            await using var stream = file.OpenReadStream();

            // Với tệp thuần văn bản (.txt, .md), đọc trực tiếp UTF-8 nhanh hoặc qua MarkItDown
            if (ext is ".txt" or ".md")
            {
                using var reader = new StreamReader(stream, Encoding.UTF8, detectEncodingFromByteOrderMarks: true);
                var raw = TrimText(await reader.ReadToEndAsync(cancellationToken));
                return (raw, string.IsNullOrWhiteSpace(raw) ? "Tệp văn bản trống." : null);
            }

            var streamInfo = new StreamInfo(
                extension: ext,
                mimeType: string.IsNullOrWhiteSpace(file.ContentType) ? null : file.ContentType);

            await using var result = await _markItDown.ConvertAsync(stream, streamInfo, cancellationToken);
            var markdown = TrimText(result?.Markdown ?? string.Empty);

            if (!string.IsNullOrWhiteSpace(markdown))
            {
                // Chuẩn hóa cấu trúc đề mục (Chương, mục I, II, 1.1...) và phát hiện tiêu đề thực
                markdown = EnhanceMarkdownStructure(markdown, result?.Title, file.FileName);
                return (markdown, null);
            }

            return (string.Empty, "Tài liệu không có văn bản trích xuất được sang Markdown (có thể chỉ chứa hình ảnh scan).");
        }
        catch (Exception ex)
        {
            logger?.LogWarning(ex, "ManagedCode.MarkItDown không thể chuyển đổi tệp {FileName} sang Markdown.", file.FileName);
            return (string.Empty, "Không thể chuyển đổi cấu trúc tệp này sang Markdown (tệp có thể có mật khẩu hoặc bị hỏng).");
        }
    }

    private static string TrimText(string raw)
    {
        if (string.IsNullOrWhiteSpace(raw)) return string.Empty;
        var normalized = raw.Replace("\r\n", "\n").Trim();
        return normalized.Length > MaxExtractedChars
            ? normalized[..MaxExtractedChars] + "\n\n... [Nội dung đã được cắt ngắn ở mức 60.000 ký tự]"
            : normalized;
    }

    /// <summary>
    /// Kiểm tra xem tiêu đề tệp có phải là các cụm từ chung chung rác (Nội dung báo cáo, Báo cáo, Đồ án...) hay không.
    /// </summary>
    public static bool IsGenericDocumentTitle(string? title)
    {
        if (string.IsNullOrWhiteSpace(title)) return true;
        var norm = title.Trim().ToLowerInvariant()
            .Replace("_", " ")
            .Replace("-", " ")
            .Replace(".docx", "")
            .Replace(".pdf", "")
            .Replace(".pptx", "")
            .Trim();

        return norm is "nội dung báo cáo" or "noi dung bao cao"
            or "nội dung" or "noi dung"
            or "báo cáo" or "bao cao"
            or "báo cáo đồ án" or "bao cao do an"
            or "báo cáo tốt nghiệp" or "bao cao tot nghiep"
            or "đồ án" or "do an" or "đồ án tốt nghiệp" or "do an tot nghiep"
            or "tài liệu thuyết minh" or "tai lieu thuyet minh"
            or "tài liệu" or "tai lieu"
            or "thuyết minh" or "thuyet minh"
            or "báo cáo môn học" or "bao cao mon hoc"
            or "document" or "new document" or "untitled" or "doc1" or "word";
    }

    /// <summary>
    /// Nâng cấp văn bản trích xuất từ DOCX/PDF sang cấu trúc Markdown phân cấp rõ ràng:
    /// - Nhận diện đề mục Chương, Mục I, II, 1.1...
    /// - Trích xuất tên đề tài thực tế từ nội dung khi tên tệp là tên chung chung (NỘI DUNG BÁO CÁO).
    /// </summary>
    public static string EnhanceMarkdownStructure(string rawMarkdown, string? extractedTitle = null, string? fileName = null)
    {
        if (string.IsNullOrWhiteSpace(rawMarkdown)) return string.Empty;

        var lines = rawMarkdown.Replace("\r\n", "\n").Split('\n');
        var sb = new StringBuilder();
        string? realTopic = null;

        // Quét tìm tên đề tài thực sự nếu tên file là generic
        foreach (var rawLine in lines.Take(40))
        {
            var l = rawLine.Trim();
            if (string.IsNullOrWhiteSpace(l)) continue;

            var match = System.Text.RegularExpressions.Regex.Match(l,
                @"(?:TÊN\s+ĐỀ\s+TÀI|ĐỀ\s+TÀI|DỰ\s+ÁN|TÊN\s+DỰ\s+ÁN|BÁO\s+CÁO\s+MÔN\s+HỌC|TRÒ\s+CHƠI|GAME)\s*[:\-–]\s*(.+)",
                System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            if (match.Success)
            {
                var candidate = match.Groups[1].Value.Trim().Trim('*', '"', '\'');
                if (candidate.Length >= 5 && !IsGenericDocumentTitle(candidate))
                {
                    realTopic = candidate;
                    break;
                }
            }
        }

        // Nếu không có dòng tiền tố, thử lấy từ extractedTitle hoặc fileName nếu không generic
        if (string.IsNullOrWhiteSpace(realTopic))
        {
            if (!IsGenericDocumentTitle(extractedTitle)) realTopic = extractedTitle!.Trim();
            else if (!string.IsNullOrWhiteSpace(fileName))
            {
                var nameNoExt = Path.GetFileNameWithoutExtension(fileName).Replace('_', ' ').Replace('-', ' ').Trim();
                if (!IsGenericDocumentTitle(nameNoExt)) realTopic = nameNoExt;
            }
        }

        bool hasH1 = false;
        foreach (var rawLine in lines)
        {
            var l = rawLine.Trim();
            if (string.IsNullOrWhiteSpace(l))
            {
                sb.AppendLine();
                continue;
            }

            // Nếu đã là markdown header có sẵn
            if (l.StartsWith('#'))
            {
                if (l.StartsWith("# ")) hasH1 = true;
                sb.AppendLine(l);
                continue;
            }

            // Nhận diện CHƯƠNG / PHẦN -> Cấp #
            if (System.Text.RegularExpressions.Regex.IsMatch(l, @"^(?:CHƯƠNG|PHẦN)\s+\d+[:\s\-]*(.*)$", System.Text.RegularExpressions.RegexOptions.IgnoreCase))
            {
                sb.AppendLine($"\n# {l}\n");
                hasH1 = true;
                continue;
            }

            // Nhận diện Mục La Mã hoặc Số thập phân: I. / II. / 1.1 / 2.1 / MỤC -> Cấp ##
            if (System.Text.RegularExpressions.Regex.IsMatch(l, @"^(?:[I|V|X]+\.|\d+\.\d+|\d+\.)\s+(.+)$") && l.Length < 110)
            {
                sb.AppendLine($"\n## {l}\n");
                continue;
            }

            // Nhận diện dòng IN HOA độc lập đóng vai trò tiêu đề mục (< 75 ký tự, không có dấu chấm cuối)
            if (l.Length >= 4 && l.Length <= 75 && !l.EndsWith('.') && !l.EndsWith(':') &&
                l.Count(char.IsUpper) > l.Length * 0.65 && !l.Contains("PAGEREF", StringComparison.OrdinalIgnoreCase))
            {
                sb.AppendLine($"\n### {l}\n");
                continue;
            }

            sb.AppendLine(rawLine);
        }

        var result = sb.ToString().Trim();

        // Nếu chưa có H1 và đã tìm được tên đề tài thực, thêm vào đầu
        if (!hasH1 && !string.IsNullOrWhiteSpace(realTopic))
        {
            result = $"# {realTopic}\n\n{result}";
        }

        return result;
    }
}
