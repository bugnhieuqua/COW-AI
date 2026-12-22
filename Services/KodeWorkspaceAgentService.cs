using System.Collections.Concurrent;
using System.Runtime.CompilerServices;
using System.Text;
using System.Text.Json;
using System.Threading.Channels;
using COW_AI.Data;
using COW_AI.Models;
using COW_AI.Services.AgentTools;
using Kode.Agent.Sdk.Core.Abstractions;
using Kode.Agent.Sdk.Core.Agent;
using Kode.Agent.Sdk.Core.Types;
using Kode.Agent.Sdk.Infrastructure.Providers;
using Kode.Agent.Sdk.Infrastructure.Sandbox;
using Kode.Agent.Sdk.Tools;
using Kode.Agent.Store.Json;
using Kode.Agent.Tools.Builtin;
using Microsoft.EntityFrameworkCore;

namespace COW_AI.Services;

/// <summary>
/// AI Agent tự trị tích hợp Kode.Agent.Sdk (v0.1.3), bị khóa 1-1 vào Workspace của từng phiên Chat,
/// kết hợp NLP Intent Classifier + RAG Hybrid + Safe Trash.
/// </summary>
public sealed class KodeWorkspaceAgentService
{
    private readonly IConfiguration _config;
    private readonly IWebHostEnvironment _env;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly WorkspaceRagService _ragService;
    private readonly AgentIntentClassifier _intentClassifier;
    private readonly ILoggerFactory _loggerFactory;
    private readonly ILogger<KodeWorkspaceAgentService> _logger;

    private readonly ConcurrentDictionary<string, string> _agentToSession = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, PendingToolApproval> _pendingApprovals = new(StringComparer.OrdinalIgnoreCase);

    private sealed record PendingToolApproval(
        string ApprovalId,
        string SessionId,
        string CallId,
        string ToolName,
        Agent Agent,
        Func<string, PermissionRespondOptions?, Task>? Respond,
        TaskCompletionSource<bool> DecisionTcs);

    public KodeWorkspaceAgentService(
        IConfiguration config,
        IWebHostEnvironment env,
        IServiceScopeFactory scopeFactory,
        WorkspaceRagService ragService,
        AgentIntentClassifier intentClassifier,
        ILoggerFactory loggerFactory)
    {
        _config = config;
        _env = env;
        _scopeFactory = scopeFactory;
        _ragService = ragService;
        _intentClassifier = intentClassifier;
        _loggerFactory = loggerFactory;
        _logger = loggerFactory.CreateLogger<KodeWorkspaceAgentService>();
    }

    public string? ResolveSessionIdByAgent(string agentId)
    {
        return _agentToSession.TryGetValue(agentId, out var sid) ? sid : null;
    }

