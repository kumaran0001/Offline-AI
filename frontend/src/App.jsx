import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { X } from 'lucide-react';
import {
  createSession,
  deleteFile,
  deleteSession,
  fetchExtractedText,
  fetchFiles,
  fetchHealth,
  fetchMessages,
  fetchModels,
  fetchSessions,
  fetchSettings,
  getImagePreviewUrl,
  renameSession,
  streamChat,
  unloadModels,
  updateSettings,
  uploadFiles,
} from './api/client';
import ChatArea from './components/ChatArea';
import FileManagerPanel from './components/FileManagerPanel';
import SettingsModal from './components/SettingsModal';
import Sidebar from './components/Sidebar';
import StatusToast from './components/StatusToast';

export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('novalocal-theme') || 'dark');
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [files, setFiles] = useState([]);
  const [attachedIds, setAttachedIds] = useState([]);

  const [health, setHealth] = useState(null);
  const [models, setModels] = useState([]);
  const [settings, setSettings] = useState(null);

  const [useRag, setUseRag] = useState(true);
  const [isUploading, setIsUploading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState('');
  const [streamingThinking, setStreamingThinking] = useState('');
  const [streamingModel, setStreamingModel] = useState('');
  const [streamingStatus, setStreamingStatus] = useState('');
  const [streamingSources, setStreamingSources] = useState([]);

  const [isFilesPanelOpen, setIsFilesPanelOpen] = useState(true);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [previewModal, setPreviewModal] = useState(null);
  const [toasts, setToasts] = useState([]);

  const abortControllerRef = useRef(null);

  const pushToast = useCallback((message, type = 'success') => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('novalocal-theme', theme);
  }, [theme]);

  const refreshSystem = useCallback(async () => {
    try {
      const [h, cfg] = await Promise.all([fetchHealth(), fetchSettings()]);
      setHealth(h);
      setSettings(cfg);
      if (h.ollama_connected) {
        const m = await fetchModels();
        setModels(m);
      }
    } catch {
      // backend might be booting
    }
  }, []);

  const loadSessionsAndInit = useCallback(async () => {
    try {
      let list = await fetchSessions();
      if (list.length === 0) {
        const created = await createSession('New Chat');
        list = [created];
      }
      setSessions(list);
      setActiveSessionId((prev) => prev || list[0].id);
    } catch (err) {
      pushToast(`Could not connect to FastAPI backend: ${err.message}`, 'error');
    }
  }, [pushToast]);

  useEffect(() => {
    let active = true;
    const bootstrap = async () => {
      if (!active) return;
      await refreshSystem();
      await loadSessionsAndInit();
    };
    bootstrap();
    const interval = setInterval(refreshSystem, 15000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, [refreshSystem, loadSessionsAndInit]);

  useEffect(() => {
    if (!activeSessionId) return;
    let cancelled = false;

    const loadSessionData = async () => {
      try {
        const [msgs, sessionFiles] = await Promise.all([
          fetchMessages(activeSessionId),
          fetchFiles(activeSessionId),
        ]);
        if (!cancelled) {
          setMessages(msgs);
          setFiles(sessionFiles);
          setAttachedIds([]);
        }
      } catch (err) {
        if (!cancelled) pushToast(`Failed loading chat: ${err.message}`, 'error');
      }
    };

    loadSessionData();
    return () => {
      cancelled = true;
    };
  }, [activeSessionId, pushToast]);

  const filesMap = useMemo(() => {
    const map = {};
    for (const f of files) map[f.id] = f;
    return map;
  }, [files]);

  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeSessionId) || null,
    [sessions, activeSessionId]
  );

  const handleNewChat = async () => {
    try {
      const created = await createSession('New Chat');
      setSessions((prev) => [created, ...prev]);
      setActiveSessionId(created.id);
      setMessages([]);
      setAttachedIds([]);
    } catch (err) {
      pushToast(`Failed to create chat: ${err.message}`, 'error');
    }
  };

  const handleRenameSession = async (sessionId, title) => {
    try {
      const updated = await renameSession(sessionId, title);
      setSessions((prev) => prev.map((s) => (s.id === sessionId ? updated : s)));
    } catch (err) {
      pushToast(`Rename failed: ${err.message}`, 'error');
    }
  };

  const handleDeleteSession = async (sessionId) => {
    try {
      await deleteSession(sessionId);
      const remaining = sessions.filter((s) => s.id !== sessionId);
      if (remaining.length === 0) {
        const created = await createSession('New Chat');
        setSessions([created]);
        setActiveSessionId(created.id);
      } else {
        setSessions(remaining);
        if (activeSessionId === sessionId) {
          setActiveSessionId(remaining[0].id);
        }
      }
    } catch (err) {
      pushToast(`Delete failed: ${err.message}`, 'error');
    }
  };

  const handleUploadFiles = async (fileList, attachAfter = true) => {
    if (!activeSessionId || !fileList.length) return;
    setIsUploading(true);
    try {
      const uploaded = await uploadFiles(fileList, activeSessionId);
      setFiles((prev) => [...uploaded, ...prev]);
      if (attachAfter) {
        setAttachedIds((prev) => Array.from(new Set([...prev, ...uploaded.map((u) => u.id)])));
      }
      pushToast(
        `Indexed ${uploaded.length} file${uploaded.length > 1 ? 's' : ''} locally!`,
        'success'
      );
      refreshSystem();
      const updatedSessions = await fetchSessions();
      setSessions(updatedSessions);
    } catch (err) {
      const detail = err.response?.data?.detail || err.message;
      pushToast(`Upload failed: ${detail}`, 'error');
    } finally {
      setIsUploading(false);
    }
  };

  const handleDeleteFile = async (fileId) => {
    try {
      await deleteFile(fileId);
      setFiles((prev) => prev.filter((f) => f.id !== fileId));
      setAttachedIds((prev) => prev.filter((id) => id !== fileId));
      pushToast('File & local FAISS vectors deleted.', 'success');
      refreshSystem();
    } catch (err) {
      pushToast(`Could not delete file: ${err.message}`, 'error');
    }
  };

  const handleToggleAttach = (fileId) => {
    setAttachedIds((prev) =>
      prev.includes(fileId) ? prev.filter((id) => id !== fileId) : [...prev, fileId]
    );
  };

  const handlePreviewFile = async (file) => {
    try {
      const textData = await fetchExtractedText(file.id);
      setPreviewModal({ file, text: textData.text || '' });
    } catch (err) {
      pushToast(`Preview failed: ${err.message}`, 'error');
    }
  };

  const handleSendMessage = async (promptText) => {
    if (!activeSessionId || isStreaming) return;

    const controller = new AbortController();
    abortControllerRef.current = controller;

    setIsStreaming(true);
    setStreamingContent('');
    setStreamingThinking('');
    setStreamingModel(settings?.chat_model || 'qwen2.5:3b');
    setStreamingStatus('Preparing local AI...');
    setStreamingSources([]);

    const currentAttached = [...attachedIds];
    setAttachedIds([]);

    try {
      await streamChat(
        {
          session_id: activeSessionId,
          message: promptText,
          chat_model: settings?.chat_model,
          vision_model: settings?.vision_model,
          file_ids: currentAttached,
          use_rag: useRag,
          top_k: settings?.top_k || 4,
          temperature: settings?.temperature ?? 0.4,
        },
        {
          onUserMessage: (userMsg) => {
            setMessages((prev) => [...prev, userMsg]);
          },
          onSessionUpdated: ({ session_id, title }) => {
            setSessions((prev) =>
              prev.map((s) => (s.id === session_id ? { ...s, title } : s))
            );
          },
          onStatus: (status) => {
            if (status.model) setStreamingModel(status.model);
            setStreamingStatus(status.detail || '');
          },
          onSources: (srcs) => {
            setStreamingSources(srcs);
          },
          onNotice: (notice) => {
            pushToast(notice.message, notice.level === 'warning' ? 'warning' : 'success');
          },
          onThinking: (tok) => {
            setStreamingThinking((prev) => prev + tok);
          },
          onToken: (tok) => {
            setStreamingContent((prev) => prev + tok);
          },
          onDone: (assistantMsg) => {
            setMessages((prev) => [...prev, assistantMsg]);
            setIsStreaming(false);
            setStreamingStatus('');
            fetchSessions().then(setSessions).catch(() => {});
            refreshSystem();
          },
          onError: (errMsg) => {
            pushToast(errMsg, 'error');
            setIsStreaming(false);
            setStreamingStatus('');
          },
        },
        controller.signal
      );
    } catch (err) {
      if (err.name === 'AbortError') {
        pushToast('Response generation stopped.', 'warning');
      } else {
        pushToast(`Chat error: ${err.message}`, 'error');
      }
      setIsStreaming(false);
      setStreamingStatus('');
    } finally {
      abortControllerRef.current = null;
    }
  };

  const handleStopStreaming = () => {
    abortControllerRef.current?.abort();
  };

  const handleSaveSettings = async (updates) => {
    try {
      const updated = await updateSettings(updates);
      setSettings(updated);
      pushToast('Settings saved.', 'success');
    } catch (err) {
      pushToast(`Failed saving settings: ${err.message}`, 'error');
    }
  };

  const handleUnloadModels = async () => {
    try {
      const res = await unloadModels();
      pushToast(
        res.unloaded?.length
          ? `Unloaded from RAM: ${res.unloaded.join(', ')}`
          : 'No models currently loaded in RAM.',
        'success'
      );
      refreshSystem();
    } catch (err) {
      pushToast(`Unload failed: ${err.message}`, 'error');
    }
  };

  return (
    <div className="h-screen w-screen overflow-hidden flex bg-[var(--bg-app)] text-[var(--text-primary)]">
      <Sidebar
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={setActiveSessionId}
        onNewChat={handleNewChat}
        onRenameSession={handleRenameSession}
        onDeleteSession={handleDeleteSession}
        health={health}
        settings={settings}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
        onOpenSettings={() => {
          refreshSystem();
          setIsSettingsOpen(true);
        }}
        onUnloadModels={handleUnloadModels}
        isMobileOpen={isMobileSidebarOpen}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
      />

      <ChatArea
        activeSession={activeSession}
        messages={messages}
        files={files}
        filesMap={filesMap}
        attachedIds={attachedIds}
        onToggleAttach={handleToggleAttach}
        onUploadFiles={handleUploadFiles}
        isUploading={isUploading}
        isStreaming={isStreaming}
        streamingContent={streamingContent}
        streamingThinking={streamingThinking}
        streamingModel={streamingModel}
        streamingStatus={streamingStatus}
        streamingSources={streamingSources}
        useRag={useRag}
        onToggleRag={() => setUseRag((v) => !v)}
        onSendMessage={handleSendMessage}
        onStopStreaming={handleStopStreaming}
        onOpenMobileSidebar={() => setIsMobileSidebarOpen(true)}
        isFilesPanelOpen={isFilesPanelOpen}
        onToggleFilesPanel={() => setIsFilesPanelOpen((v) => !v)}
        onPreviewFile={handlePreviewFile}
        health={health}
        settings={settings}
      />

      <FileManagerPanel
        isOpen={isFilesPanelOpen}
        onClose={() => setIsFilesPanelOpen(false)}
        files={files}
        isUploading={isUploading}
        onUploadFiles={(list) => handleUploadFiles(list, true)}
        onDeleteFile={handleDeleteFile}
        onPreviewFile={handlePreviewFile}
        onAttachFile={handleToggleAttach}
        attachedIds={attachedIds}
      />

      <SettingsModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        models={models}
        settings={settings}
        onSave={handleSaveSettings}
        onUnloadModels={handleUnloadModels}
      />

      {/* File / OCR Preview Modal */}
      {previewModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/65 backdrop-blur-sm">
          <div className="w-full max-w-2xl rounded-3xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] shadow-2xl overflow-hidden animate-message-in">
            <div className="px-5 py-3.5 border-b border-[var(--border-subtle)] flex items-center justify-between bg-[var(--bg-elevated)]">
              <div>
                <h3 className="text-sm font-bold text-[var(--text-primary)]">
                  {previewModal.file.filename}
                </h3>
                <p className="text-[11px] text-[var(--text-muted)]">
                  {previewModal.file.file_kind.toUpperCase()} •{' '}
                  {previewModal.file.ocr_used ? 'Tesseract OCR Extracted' : 'Local Text Extraction'}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setPreviewModal(null)}
                className="p-1.5 rounded-lg hover:bg-[var(--bg-muted)] text-[var(--text-muted)] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-5 space-y-4 max-h-[75vh] overflow-y-auto">
              {previewModal.file.file_kind === 'image' && (
                <img
                  src={getImagePreviewUrl(previewModal.file.id)}
                  alt={previewModal.file.filename}
                  className="max-h-72 mx-auto rounded-2xl border border-[var(--border-subtle)] object-contain"
                />
              )}

              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                  Extracted Text / OCR Content
                </h4>
                <pre className="p-4 rounded-2xl bg-[var(--bg-elevated)] border border-[var(--border-subtle)] text-xs font-mono whitespace-pre-wrap text-[var(--text-primary)] max-h-80 overflow-y-auto">
                  {previewModal.text || '(No text detected)'}
                </pre>
              </div>
            </div>
          </div>
        </div>
      )}

      <StatusToast
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((t) => t.id !== id))}
      />
    </div>
  );
}
