/**
 * COW.AI - PostgreSQL Chat History Storage
 * Tiêu chí: 100% CSDL PostgreSQL - Không dùng localStorage / SQLite
 */
(function (global) {
  'use strict';

  // Biến lưu trữ in-memory (không lưu vào localStorage)
  let _sessions = [];
  let _activeSessionId = null;
  let _isInitialized = false;
  let _pendingCreatePromise = null;

  // Xóa sạch toàn bộ các key localStorage cũ liên quan đến chat và workspace để bảo mật tuyệt đối
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.removeItem('cowai_chat_sessions');
      localStorage.removeItem('cowai_active_session_id');
      localStorage.removeItem('cowai_last_active_project_id');
      localStorage.removeItem('cowai_pending_project_session');
      localStorage.removeItem('cowai_last_attached_folder');
      Object.keys(localStorage).forEach(function (k) {
        if (k.startsWith('cowai_chat_sessions_u') || k.startsWith('cowai_active_session_id_u')) {
          localStorage.removeItem(k);
        }
      });
    }
  } catch (e) { }

  function isUserAuthenticated() {
    try {
      return typeof document !== 'undefined' &&
             document.body &&
             document.body.dataset &&
             document.body.dataset.isAuthenticated === 'true';
    } catch {
      return false;
    }
  }

  function getUserId() {
    try {
      if (typeof document !== 'undefined' && document.body && document.body.dataset && document.body.dataset.userId) {
        return document.body.dataset.userId;
      }
    } catch { }
    return 'guest';
  }

  // Khởi tạo và nạp dữ liệu từ CSDL PostgreSQL qua REST API
  async function initFromServer() {
    if (!isUserAuthenticated()) {
      _sessions = [];
      _activeSessionId = null;
      _isInitialized = true;
      return [];
    }

    try {
      const res = await fetch('/api/chat/sessions', {
        headers: { 'Accept': 'application/json' }
      });

      if (!res.ok) {
        _sessions = [];
        _activeSessionId = null;
        _isInitialized = true;
        return [];
      }

      const data = await res.json();
      if (Array.isArray(data)) {
        _sessions = data.map(function (s) {
          const sid = s.id || s.Id;
          const wsPath = s.workspacePath || s.WorkspacePath;
          return {
            id: sid,
            kind: wsPath ? 'project' : 'chat',
            title: s.title || s.Title || 'Đoạn chat mới',
            createdAt: new Date(s.createdAt || s.CreatedAt || Date.now()).getTime(),
            updatedAt: new Date(s.updatedAt || s.UpdatedAt || Date.now()).getTime(),
            workspace: wsPath ? {
              folderName: wsPath.split(/[\/\\]/).filter(Boolean).pop() || 'Workspace',
              rootPath: wsPath,
              sourceType: 'server_path',
              fileCount: 0
            } : null,
            messages: []
          };
        });

        if (_sessions.length > 0 && !_activeSessionId) {
          _activeSessionId = _sessions[0].id;
        }
      } else {
        _sessions = [];
      }
    } catch (err) {
      console.warn('[ChatHistoryStore] Lỗi nạp sessions từ PostgreSQL:', err);
      _sessions = [];
    }

    _isInitialized = true;
    return _sessions;
  }

  function getSessions() {
    if (!isUserAuthenticated()) return [];
    return _sessions;
  }

  function getChatSessions() {
    if (!isUserAuthenticated()) return [];
    return _sessions.filter(function (s) { return s.kind !== 'project'; });
  }

  function getActiveSessionId() {
    if (!isUserAuthenticated()) return null;
    return _activeSessionId;
  }

  function setActiveSessionId(id) {
    if (!isUserAuthenticated()) {
      _activeSessionId = null;
      return;
    }
    _activeSessionId = id ? (typeof id === 'string' && !isNaN(Number(id)) ? Number(id) : id) : null;
  }

  function getActiveSession() {
    if (!isUserAuthenticated()) return null;
    const activeId = getActiveSessionId();
    if (!activeId) {
      const chats = getChatSessions();
      if (chats.length > 0) {
        _activeSessionId = chats[0].id;
        return chats[0];
      }
      return null;
    }
    const found = _sessions.find(function (s) { return s.id === activeId || String(s.id) === String(activeId); });
    return found || null;
  }

  function getSessionById(id) {
    if (!isUserAuthenticated() || id === undefined || id === null) return null;
    return _sessions.find(function (s) { return s.id === id || String(s.id) === String(id); }) || null;
  }

  // Tải chi tiết phiên chat và danh sách tin nhắn từ PostgreSQL
  async function loadSessionDetails(sessionId) {
    if (!isUserAuthenticated() || sessionId === undefined || sessionId === null) return null;
    const sid = typeof sessionId === 'string' && !isNaN(Number(sessionId)) ? Number(sessionId) : (typeof sessionId === 'number' ? sessionId : null);
    if (sid === null) return getSessionById(sessionId);

    try {
      const res = await fetch('/api/chat/sessions/' + sid);
      if (!res.ok) return getSessionById(sessionId);
      const data = await res.json();
      let sess = getSessionById(sid);
      const wsPath = data.workspacePath || data.WorkspacePath;
      if (!sess) {
        sess = {
          id: data.id || data.Id,
          kind: wsPath ? 'project' : 'chat',
          title: data.title || data.Title || 'Đoạn chat',
          createdAt: new Date(data.createdAt || data.CreatedAt || Date.now()).getTime(),
          updatedAt: new Date(data.updatedAt || data.UpdatedAt || Date.now()).getTime(),
          workspace: wsPath ? {
            folderName: wsPath.split(/[\/\\]/).filter(Boolean).pop() || 'Workspace',
            rootPath: wsPath,
            sourceType: 'server_path',
            fileCount: 0
          } : null,
          messages: []
        };
        _sessions.unshift(sess);
      } else {
        if (wsPath) {
          sess.kind = 'project';
          if (!sess.workspace) {
            sess.workspace = {
              folderName: wsPath.split(/[\/\\]/).filter(Boolean).pop() || 'Workspace',
              rootPath: wsPath,
              sourceType: 'server_path',
              fileCount: 0
            };
          }
        }
      }

      const msgArr = data.messages || data.Messages;
      if (Array.isArray(msgArr)) {
        sess.messages = msgArr.map(function (m) {
          return {
            id: m.id || m.Id,
            role: m.role || m.Role,
            content: m.content || m.Content,
            model: m.model || m.Model,
            metadataJson: m.metadataJson || m.MetadataJson,
            timestamp: new Date(m.createdAt || m.CreatedAt || Date.now()).getTime()
          };
        });
      }
      return sess;
    } catch (e) {
      console.warn('[ChatHistoryStore] Lỗi tải chi tiết phiên từ PostgreSQL:', e);
      return getSessionById(sessionId);
    }
  }

  // Tạo phiên trò chuyện mới lưu vào PostgreSQL
  async function createSession(title, workspacePath) {
    if (!isUserAuthenticated()) {
      return null;
    }

    const payload = {
      title: title || 'Phiên trò chuyện mới',
      workspacePath: workspacePath || null,
      defaultModel: 'cow-ai:latest'
    };

    try {
      const res = await fetch('/api/chat/sessions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        const created = await res.json();
        const wsPath = created.workspacePath || created.WorkspacePath;
        const newSession = {
          id: created.id || created.Id,
          kind: wsPath ? 'project' : 'chat',
          title: created.title || created.Title || 'Phiên trò chuyện mới',
          createdAt: new Date(created.createdAt || created.CreatedAt || Date.now()).getTime(),
          updatedAt: new Date(created.updatedAt || created.UpdatedAt || Date.now()).getTime(),
          workspace: wsPath ? {
            folderName: wsPath.split(/[\/\\]/).filter(Boolean).pop() || 'Workspace',
            rootPath: wsPath,
            sourceType: 'server_path',
            fileCount: 0
          } : null,
          messages: []
        };
        _sessions.unshift(newSession);
        _activeSessionId = newSession.id;
        return newSession;
      }
    } catch (e) {
      console.warn('[ChatHistoryStore] Lỗi tạo session trên PostgreSQL:', e);
    }
    return null;
  }

  // Thêm tin nhắn và lưu vào PostgreSQL
  async function addMessage(role, content, model, metadataJson) {
    if (!isUserAuthenticated()) return null;

    let session = getActiveSession();
    if (!session) {
      if (!_pendingCreatePromise) {
        const title = role === 'user' && content ? content.slice(0, 35).trim() + '...' : 'Phiên trò chuyện mới';
        _pendingCreatePromise = createSession(title).finally(function () {
          _pendingCreatePromise = null;
        });
      }
      session = await _pendingCreatePromise;
    }

    if (!session) return null;

    const newMsg = {
      role: role,
      content: content,
      model: model || null,
      metadataJson: metadataJson || null,
      timestamp: Date.now()
    };
    if (!session.messages) session.messages = [];
    session.messages.push(newMsg);
    session.updatedAt = Date.now();

    if (session.messages.length === 1 && role === 'user') {
      const firstLine = content.split('\n')[0].trim();
      session.title = firstLine.length > 35 ? firstLine.slice(0, 35) + '...' : firstLine;
    }

    // Gửi bất đồng bộ lên CSDL PostgreSQL
    try {
      fetch('/api/chat/sessions/' + session.id + '/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          role: role,
          content: content,
          model: model || null,
          metadataJson: metadataJson || null
        })
      }).catch(err => console.warn('[ChatHistoryStore] Lỗi lưu tin nhắn vào PostgreSQL:', err));
    } catch (e) { }

    return session;
  }

  // Cập nhật thư mục Workspace gắn với phiên chat lên PostgreSQL
  async function setSessionWorkspace(sessionId, workspaceObj) {
    if (!isUserAuthenticated()) return null;
    const sid = sessionId || getActiveSessionId();
    if (!sid) return null;

    const sess = getSessionById(sid);
    if (sess) {
      sess.kind = workspaceObj ? 'project' : 'chat';
      sess.workspace = workspaceObj || null;
      sess.updatedAt = Date.now();
    }

    const wsPath = workspaceObj ? (workspaceObj.rootPath || workspaceObj.RootPath || null) : null;
    const numericId = typeof sid === 'string' && !isNaN(Number(sid)) ? Number(sid) : (typeof sid === 'number' ? sid : null);
    if (numericId !== null) {
      try {
        await fetch('/api/chat/sessions/' + numericId + '/workspace', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ workspacePath: wsPath })
        });
      } catch (e) {
        console.warn('[ChatHistoryStore] Lỗi cập nhật workspace lên PostgreSQL:', e);
      }
    }

    return sess;
  }

  function getSessionWorkspace(sessionId) {
    if (!isUserAuthenticated()) return null;
    const targetId = sessionId || getActiveSessionId();
    if (!targetId) return null;
    const sess = getSessionById(targetId);
    return sess ? (sess.workspace || null) : null;
  }

  // Xóa phiên chat khỏi CSDL PostgreSQL
  async function deleteSession(id) {
    if (!id) return [];
    const sid = typeof id === 'string' && !isNaN(Number(id)) ? Number(id) : id;

    // Optimistic removal: xóa ngay lập tức khỏi mảng in-memory
    _sessions = _sessions.filter(function (s) { return s.id !== sid && String(s.id) !== String(sid); });

    if (_activeSessionId === sid || String(_activeSessionId) === String(sid)) {
      const chatsLeft = getChatSessions();
      _activeSessionId = chatsLeft.length > 0 ? chatsLeft[0].id : null;
    }

    if (isUserAuthenticated()) {
      try {
        await fetch('/api/chat/sessions/' + sid, {
          method: 'DELETE'
        });
      } catch (e) {
        console.warn('[ChatHistoryStore] Lỗi xóa phiên trên PostgreSQL:', e);
      }
    }

    return _sessions;
  }

  async function clearAllSessions() {
    if (!isUserAuthenticated()) return;
    for (const s of _sessions) {
      try {
        await fetch('/api/chat/sessions/' + s.id, { method: 'DELETE' });
      } catch { }
    }
    _sessions = [];
    _activeSessionId = null;
  }

  function exportSessionToMarkdown(id) {
    const session = id ? getSessionById(id) : getActiveSession();
    if (!session || !session.messages || session.messages.length === 0) {
      alert('Không có nội dung tin nhắn để xuất file.');
      return;
    }

    let md = `# ${session.title || 'Hội thoại COW.AI'}\n`;
    md += `*Thời gian tạo: ${new Date(session.createdAt).toLocaleString('vi-VN')}*\n\n---\n\n`;

    session.messages.forEach(msg => {
      const timeStr = new Date(msg.timestamp).toLocaleTimeString('vi-VN');
      if (msg.role === 'user') {
        md += `### 👤 Người dùng (${timeStr}):\n\n${msg.content}\n\n`;
      } else {
        const modelStr = msg.model ? ` [${msg.model}]` : '';
        md += `### 🐮 COW.AI${modelStr} (${timeStr}):\n\n${msg.content}\n\n`;
      }
      md += `---\n\n`;
    });

    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    const safeTitle = (session.title || 'hoi-thoai').replace(/[^a-zA-Z0-9_\-\u00C0-\u024F\u1E00-\u1EFF]/g, '_');
    a.href = url;
    a.download = `cow-ai_${safeTitle}_${Date.now()}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function newProjectSessionId() {
    return 'proj_' + Date.now().toString(36) + '_' + Math.random().toString(36).substring(2, 8);
  }

  async function createProjectSession(id, title, workspaceObj) {
    if (!isUserAuthenticated()) return null;
    const sid = id || _activeSessionId;
    let sess = sid ? getSessionById(sid) : null;
    const wsPath = workspaceObj ? (workspaceObj.rootPath || workspaceObj.RootPath || null) : null;

    // Nếu server vừa tạo ChatSession (ID số) mà mảng _sessions chưa có, hãy tải chi tiết từ server trước thay vì tạo bản ghi trùng
    if (!sess && sid && !isNaN(Number(sid))) {
      sess = await loadSessionDetails(sid);
    }

    if (!sess) {
      sess = await createSession(title || ('Dự án: ' + (workspaceObj?.folderName || 'Mới')), wsPath);
    }

    if (sess) {
      sess.kind = 'project';
      sess.workspace = workspaceObj || null;
      sess.updatedAt = Date.now();
      _activeSessionId = sess.id;
      if (wsPath) {
        await setSessionWorkspace(sess.id, workspaceObj);
      }
    }
    return sess;
  }

  // Export module to global window
  global.CowAiHistoryStore = {
    initFromServer,
    getSessions,
    getChatSessions,
    newProjectSessionId,
    createProjectSession,
    getActiveSessionId,
    setActiveSessionId,
    createSession,
    getActiveSession,
    getSessionById,
    loadSessionDetails,
    setSessionWorkspace,
    getSessionWorkspace,
    addMessage,
    deleteSession,
    clearAllSessions,
    exportSessionToMarkdown
  };

})(typeof window !== 'undefined' ? window : this);
