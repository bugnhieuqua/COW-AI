using System.Text;
using System.Text.Json;

namespace COW_AI.Services;

public class PollinationsService
{
    private readonly string _baseUrl;
    private readonly IHttpClientFactory? _httpClientFactory;

    public PollinationsService(IConfiguration config, IHttpClientFactory? httpClientFactory = null)
    {
        var url = config["Pollinations:BaseUrl"] ?? "https://image.pollinations.ai/prompt/";
        if (!url.EndsWith("/"))
        {
            url += "/";
        }
        _baseUrl = url;
        _httpClientFactory = httpClientFactory;
    }

    /// <summary>
    /// Tạo URL hình ảnh thông qua dịch vụ Pollinations AI.
    /// Hỗ trợ tham số kích thước linh hoạt và mô hình Flux chất lượng cao.
    /// </summary>
    public string GetImageUrl(string prompt, int width = 1024, int height = 1024, string model = "flux")
    {
        var cleanPrompt = prompt?.Trim() ?? string.Empty;
        var encodedPrompt = Uri.EscapeDataString(cleanPrompt);
        return $"{_baseUrl}{encodedPrompt}?width={width}&height={height}&model={model}&nologo=true";
    }

    /// <summary>
    /// Gửi yêu cầu Chat và trả về luồng dữ liệu SSE (Server-Sent Events) từ Pollinations Text AI (Miễn phí 100%, 0 Key, 24/7).
    /// </summary>
    public async Task<Stream> StreamChatAsync(
        string prompt, 
        string? model = null, 
        float? temperature = null, 
        int? maxTokens = null, 
        CancellationToken cancellationToken = default)
    {
        var client = _httpClientFactory?.CreateClient("PollinationsText") ?? new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var modelToUse = string.IsNullOrWhiteSpace(model) ? "openai" : model;

        try
        {
            var payload = new
            {
                model = modelToUse,
                messages = new[]
                {
                    new { role = "user", content = prompt }
                },
                stream = true,
                temperature = temperature ?? 0.7f,
                max_tokens = maxTokens ?? 2048
            };

            var jsonContent = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json");

            var request = new HttpRequestMessage(HttpMethod.Post, "https://text.pollinations.ai/openai")
            {
                Content = jsonContent
            };

            var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, cancellationToken);
            if (response.IsSuccessStatusCode)
            {
                return await response.Content.ReadAsStreamAsync(cancellationToken);
            }
        }
        catch
        {
            // Fallback sang GET bên dưới
        }

        // Tầng Fallback 2: GET trực tiếp từ endpoint text.pollinations.ai/{prompt}
        var getUrl = $"https://text.pollinations.ai/{Uri.EscapeDataString(prompt)}";
        var getRes = await client.GetAsync(getUrl, cancellationToken);
        var directText = await getRes.Content.ReadAsStringAsync(cancellationToken);

        var sseChunk = JsonSerializer.Serialize(new
        {
            choices = new[]
            {
                new
                {
                    delta = new { content = directText },
                    index = 0
                }
            }
        });

        var sseRaw = $"data: {sseChunk}\n\ndata: [DONE]\n\n";
        return new MemoryStream(Encoding.UTF8.GetBytes(sseRaw));
    }
}