    public async Task<(bool Found, bool Approved, string Message)> ResolveToolApprovalAsync(
        string approvalId,
        bool approved,
        string? note = null)
    {
        if (!_pendingApprovals.TryRemove(approvalId, out var pending))
        {
            return (false, false, "Yêu cầu xác nhận đã hết hạn hoặc không tồn tại.");
        }

        try
        {
            if (pending.Respond != null)
            {
                await pending.Respond(
                    approved ? "allow" : "deny",
                    string.IsNullOrWhiteSpace(note) ? null : new PermissionRespondOptions { Note = note });
            }
            else if (approved)
            {
                await pending.Agent.ApproveToolCallAsync(pending.CallId);
            }
            else
            {
                await pending.Agent.DenyToolCallAsync(pending.CallId, note ?? "Người dùng từ chối thao tác.");
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Lỗi phản hồi Permission cho CallId {CallId}", pending.CallId);
        }
        finally
        {
            pending.DecisionTcs.TrySetResult(approved);
        }

        return (true, approved, approved
            ? $"Đã phê duyệt tool `{pending.ToolName}`."
            : $"Đã từ chối tool `{pending.ToolName}`.");
    }

    private static string[] ResolveActiveTools(WorkspaceAgentIntent intent, bool isLocal)
    {
        if (!isLocal)
        {
            return new[]
            {
                "fs_list", "fs_glob", "fs_read", "fs_grep",
                "fs_write", "fs_edit", "fs_rm",
                "bash_run", "todo_read", "todo_write",
                "rag_search", "find_duplicates", "safe_delete_to_trash", "restore_from_trash"
            };
        }

        // Kode.Agent.Sdk giữ nguyên metadata.tools khi ResumeFromStoreAsync, nên luôn đăng ký đủ bộ công cụ cốt lõi
        // để các lượt đọc -> xóa/sửa kế tiếp trên cùng session luôn gọi và khôi phục được safe_delete_to_trash / fs_write.
        return intent == WorkspaceAgentIntent.BuildVerify
            ? new[] { "bash_run", "fs_list", "fs_read", "fs_write", "fs_edit", "safe_delete_to_trash", "restore_from_trash" }
            : new[] { "fs_list", "fs_read", "fs_write", "fs_edit", "rag_search", "find_duplicates", "safe_delete_to_trash", "restore_from_trash" };
    }

    public async IAsyncEnumerable<string> StreamWorkspaceAgentSseAsync(
        WorkspaceSession workspace,
        string userPrompt,
        string? uiModel,
        float? temperature,
        int? maxTokens,
        [EnumeratorCancellation] CancellationToken cancellationToken = default)
    {
        var intent = _intentClassifier.Analyze(userPrompt);

        // Fast-Path xác định 100% từ đĩa cứng cho câu hỏi thuần liệt kê tệp trong thư mục
        // (Loại bỏ tuyệt đối ảo giác thêm tệp ảo như index.html/README.md và rò rỉ tên hàm fs_list)
        if (intent.IsPureListingQuery)
        {
            var realCount = _ragService.CountRealWorkspaceFiles(workspace.RootPath);
            await UpdateWorkspaceIndexStatsAsync(workspace.SessionId, realCount, cancellationToken);
            yield return FormatSseAgentStep(
                "end",
                "fs_list",
                "disk_ground_truth",
                $"Đã đối chiếu trực tiếp ổ đĩa: {realCount} tệp hợp lệ trong `{workspace.FolderName}`.",
                "Completed");
            yield return FormatSseContentDelta(_ragService.BuildMarkdownDirectoryListing(workspace.RootPath, workspace.FolderName));
            yield return "data: [DONE]\n\n";
            yield break;
        }

        var (provider, resolvedModel, providerLabel, isLocal) = ResolveProviderAndModel(uiModel, intent.Intent);

        if (isLocal)
        {
            var isUp = await OllamaService.EnsureOllamaRunningAsync(_logger, cancellationToken);
            if (!isUp)
            {
                yield return FormatSseAgentStep("error", "local_ai", "", "Không thể kết nối đến Ollama daemon (localhost:11434).", null);
                yield return FormatSseContentDelta("\n\n> ⚠️ **Không thể kết nối Local AI (localhost:11434):** Hệ thống không phát hiện thấy dịch vụ Ollama đang chạy và không thể tự khởi động. Vui lòng kiểm tra lại ứng dụng Ollama hoặc mở terminal và chạy `ollama serve`.\n");
                yield return "data: [DONE]\n\n";
                yield break;
            }
        }

        // Đảm bảo chỉ mục RAG sẵn sàng trước khi Agent chạy và đồng bộ đúng tổng số tệp thực tế trên đĩa
        var liveDiskFileCount = _ragService.CountRealWorkspaceFiles(workspace.RootPath);
        if (!workspace.LastIndexedAt.HasValue || (DateTime.UtcNow - workspace.LastIndexedAt.Value) > TimeSpan.FromMinutes(10) || workspace.FileCount != liveDiskFileCount)
        {
            yield return FormatSseAgentStep("info", "rag_index", "", $"Đang đồng bộ chỉ mục ({liveDiskFileCount} tệp thực tế) cho `{workspace.FolderName}`...", null);
            try
            {
                await _ragService.IndexWorkspaceAsync(workspace.RootPath, cancellationToken);
                await UpdateWorkspaceIndexStatsAsync(workspace.SessionId, liveDiskFileCount, cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Pre-index RAG thất bại cho {Root}", workspace.RootPath);
                await UpdateWorkspaceIndexStatsAsync(workspace.SessionId, liveDiskFileCount, cancellationToken);
            }
        }

        yield return FormatSseAgentStep("info", "agent_init", "", $"Khởi động Agent `{providerLabel}` ({resolvedModel}) trong `{workspace.FolderName}`...", null);

        var kodeStoreRoot = Path.Combine(_env.ContentRootPath, "App_Data", "KodeAgents");
        Directory.CreateDirectory(kodeStoreRoot);

        var agentId = string.IsNullOrWhiteSpace(workspace.AgentId)
            ? $"ws_{WorkspaceRagService.SanitizeSegment(workspace.SessionId)}"
            : workspace.AgentId;
        _agentToSession[agentId] = workspace.SessionId;

        var toolRegistry = new ToolRegistry();
        toolRegistry.RegisterBuiltinTools();
        toolRegistry.Register(new RagSearchTool(_ragService));
        toolRegistry.Register(new FindDuplicatesTool(_ragService));
        toolRegistry.Register(new SafeDeleteToTrashTool(_ragService, ResolveSessionIdByAgent));
        toolRegistry.Register(new RestoreFromTrashTool(_ragService, ResolveSessionIdByAgent));

        var enabledTools = ResolveActiveTools(intent.Intent, isLocal);

        var requireApproval = workspace.AutoApprove
            ? Array.Empty<string>()
            : new[] { "fs_rm", "bash_run", "safe_delete_to_trash" };

        var permissions = new PermissionConfig
        {
            Mode = "auto",
            AllowTools = ["*"],
            RequireApprovalTools = requireApproval
        };

        var sandboxOptions = new SandboxOptions
        {
            WorkingDirectory = workspace.RootPath,
            EnforceBoundary = true,
            Timeout = TimeSpan.FromMinutes(2)
        };

        var systemPrompt = BuildWorkspaceSystemPrompt(workspace, intent);
        var deps = new AgentDependencies
        {
            Store = new JsonAgentStore(kodeStoreRoot),
            SandboxFactory = new LocalSandboxFactory(),
            ToolRegistry = toolRegistry,
            ModelProvider = provider,
            LoggerFactory = _loggerFactory
        };

        var config = new AgentConfig
        {
            Model = resolvedModel,
            SystemPrompt = systemPrompt,
            MaxIterations = 16,
            MaxTokens = maxTokens ?? 4096,
            Temperature = temperature ?? 0.2,
            Tools = enabledTools,
            Permissions = permissions,
            SandboxOptions = sandboxOptions,
            ToolTimeout = TimeSpan.FromSeconds(60)
        };

        Agent agent;
        var agentStoreDir = Path.Combine(kodeStoreRoot, agentId);
        var agentMetaFile = Path.Combine(agentStoreDir, "meta.json");
        var fpFile = Path.Combine(agentStoreDir, "disk_fingerprint.txt");
        var currentDiskFp = _ragService.ComputeWorkspaceDiskFingerprint(workspace.RootPath);
        var savedDiskFp = File.Exists(fpFile) ? (await File.ReadAllTextAsync(fpFile, cancellationToken)).Trim() : string.Empty;
        bool diskChangedOutside = File.Exists(agentMetaFile) && !string.Equals(savedDiskFp, currentDiskFp, StringComparison.Ordinal);

        bool toolsStale = false;
        if (File.Exists(agentMetaFile) && !diskChangedOutside)
        {
            try
            {
                var metaJsonText = await File.ReadAllTextAsync(agentMetaFile, cancellationToken);
                using var metaDoc = JsonDocument.Parse(metaJsonText);
                if (metaDoc.RootElement.TryGetProperty("metadata", out var md) &&
                    md.TryGetProperty("tools", out var toolsEl) &&
                    toolsEl.ValueKind == JsonValueKind.Array)
                {
                    var savedToolNames = toolsEl.EnumerateArray()
                        .Select(t => t.TryGetProperty("name", out var n) ? n.GetString() : null)
                        .Where(n => !string.IsNullOrWhiteSpace(n))
                        .ToHashSet(StringComparer.OrdinalIgnoreCase);
                    toolsStale = enabledTools.Any(reqTool => !savedToolNames.Contains(reqTool));
                }
            }
            catch { toolsStale = true; }
        }

        if (diskChangedOutside || toolsStale)
        {
            _logger.LogInformation("Làm mới ngữ cảnh Agent {AgentId} ({Reason}) cho thư mục {Folder}.",
                agentId, toolsStale ? "cập nhật danh sách tool" : "tệp trên đĩa đã thay đổi", workspace.FolderName);
            try { Directory.Delete(agentStoreDir, recursive: true); } catch { /* ignore */ }
        }

        if (File.Exists(agentMetaFile) && !diskChangedOutside && !toolsStale)
        {
            try
            {
                agent = await Agent.ResumeFromStoreAsync(
                    agentId,
                    deps,
                    options: null,
                    overrides: new AgentConfigOverrides
                    {
                        Model = resolvedModel,
                        SystemPrompt = systemPrompt,
                        MaxIterations = 16,
                        MaxTokens = maxTokens ?? 4096,
                        Temperature = temperature ?? 0.2,
                        Tools = enabledTools,
                        Permissions = permissions,
                        SandboxOptions = sandboxOptions,
                        ToolTimeout = TimeSpan.FromSeconds(60)
                    },
                    cancellationToken: cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Không resume được agent {AgentId}, tạo mới.", agentId);
                agent = await Agent.CreateAsync(agentId, config, deps, cancellationToken);
            }
        }
        else
        {
            agent = await Agent.CreateAsync(agentId, config, deps, cancellationToken);
        }

        try
        {
            Directory.CreateDirectory(agentStoreDir);
            await File.WriteAllTextAsync(fpFile, currentDiskFp, cancellationToken);
        }
        catch { /* non-fatal */ }

        var sseChannel = Channel.CreateUnbounded<string>();
        var pendingForRun = new ConcurrentBag<TaskCompletionSource<bool>>();

        using var controlSub = agent.EventBus.OnControl<PermissionRequiredEvent>(evt =>
        {
            if (workspace.AutoApprove)
            {
                _ = evt.Respond?.Invoke("allow", new PermissionRespondOptions { Note = "AutoApprove bật" });
                sseChannel.Writer.TryWrite(FormatSseAgentStep("info", evt.Call.Name, evt.Call.Id, $"Tự động cho phép `{evt.Call.Name}`", null));
                return;
            }

            var approvalId = Guid.NewGuid().ToString("N")[..12];
            var tcs = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            var entry = new PendingToolApproval(approvalId, workspace.SessionId, evt.Call.Id, evt.Call.Name, agent, evt.Respond, tcs);
            _pendingApprovals[approvalId] = entry;
            pendingForRun.Add(tcs);

            var preview = ExtractSnapshotJson(evt.Call);
            sseChannel.Writer.TryWrite(FormatSsePermissionRequired(approvalId, evt.Call.Id, evt.Call.Name, preview));
        });

        using var runCts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        runCts.CancelAfter(TimeSpan.FromMinutes(3));

        using var errorSub = agent.EventBus.OnMonitor<ErrorEvent>(evt =>
        {
            sseChannel.Writer.TryWrite(FormatSseAgentStep("error", evt.Phase, "", evt.Message, null));
            if (string.Equals(evt.Severity, "error", StringComparison.OrdinalIgnoreCase))
            {
                sseChannel.Writer.TryWrite(FormatSseContentDelta($"\n\n> ⚠️ **Lỗi kết nối mô hình/công cụ ({evt.Phase}):** {evt.Message}"));
                sseChannel.Writer.TryComplete();
                try { runCts.Cancel(); } catch { }
            }
        });

        var currentFilesSnapshot = BuildQuickFileTreeSummary(workspace.RootPath);
        var currentFileCount = _ragService.CountRealWorkspaceFiles(workspace.RootPath);
        var agentInputPrompt = intent.IsMutating
            ? $@"{userPrompt}

[TRẠNG THÁI TỆP THỰC TẾ TRÊN ĐĨA HIỆN TẠI - TỔNG {currentFileCount} TỆP]:
{currentFilesSnapshot}
BẮT BUỘC gọi tool trực tiếp (`safe_delete_to_trash`, `fs_write`, `fs_edit`, ...) tác động thật lên các tệp ở trên — không trả lời dựa theo lịch sử cũ, không bịa tệp không tồn tại và không gợi ý người dùng tự gọi tên hàm nội bộ."
            : $@"{userPrompt}

[DANH SÁCH TỆP THỰC TẾ TRÊN ĐĨA HIỆN TẠI - TỔNG {currentFileCount} TỆP]:
{currentFilesSnapshot}
QUY TẮC BẮT BUỘC: Chỉ đề cập đúng các tệp có thật trong danh sách trên. Tuyệt đối KHÔNG tự bịa thêm tệp không tồn tại (như index.html, README.md nếu không có trong danh sách) và KHÔNG khuyên người dùng tự gọi các tên hàm nội bộ như `fs_list` hay `fs_read`.";

        string? preScanDupJson = null;
        if (intent.Intent == WorkspaceAgentIntent.DuplicateAuditCleanup)
        {
            try
            {
                preScanDupJson = await _ragService.FindDuplicatesAsync(workspace.RootPath, cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Pre-scan find_duplicates thất bại.");
            }
        }

        if (!string.IsNullOrWhiteSpace(preScanDupJson))
        {
            yield return FormatSseAgentStep("end", "find_duplicates", "pre_scan", preScanDupJson, "Completed");
            agentInputPrompt = $@"{userPrompt}

[DỮ LIỆU QUÉT TRÙNG LẶP THỰC TẾ TỪ `find_duplicates`]:
```json
{preScanDupJson}
```
HÃY HÀNH ĐỘNG NGAY: Dựa vào `exactDuplicateGroups` / `codeClones` ở trên, nếu người dùng yêu cầu xóa/dọn bản thừa và có `duplicatePaths`, hãy gọi NGAY tool `safe_delete_to_trash(paths: [...], reason: ""..."")` ngay bây giờ (giữ lại `keepPath`).";
        }

        var producerTask = Task.Run(async () =>
        {
            var completedMutatingTools = 0;

            async Task<string> ConsumeAgentTurnAsync(string promptToSend, bool streamTextToUi = true)
            {
                var since = agent.EventBus.GetLastBookmark();
                var anyTextStreamed = false;
                var turnText = new StringBuilder();

                await foreach (var envelope in agent.ChatStreamAsync(
                    promptToSend,
                    new Agent.StreamOptions { Since = since },
                    runCts.Token))
                {
                    switch (envelope.Event)
                    {
                        case TextChunkEvent textEvt:
                            if (!string.IsNullOrEmpty(textEvt.Delta))
                            {
                                anyTextStreamed = true;
                                turnText.Append(textEvt.Delta);
                                if (streamTextToUi)
                                {
                                    sseChannel.Writer.TryWrite(FormatSseContentDelta(textEvt.Delta));
                                }
                            }
                            break;

                        case TextChunkEndEvent textEnd:
                            if (!anyTextStreamed && !string.IsNullOrEmpty(textEnd.Text))
                            {
                                anyTextStreamed = true;
                                turnText.Append(textEnd.Text);
                                if (streamTextToUi)
                                {
                                    sseChannel.Writer.TryWrite(FormatSseContentDelta(textEnd.Text));
                                }
                            }
                            break;

                        case ToolStartEvent startEvt:
                            sseChannel.Writer.TryWrite(FormatSseAgentStep(
                                "start",
                                startEvt.Call.Name,
                                startEvt.Call.Id,
                                ExtractSnapshotJson(startEvt.Call),
                                null));
                            break;

                        case ToolEndEvent endEvt:
                            var summaryJson = ExtractSnapshotJson(endEvt.Call);
                            sseChannel.Writer.TryWrite(FormatSseAgentStep(
                                "end",
                                endEvt.Call.Name,
                                endEvt.Call.Id,
                                summaryJson,
                                endEvt.Call.State.ToString()));

                            if (endEvt.Call.State == ToolCallState.Completed)
                            {
                                if (IsMutatingToolName(endEvt.Call.Name))
                                {
                                    completedMutatingTools++;
                                }
                                if (string.Equals(endEvt.Call.Name, "safe_delete_to_trash", StringComparison.OrdinalIgnoreCase) ||
                                    string.Equals(endEvt.Call.Name, "restore_from_trash", StringComparison.OrdinalIgnoreCase))
                                {
                                    sseChannel.Writer.TryWrite(FormatSseTrashUpdated(workspace.SessionId));
                                }
                            }
                            break;

                        case ToolErrorEvent errEvt:
                            sseChannel.Writer.TryWrite(FormatSseAgentStep(
                                "error",
                                errEvt.Call.Name,
                                errEvt.Call.Id,
                                errEvt.Error,
                                null));
                            break;

                        case DoneEvent doneEvt:
                            if (doneEvt.Reason == "interrupted" && !pendingForRun.IsEmpty)
                            {
                                await Task.WhenAll(pendingForRun.Select(t => t.Task)).WaitAsync(runCts.Token);
                                while (!pendingForRun.IsEmpty) pendingForRun.TryTake(out _);
                                if (agent.RuntimeState == AgentRuntimeState.Paused)
                                {
                                    await agent.ResumeAsync(runCts.Token);
                                    continue;
                                }
                            }
                            break;
                    }
                }

                return turnText.ToString();
            }

            try
            {
                var firstTurnText = await ConsumeAgentTurnAsync(agentInputPrompt);
                if (!intent.IsMutating)
                {
                    var hallucinatedFiles = DetectHallucinatedFileNames(firstTurnText, workspace.RootPath);
                    var leakedInternalTool = RegexContainsInternalToolLeak(firstTurnText);
                    if (hallucinatedFiles.Count > 0 || leakedInternalTool)
                    {
                        var realFiles = ListWorkspaceRelativeFiles(workspace.RootPath);
                        var realInline = realFiles.Count == 0
                            ? "(thư mục hiện đang trống)"
                            : string.Join(", ", realFiles.Select(f => $"`{f}`"));
                        var warnParts = new List<string>();
                        if (hallucinatedFiles.Count > 0)
                        {
                            var fakeInline = string.Join(", ", hallucinatedFiles.Select(f => $"`{f}`"));
                            warnParts.Add($"Các tệp {fakeInline} **không tồn tại** trên ổ đĩa.");
                        }
                        sseChannel.Writer.TryWrite(FormatSseContentDelta(
                            $"\n\n> 🛡️ **Đối soát thực tế trên đĩa (`{workspace.FolderName}`):** {(warnParts.Count > 0 ? string.Join(" ", warnParts) + " " : "")}Hiện thư mục chỉ có chính xác **{realFiles.Count} tệp**: {realInline}."));
                    }
                }
                if (intent.IsMutating && completedMutatingTools == 0)
                {
                    var remainingFiles = ListWorkspaceRelativeFiles(workspace.RootPath);
                    bool shouldRetry = !intent.IsDestructive || remainingFiles.Count > 0 || IsConfirmationStall(firstTurnText);

                    string retryTurnText = string.Empty;
                    if (shouldRetry)
                    {
                        var liveSummary = remainingFiles.Count == 0
                            ? "(Thư mục hiện đang trống)"
                            : string.Join("\n", remainingFiles.Select(f => "- " + f));

                        sseChannel.Writer.TryWrite(FormatSseAgentStep(
                            "info",
                            "verify_retry",
                            "",
                            "Chưa có tool ghi/xóa nào được thực thi ở lượt đầu — đang yêu cầu Agent gọi tool trực tiếp trên đĩa...",
                            null));

                        var nudgePrompt = workspace.AutoApprove
                            ? $@"[SYSTEM VERIFICATION ERROR] Lượt vừa rồi KHÔNG có tool ghi/xóa nào thực thi (`completedMutatingTools = 0`). Không được trả lời suông như đã làm xong.
CÁC TỆP THỰC TẾ VẪN CÒN TRÊN ĐĨA:
{liveSummary}
Hãy GỌI NGAY `safe_delete_to_trash` / `fs_write` / `fs_edit` qua `tool_calls` ngay bây giờ (Auto-Approve đã bật, KHÔNG hỏi lại)."
                            : $@"[SYSTEM VERIFICATION ERROR] Lượt vừa rồi KHÔNG có tool ghi/xóa nào thực thi.
CÁC TỆP THỰC TẾ VẪN CÒN TRÊN ĐĨA:
{liveSummary}
Hãy GỌI NGAY `tool_calls` trực tiếp (UI sandbox sẽ tự hiển thị nút phê duyệt nếu cần).";

                        retryTurnText = await ConsumeAgentTurnAsync(nudgePrompt, streamTextToUi: false);
                    }

                    if (completedMutatingTools == 0)
                    {
                        var afterCheck = ListWorkspaceRelativeFiles(workspace.RootPath);
                        if (!intent.IsDestructive || afterCheck.Count > 0)
                        {
                            // Chỉ cho phép fallback xóa đúng tệp người dùng chỉ định; TUYỆT ĐỐI không gom "xóa file" thành xóa toàn bộ thư mục.
                            if (intent.IsDestructive && afterCheck.Count > 0)
                            {
                                var combinedReply = string.IsNullOrWhiteSpace(retryTurnText)
                                    ? firstTurnText
                                    : (firstTurnText + "\n" + retryTurnText);
                                var targetsToDelete = ResolveExplicitDeleteTargets(userPrompt ?? string.Empty, combinedReply, afterCheck);
                                var movedList = new List<string>();
                                foreach (var rel in targetsToDelete)
                                {
                                    try
                                    {
                                        var (entry, _) = await _ragService.SoftDeleteToTrashAsync(
                                            workspace.RootPath,
                                            workspace.SessionId,
                                            rel,
                                            "Tự động chuyển vào thùng rác an toàn theo đúng tên tệp được yêu cầu",
                                            CancellationToken.None);
                                        movedList.Add(rel);
                                    }
                                    catch (Exception ex)
                                    {
                                        _logger.LogWarning(ex, "Lỗi auto fallback soft delete cho {Rel}", rel);
                                    }
                                }

                                if (movedList.Count > 0)
                                {
                                    completedMutatingTools += movedList.Count;
                                    sseChannel.Writer.TryWrite(FormatSseTrashUpdated(workspace.SessionId));
                                    sseChannel.Writer.TryWrite(FormatSseAgentStep(
                                        "end",
                                        "safe_delete_to_trash",
                                        "auto_fallback",
                                        $"Tự động chuyển {movedList.Count} tệp vào .cowai_trash",
                                        "Completed"));

                                    var filesInline = string.Join(", ", movedList.Take(10).Select(f => $"`{f}`"));
                                    sseChannel.Writer.TryWrite(FormatSseContentDelta(
                                        $"\n\n> 🛡️ **Tự động bảo đảm đĩa:** Hệ thống COW.AI đã chuyển an toàn **{movedList.Count} tệp** ({filesInline}) vào `.cowai_trash` đúng theo yêu cầu. Bạn có thể khôi phục bất cứ lúc nào qua nút Hoàn tác."));
                                }
                            }

                            if (completedMutatingTools == 0 && intent.Intent == WorkspaceAgentIntent.WriteCreate)
                            {
                                var extractedFiles = TryExtractMarkdownFileWrites(
                                    string.IsNullOrWhiteSpace(retryTurnText) ? firstTurnText : (firstTurnText + "\n" + retryTurnText),
                                    userPrompt ?? string.Empty);
                                var writtenList = new List<string>();
                                var fullRoot = Path.GetFullPath(workspace.RootPath).TrimEnd('\\', '/') + Path.DirectorySeparatorChar;

                                foreach (var (relPath, fileContent) in extractedFiles)
                                {
                                    try
                                    {
                                        var cleanRel = relPath.Replace('\\', '/').TrimStart('/');
                                        if (string.IsNullOrWhiteSpace(cleanRel) || cleanRel.Contains("..")) continue;
                                        var targetFull = Path.GetFullPath(Path.Combine(workspace.RootPath, cleanRel.Replace('/', Path.DirectorySeparatorChar)));
                                        if (!targetFull.StartsWith(fullRoot, StringComparison.OrdinalIgnoreCase)) continue;

                                        var parentDir = Path.GetDirectoryName(targetFull);
                                        if (!string.IsNullOrEmpty(parentDir)) Directory.CreateDirectory(parentDir);

                                        await File.WriteAllTextAsync(targetFull, fileContent, Encoding.UTF8, CancellationToken.None);
                                        writtenList.Add(cleanRel);
                                    }
                                    catch (Exception ex)
                                    {
                                        _logger.LogWarning(ex, "Lỗi auto fallback fs_write cho {Rel}", relPath);
                                    }
                                }

                                if (writtenList.Count > 0)
                                {
                                    completedMutatingTools += writtenList.Count;
                                    sseChannel.Writer.TryWrite(FormatSseAgentStep(
                                        "end",
                                        "fs_write",
                                        "auto_fallback",
                                        $"Đã tự động ghi {writtenList.Count} tệp từ mã nguồn phản hồi: {string.Join(", ", writtenList)}",
                                        "Completed"));

                                    var filesInline = string.Join(", ", writtenList.Take(10).Select(f => $"`{f}`"));
                                    sseChannel.Writer.TryWrite(FormatSseContentDelta(
                                        $"\n\n> 🛡️ **Tự động ghi tệp vào thư mục dự án:** Đã ghi thành công {writtenList.Count} tệp ({filesInline}) vào `{workspace.FolderName}`."));
                                }
                            }

                            if (completedMutatingTools == 0)
                            {
                                var fileListInline = afterCheck.Count > 0
                                    ? string.Join(", ", afterCheck.Take(10).Select(f => $"`{f}`"))
                                    : "(chưa có tệp mới)";
                                sseChannel.Writer.TryWrite(FormatSseAgentStep(
                                    "error",
                                    "disk_verify",
                                    "",
                                    $"Chưa có thao tác ghi/xóa thực tế nào chạy trên đĩa (còn {afterCheck.Count} tệp).",
                                    null));
                                sseChannel.Writer.TryWrite(FormatSseContentDelta(
                                    $"\n\n> ⚠️ **Xác minh thực tế trên đĩa:** Mô hình AI chưa phát lệnh tool hợp lệ nên **chưa có tệp nào bị xóa/ghi trên ổ đĩa**. Hiện vẫn còn **{afterCheck.Count}** tệp: {fileListInline}. Hãy thử gửi lại yêu cầu cụ thể hoặc chuyển sang model khác."));
                            }
                        }
                    }
                }
            }
            catch (OperationCanceledException)
            {
                // Cancelled cleanly
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Lỗi thực thi KodeWorkspaceAgentService cho session {SessionId}", workspace.SessionId);
                sseChannel.Writer.TryWrite(FormatSseContentDelta($"\n\n> ⚠️ **Lỗi AI Agent:** {ex.Message}"));
            }
            finally
            {
                foreach (var p in pendingForRun) p.TrySetResult(false);
                sseChannel.Writer.TryComplete();
            }
        }, CancellationToken.None);

        await using (agent)
        {
            await foreach (var line in sseChannel.Reader.ReadAllAsync(cancellationToken))
            {
                yield return line;
            }
            await producerTask;
        }

        // Cập nhật lại chỉ mục RAG & dấu vân tay đĩa nếu Agent vừa sửa/xóa/tạo file
        if (intent.IsMutating)
        {
            try
            {
                await _ragService.IndexWorkspaceAsync(workspace.RootPath, CancellationToken.None);
                var updatedCount = _ragService.CountRealWorkspaceFiles(workspace.RootPath);
                await UpdateWorkspaceIndexStatsAsync(workspace.SessionId, updatedCount, CancellationToken.None);
                var newFp = _ragService.ComputeWorkspaceDiskFingerprint(workspace.RootPath);
                Directory.CreateDirectory(agentStoreDir);
                await File.WriteAllTextAsync(fpFile, newFp, CancellationToken.None);
            }
            catch { /* non-fatal */ }
        }

        yield return "data: [DONE]\n\n";
    }

    private (IModelProvider Provider, string ResolvedModel, string Label, bool IsLocal) ResolveProviderAndModel(
        string? uiModel,
        WorkspaceAgentIntent intent)
    {
        var openRouterKey = _config["OpenRouter:ApiKey"]
            ?? _config["OPENROUTER_API_KEY"]
            ?? Environment.GetEnvironmentVariable("OpenRouter__ApiKey")
            ?? Environment.GetEnvironmentVariable("OPENROUTER_API_KEY");

        bool hasValidOpenRouter = !string.IsNullOrWhiteSpace(openRouterKey)
            && !openRouterKey.Contains("xxxxxxxx", StringComparison.OrdinalIgnoreCase)
            && !openRouterKey.Contains("your_", StringComparison.OrdinalIgnoreCase)
            && !openRouterKey.Contains("placeholder", StringComparison.OrdinalIgnoreCase);

        var keyLower = (uiModel ?? "auto").Trim().ToLowerInvariant();
        
        // Người dùng chỉ định ưu tiên cao nhất cho Local AI!
        // Mọi tùy chọn auto, cow-ai, local, coder, deepseek hoặc khi không có Cloud API key -> dùng 100% Local AI.
        bool explicitlyRequestedCloud = (keyLower is "gemini" or "omniroute" or "llama3" || keyLower.Contains("cloud"))
            && hasValidOpenRouter;

        if (explicitlyRequestedCloud)
        {
            var resolvedCloud = keyLower switch
            {
                "gemini" => _config["OpenRouter:DefaultModel"] ?? "google/gemini-2.0-flash-exp:free",
                "deepseek" => _config["OpenRouter:CodeGenModel"] ?? "deepseek/deepseek-r1:free",
                "llama3" or "llama" => _config["OpenRouter:SummaryModel"] ?? "meta-llama/llama-3-8b-instruct:free",
                "omniroute" => _config["OpenRouter:OmniRouteModel"] ?? "openrouter/auto",
                _ => uiModel!.Trim()
            };

            var cloudBase = (_config["OpenRouter:BaseUrl"] ?? "https://openrouter.ai/api/").TrimEnd('/');
            var provider = new ToolCallRecoveryModelProvider(
                new OpenAIProvider(
                    new OpenAIOptions { ApiKey = openRouterKey!, BaseUrl = cloudBase, DefaultModel = resolvedCloud },
                    _loggerFactory.CreateLogger<OpenAIProvider>()));
            return (provider, resolvedCloud, "OpenRouter Agent", false);
        }

        // Dùng Local Ollama mặc định tại FallbackLocalUrl (http://localhost:11434/)
        // Tránh gọi nhầm https://ollama.com/ khi không có API key cloud
        var configuredOllamaUrl = _config["Ollama:FallbackLocalUrl"];
        if (string.IsNullOrWhiteSpace(configuredOllamaUrl))
        {
            var rawBase = _config["Ollama:BaseUrl"] ?? "http://localhost:11434/";
            configuredOllamaUrl = rawBase.Contains("localhost", StringComparison.OrdinalIgnoreCase) || rawBase.Contains("127.0.0.1", StringComparison.OrdinalIgnoreCase)
                ? rawBase
                : "http://localhost:11434/";
        }

        var ollamaBase = configuredOllamaUrl.TrimEnd('/');
        var ollama = ollamaBase.EndsWith("/", StringComparison.OrdinalIgnoreCase) ? ollamaBase : $"{ollamaBase}/";
        var localModel = keyLower switch
        {
            "deepseek-local" or "deepseek" or "deepseek-r1" => "deepseek-r1:latest",
            "qwen25-studio" or "qwen2.5" => "qwen2.5:7b",
            "qwen25-coder" or "qwen2.5-coder" => "qwen2.5-coder:7b",
            // Ưu tiên qwen2.5-coder:7b cho tác vụ Agent cần gọi tool chính xác (tránh system prompt ép xuất Markdown của cow-ai:latest)
            _ => intent == WorkspaceAgentIntent.ExploreRead ? "cow-ai:latest" : "qwen2.5-coder:7b"
        };

        var localProvider = new ToolCallRecoveryModelProvider(
            new OpenAIProvider(
                new OpenAIOptions { ApiKey = "ollama", BaseUrl = ollama, DefaultModel = localModel },
                _loggerFactory.CreateLogger<OpenAIProvider>()));
        return (localProvider, localModel, "COW.AI Local Agent", true);
    }

    /// <summary>
    /// Xác định CHÍNH XÁC danh sách tệp cần xóa khi fallback 7B kích hoạt:
    /// Ưu tiên tên tệp người dùng nêu rõ trong prompt; chỉ xóa toàn bộ khi prompt nêu đích danh xóa tất cả/xóa hết và không chỉ định tệp cụ thể.
    /// </summary>
    internal static List<string> ResolveExplicitDeleteTargets(
        string userPrompt,
        string modelText,
        IReadOnlyList<string> existingRelativeFiles)
    {
        var prompt = userPrompt ?? string.Empty;
        var matched = new List<string>();

        // 1. Khớp chính xác tên tệp hoặc đường dẫn tương đối xuất hiện trong câu lệnh của người dùng
        foreach (var rel in existingRelativeFiles)
        {
            var normRel = rel.Replace('\\', '/');
            var fileName = Path.GetFileName(normRel);
            if (ContainsFileMention(prompt, normRel) || ContainsFileMention(prompt, fileName))
            {
                matched.Add(rel);
            }
        }
        if (matched.Count > 0) return matched;

        // 2. Nếu câu lệnh không ghi rõ nhưng model có xuất JSON {"name":"safe_delete_to_trash","arguments":{"paths":[...]}}
        //    chỉ nhận những tệp cụ thể (không nhận wildcard "*")
        var lowerPrompt = prompt.ToLowerInvariant();
        bool explicitDeleteAll = lowerPrompt.Contains("xóa tất cả") || lowerPrompt.Contains("xoá tất cả") ||
                                 lowerPrompt.Contains("xóa hết") || lowerPrompt.Contains("xoá hết") ||
                                 lowerPrompt.Contains("xóa toàn bộ") || lowerPrompt.Contains("xoá toàn bộ") ||
                                 lowerPrompt.Contains("delete all") || lowerPrompt.Contains("remove all") ||
                                 lowerPrompt.Contains("wipe all") || lowerPrompt.Contains("clean all");

        if (explicitDeleteAll)
        {
            return existingRelativeFiles.ToList();
        }

        return matched;
    }

    private static bool ContainsFileMention(string text, string candidate)
    {
        if (string.IsNullOrWhiteSpace(text) || string.IsNullOrWhiteSpace(candidate)) return false;
        var escaped = System.Text.RegularExpressions.Regex.Escape(candidate);
        return System.Text.RegularExpressions.Regex.IsMatch(
            text,
            $@"(?:^|[\s`""'(),:;]){escaped}(?:$|[\s`""'(),:;?!])",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
    }

    private static List<(string RelPath, string Content)> TryExtractMarkdownFileWrites(string modelText, string userPrompt)
    {
        var results = new List<(string RelPath, string Content)>();
        if (string.IsNullOrWhiteSpace(modelText)) return results;

        var blockRegex = new System.Text.RegularExpressions.Regex(
            @"```([a-zA-Z0-9_\-\.]*)\s*\r?\n([\s\S]*?)```",
            System.Text.RegularExpressions.RegexOptions.Compiled);
        var fileHintRegex = new System.Text.RegularExpressions.Regex(
            @"(?:^|[\s`""'(:])([a-zA-Z0-9_\-]+(?:/[a-zA-Z0-9_\-]+)*\.(?:html?|css|js|jsx|ts|tsx|cs|py|json|md|txt|sql|xml|ya?ml|razor|cshtml))\b",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase | System.Text.RegularExpressions.RegexOptions.Compiled);

        var matches = blockRegex.Matches(modelText);
        if (matches.Count == 0) return results;

        var usedPaths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var promptFileMatch = fileHintRegex.Match(userPrompt ?? string.Empty);

        foreach (System.Text.RegularExpressions.Match m in matches)
        {
            var lang = (m.Groups[1].Value ?? string.Empty).Trim().ToLowerInvariant();
            var content = m.Groups[2].Value;
            if (string.IsNullOrWhiteSpace(content) || lang == "json" && content.TrimStart().StartsWith("{\"name\""))
                continue;

            var prefixStart = Math.Max(0, m.Index - 220);
            var prefixSlice = modelText.Substring(prefixStart, m.Index - prefixStart);
            var hintMatches = fileHintRegex.Matches(prefixSlice);
            string? resolvedPath = hintMatches.Count > 0 ? hintMatches[^1].Groups[1].Value.Trim() : null;

            if (string.IsNullOrWhiteSpace(resolvedPath))
            {
                var firstLine = content.Split('\n', 2)[0];
                var firstLineMatch = fileHintRegex.Match(firstLine);
                if (firstLineMatch.Success)
                {
                    resolvedPath = firstLineMatch.Groups[1].Value.Trim();
                }
            }

            if (string.IsNullOrWhiteSpace(resolvedPath) && matches.Count == 1)
            {
                if (promptFileMatch.Success)
                {
                    resolvedPath = promptFileMatch.Groups[1].Value.Trim();
                }
                else
                {
                    resolvedPath = lang switch
                    {
                        "html" or "htm" => "index.html",
                        "css" => "style.css",
                        "js" or "javascript" => "script.js",
                        "py" or "python" => "main.py",
                        "cs" or "csharp" => "Program.cs",
                        _ => null
                    };
                }
            }

            if (!string.IsNullOrWhiteSpace(resolvedPath) && usedPaths.Add(resolvedPath))
            {
                results.Add((resolvedPath, content.TrimEnd() + "\n"));
            }
        }

        return results;
    }

    private static bool IsMutatingToolName(string? name) =>
        name is not null &&
        (string.Equals(name, "safe_delete_to_trash", StringComparison.OrdinalIgnoreCase) ||
         string.Equals(name, "fs_write", StringComparison.OrdinalIgnoreCase) ||
         string.Equals(name, "fs_edit", StringComparison.OrdinalIgnoreCase) ||
         string.Equals(name, "restore_from_trash", StringComparison.OrdinalIgnoreCase) ||
         string.Equals(name, "bash_run", StringComparison.OrdinalIgnoreCase));

    private static bool IsConfirmationStall(string text)
    {
        if (string.IsNullOrWhiteSpace(text) || text.Length > 600) return false;
        var lower = text.ToLowerInvariant();
        return lower.Contains('?') &&
               (lower.Contains("tiếp tục") ||
                lower.Contains("xác nhận") ||
                lower.Contains("chắc chắn") ||
                lower.Contains("đồng ý") ||
                lower.Contains("confirm") ||
                lower.Contains("proceed") ||
                lower.Contains("continue"));
    }

    private string BuildWorkspaceSystemPrompt(WorkspaceSession workspace, AgentIntentAnalysis intent)
    {
        var fileSummary = BuildQuickFileTreeSummary(workspace.RootPath);
        var autoApproveLine = workspace.AutoApprove
            ? "ENABLED (Auto-Approve = true) — user permission already granted; execute all delete/write tools immediately without asking."
            : "MANUAL (UI approval modal handles confirmation automatically; still invoke the tool call directly right now without asking in text).";

        return $@"You are **COW.AI Autonomous Workspace Agent** (`Kode.Agent.Sdk`), scoped strictly to ONE project folder and isolated from all normal chat sessions:
- **Project:** {workspace.FolderName}
- **Sandbox Root:** {workspace.RootPath}
- **Permission:** {autoApproveLine}

CURRENT WORKSPACE FILES:
{fileSummary}

EXECUTION RULES:
1. Work strictly inside `{workspace.RootPath}` using relative paths matching `CURRENT WORKSPACE FILES`.
2. ALWAYS invoke real `tool_calls` (`safe_delete_to_trash`, `fs_write`, `fs_edit`, `fs_read`, `fs_list`, `rag_search`, `find_duplicates`, `restore_from_trash`, `bash_run`). NEVER print raw JSON tool calls as plain text or fabricate unexecuted outputs.
3. Deleting files is 100% safe and reversible via `.cowai_trash` (`safe_delete_to_trash`). Execute `safe_delete_to_trash(paths: [...], reason: ""..."")` directly on existing files (never `.cowai_trash`) without asking text questions first.
4. Writing/updating files: execute `fs_write` / `fs_edit` with complete real content.
5. Multi-step requests (e.g. delete files then create `index.html`): execute ALL required tool calls to completion first, then give a concise Vietnamese summary at the end.
6. STRICT GROUND-TRUTH RULE: NEVER invent, assume, or list any filename that is NOT explicitly present in `CURRENT WORKSPACE FILES`, and NEVER tell the user to manually invoke internal tools like `fs_list`, `fs_read`, or `rag_search`.

TASK INTENT ({intent.Intent}):
{intent.GuidanceNote}";
    }

    private List<string> DetectHallucinatedFileNames(string responseText, string rootPath)
    {
        if (string.IsNullOrWhiteSpace(responseText) || !Directory.Exists(rootPath)) return [];
        var realFiles = ListWorkspaceRelativeFiles(rootPath);
        var realFullSet = new HashSet<string>(realFiles, StringComparer.OrdinalIgnoreCase);
        var realBaseSet = new HashSet<string>(realFiles.Select(f => Path.GetFileName(f)), StringComparer.OrdinalIgnoreCase);

        var rx = new System.Text.RegularExpressions.Regex(
            @"`([a-zA-Z0-9_\-\.\s\(\)]+\.(?:html?|css|js|jsx|ts|tsx|cs|py|json|md|txt|sql|xml|ya?ml|razor|cshtml|docx|pptx|xlsx|pdf))`",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        var fakes = new List<string>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (System.Text.RegularExpressions.Match m in rx.Matches(responseText))
        {
            var candidate = m.Groups[1].Value.Trim().Replace('\\', '/');
            if (string.IsNullOrWhiteSpace(candidate) || candidate.Contains("://")) continue;
            var baseName = Path.GetFileName(candidate);
            if (!realFullSet.Contains(candidate) && !realBaseSet.Contains(baseName) && seen.Add(candidate))
            {
                fakes.Add(candidate);
            }
        }
        return fakes;
    }

    private static bool RegexContainsInternalToolLeak(string responseText)
    {
        if (string.IsNullOrWhiteSpace(responseText)) return false;
        return System.Text.RegularExpressions.Regex.IsMatch(
            responseText,
            @"(sử\s+dụng\s+hàm|gọi\s+hàm|dùng\s+hàm|use\s+the\s+function)\s+`?(fs_list|fs_read|fs_glob|rag_search|fs_write|safe_delete_to_trash)`?",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
    }

    private List<string> ListWorkspaceRelativeFiles(string rootPath) =>
        _ragService.ListRealWorkspaceFiles(rootPath, maxFiles: 60).Select(f => f.RelativePath).ToList();

    private string BuildQuickFileTreeSummary(string rootPath)
    {
        try
        {
            if (!Directory.Exists(rootPath)) return "(Thư mục không tồn tại)";
            var files = ListWorkspaceRelativeFiles(rootPath);
            return files.Count == 0 ? "(Thư mục đang trống)" : string.Join("\n", files.Select(f => "- " + f));
        }
        catch
        {
            return "(Không đọc nhanh được danh sách tệp)";
        }
    }

    private async Task UpdateWorkspaceIndexStatsAsync(string sessionId, int fileCount, CancellationToken ct)
    {
        try
        {
            await using var scope = _scopeFactory.CreateAsyncScope();
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            var ws = await db.WorkspaceSessions.FirstOrDefaultAsync(x => x.SessionId == sessionId, ct);
            if (ws != null)
            {
                ws.FileCount = fileCount;
                ws.LastIndexedAt = DateTime.UtcNow;
                ws.UpdatedAt = DateTime.UtcNow;
                await db.SaveChangesAsync(ct);
            }
        }
        catch { /* ignore */ }
    }

    private static string ExtractSnapshotJson(ToolCallSnapshot snap)
    {
        try
        {
            var json = JsonSerializer.Serialize(snap);
            return json.Length > 800 ? json[..800] + "..." : json;
        }
        catch
        {
            return snap.Name;
        }
    }

    private static string FormatSseContentDelta(string text)
    {
        var payload = new { choices = new[] { new { delta = new { content = text } } } };
        return $"data: {JsonSerializer.Serialize(payload)}\n\n";
    }

    private static string FormatSseAgentStep(string phase, string tool, string callId, string preview, string? state)
    {
        var payload = new
        {
            agent_step = new
            {
                phase,
                tool,
                callId,
                preview,
                state
            }
        };
        return $"data: {JsonSerializer.Serialize(payload)}\n\n";
    }

    private static string FormatSsePermissionRequired(string approvalId, string callId, string tool, string preview)
    {
        var payload = new
        {
            permission_required = new
            {
                approvalId,
                callId,
                tool,
                preview
            }
        };
        return $"data: {JsonSerializer.Serialize(payload)}\n\n";
    }

    private static string FormatSseTrashUpdated(string sessionId)
    {
        var payload = new { trash_updated = new { sessionId, hasTrash = true } };
        return $"data: {JsonSerializer.Serialize(payload)}\n\n";
    }

    /// <summary>
    /// Decorator cho IModelProvider giúp tự động khôi phục các lời gọi tool bị model local (Ollama 7B)
    /// xuất nhầm dưới dạng chuỗi JSON hoặc thẻ &lt;tool_call&gt; thành ToolUseChunk chuẩn của Kode.Agent.Sdk.
    /// </summary>
    private sealed class ToolCallRecoveryModelProvider : IModelProvider
    {
        private readonly IModelProvider _inner;

        public ToolCallRecoveryModelProvider(IModelProvider inner) => _inner = inner;
        public string ProviderName => _inner.ProviderName;
        public Task<ModelResponse> CompleteAsync(ModelRequest request, CancellationToken cancellationToken = default) =>
            _inner.CompleteAsync(request, cancellationToken);
        public Task<bool> ValidateAsync(CancellationToken cancellationToken = default) =>
            _inner.ValidateAsync(cancellationToken);

        public async IAsyncEnumerable<StreamChunk> StreamAsync(
            ModelRequest request,
            [EnumeratorCancellation] CancellationToken cancellationToken = default)
        {
            var validTools = request.Tools?.Select(t => t.Name).ToHashSet(StringComparer.OrdinalIgnoreCase)
                             ?? new HashSet<string>(StringComparer.OrdinalIgnoreCase);

            var textBuffer = new StringBuilder();
            var fullStreamedText = new StringBuilder();
            bool? bufferingForToolJson = null;
            bool sawNativeToolUse = false;

            await foreach (var chunk in _inner.StreamAsync(request, cancellationToken))
            {
                if (chunk.Type is StreamChunkType.ToolUseStart or StreamChunkType.ToolUseInputDelta or StreamChunkType.ToolUseComplete)
                {
                    sawNativeToolUse = true;
                    if (textBuffer.Length > 0)
                    {
                        yield return new StreamChunk { Type = StreamChunkType.TextDelta, TextDelta = textBuffer.ToString() };
                        textBuffer.Clear();
                    }
                    yield return chunk;
                    continue;
                }

                if (chunk.Type == StreamChunkType.TextDelta && !string.IsNullOrEmpty(chunk.TextDelta))
                {
                    fullStreamedText.Append(chunk.TextDelta);

                    if (bufferingForToolJson == null)
                    {
                        var trimmedStart = chunk.TextDelta.TrimStart();
                        if (string.IsNullOrEmpty(trimmedStart))
                        {
                            textBuffer.Append(chunk.TextDelta);
                            continue;
                        }
                        bufferingForToolJson = validTools.Count > 0 ||
                                               trimmedStart.StartsWith("{") ||
                                               trimmedStart.StartsWith("```") ||
                                               trimmedStart.StartsWith("<tool_call>", StringComparison.OrdinalIgnoreCase);
                    }

                    if (bufferingForToolJson == true)
                    {
                        textBuffer.Append(chunk.TextDelta);
                        continue;
                    }

                    if (textBuffer.Length > 0)
                    {
                        yield return new StreamChunk { Type = StreamChunkType.TextDelta, TextDelta = textBuffer.ToString() };
                        textBuffer.Clear();
                    }
                    yield return chunk;
                    continue;
                }

                if (chunk.Type == StreamChunkType.MessageStop)
                {
                    var candidate = textBuffer.Length > 0 ? textBuffer.ToString() : fullStreamedText.ToString();
                    if (!sawNativeToolUse && !string.IsNullOrWhiteSpace(candidate) && validTools.Count > 0 &&
                        TryParseRecoveredToolCalls(candidate, validTools, out var recovered))
                    {
                        foreach (var (name, argsObj, argsJson) in recovered)
                        {
                            var callId = "call_" + Guid.NewGuid().ToString("N")[..12];
                            yield return new StreamChunk
                            {
                                Type = StreamChunkType.ToolUseStart,
                                ToolUse = new ToolUseChunk { Id = callId, Name = name }
                            };
                            yield return new StreamChunk
                            {
                                Type = StreamChunkType.ToolUseInputDelta,
                                ToolUse = new ToolUseChunk { Id = callId, InputDelta = argsJson }
                            };
                            yield return new StreamChunk
                            {
                                Type = StreamChunkType.ToolUseComplete,
                                ToolUse = new ToolUseChunk { Id = callId, Name = name, Input = argsObj }
                            };
                        }
                        textBuffer.Clear();
                        yield return new StreamChunk
                        {
                            Type = StreamChunkType.MessageStop,
                            StopReason = ModelStopReason.ToolUse,
                            Usage = chunk.Usage
                        };
                        yield break;
                    }

                    if (textBuffer.Length > 0)
                    {
                        yield return new StreamChunk { Type = StreamChunkType.TextDelta, TextDelta = textBuffer.ToString() };
                        textBuffer.Clear();
                    }

                    yield return chunk;
                    continue;
                }

                yield return chunk;
            }
        }

        private static bool TryParseRecoveredToolCalls(
            string raw,
            HashSet<string> validTools,
            out List<(string Name, object Args, string ArgsJson)> calls)
        {
            calls = [];
            var cleaned = System.Text.RegularExpressions.Regex.Replace(
                raw ?? string.Empty,
                @"<think>[\s\S]*?</think>",
                string.Empty,
                System.Text.RegularExpressions.RegexOptions.IgnoreCase).Trim();
            cleaned = System.Text.RegularExpressions.Regex.Replace(cleaned, @"^```(?:json)?\s*", "", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            cleaned = System.Text.RegularExpressions.Regex.Replace(cleaned, @"\s*```\s*$", "", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            cleaned = cleaned.Replace("<tool_call>", "").Replace("</tool_call>", "").Trim();

            try
            {
                using var doc = JsonDocument.Parse(cleaned);
                if (doc.RootElement.ValueKind == JsonValueKind.Object)
                {
                    if (TryExtractSingleCall(doc.RootElement, validTools, out var single)) calls.Add(single);
                }
                else if (doc.RootElement.ValueKind == JsonValueKind.Array)
                {
                    foreach (var el in doc.RootElement.EnumerateArray())
                    {
                        if (TryExtractSingleCall(el, validTools, out var single)) calls.Add(single);
                    }
                }
            }
            catch
            {
                // Fallback: trích xuất từng JSON object cân bằng ngoặc {} kể cả khi model viết thêm text phía sau
                int idx = 0;
                while (idx < cleaned.Length)
                {
                    int start = cleaned.IndexOf('{', idx);
                    if (start < 0) break;
                    int depth = 0;
                    bool inString = false;
                    bool escaped = false;
                    int end = -1;
                    for (int i = start; i < cleaned.Length; i++)
                    {
                        char c = cleaned[i];
                        if (inString)
                        {
                            if (escaped) escaped = false;
                            else if (c == '\\') escaped = true;
                            else if (c == '"') inString = false;
                        }
                        else
                        {
                            if (c == '"') inString = true;
                            else if (c == '{') depth++;
                            else if (c == '}' && --depth == 0) { end = i; break; }
                        }
                    }
                    if (end < 0) break;
                    var slice = cleaned.Substring(start, end - start + 1);
                    try
                    {
                        using var subDoc = JsonDocument.Parse(slice);
                        if (TryExtractSingleCall(subDoc.RootElement, validTools, out var single)) calls.Add(single);
                    }
                    catch { }
                    idx = end + 1;
                }
            }

            return calls.Count > 0;
        }

        private static bool TryExtractSingleCall(JsonElement el, HashSet<string> validTools, out (string Name, object Args, string ArgsJson) call)
        {
            call = default;
            if (el.ValueKind != JsonValueKind.Object) return false;

            // Hỗ trợ cả wrapper chuẩn OpenAI: {"type": "function", "function": {"name": "...", "arguments": ...}}
            var targetEl = el;
            if (!targetEl.TryGetProperty("name", out _) &&
                !targetEl.TryGetProperty("tool", out _) &&
                targetEl.TryGetProperty("function", out var fnWrapper) &&
                fnWrapper.ValueKind == JsonValueKind.Object)
            {
                targetEl = fnWrapper;
            }

            string? name = null;
            if (targetEl.TryGetProperty("name", out var nameProp) && nameProp.ValueKind == JsonValueKind.String)
                name = nameProp.GetString();
            else if (targetEl.TryGetProperty("tool", out var toolProp) && toolProp.ValueKind == JsonValueKind.String)
                name = toolProp.GetString();

            if (string.IsNullOrWhiteSpace(name) || !validTools.Contains(name)) return false;

            object argsObj = new { };
            string argsJson = "{}";
            if (targetEl.TryGetProperty("arguments", out var argsProp) ||
                targetEl.TryGetProperty("input", out argsProp) ||
                targetEl.TryGetProperty("parameters", out argsProp) ||
                targetEl.TryGetProperty("args", out argsProp))
            {
                if (argsProp.ValueKind == JsonValueKind.String)
                {
                    var innerJson = argsProp.GetString() ?? "{}";
                    try
                    {
                        argsObj = JsonSerializer.Deserialize<object>(innerJson) ?? new { };
                        argsJson = innerJson;
                    }
                    catch
                    {
                        argsObj = new { };
                        argsJson = "{}";
                    }
                }
                else
                {
                    var rawText = argsProp.GetRawText();
                    argsObj = JsonSerializer.Deserialize<object>(rawText) ?? new { };
                    argsJson = string.IsNullOrWhiteSpace(rawText) ? "{}" : rawText;
                }
            }
            call = (name, argsObj, argsJson);
            return true;
        }
    }
}
