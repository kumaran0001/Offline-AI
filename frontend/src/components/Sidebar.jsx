import { useState } from 'react';
import {
  Check,
  Cpu,
  Edit3,
  MessageSquare,
  Moon,
  Plus,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Trash2,
  X,
  Zap,
} from 'lucide-react';

export default function Sidebar({
  sessions,
  activeSessionId,
  onSelectSession,
  onNewChat,
  onRenameSession,
  onDeleteSession,
  health,
  settings,
  theme,
  onToggleTheme,
  onOpenSettings,
  onUnloadModels,
  isMobileOpen,
  onCloseMobile,
}) {
  const [query, setQuery] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [draftTitle, setDraftTitle] = useState('');

  const filtered = sessions.filter((s) =>
    s.title.toLowerCase().includes(query.trim().toLowerCase())
  );

  const startEdit = (e, session) => {
    e.stopPropagation();
    setEditingId(session.id);
    setDraftTitle(session.title);
  };

  const commitEdit = async (e, sessionId) => {
    e.stopPropagation();
    if (draftTitle.trim()) {
      await onRenameSession(sessionId, draftTitle.trim());
    }
    setEditingId(null);
  };

  const ollamaOnline = Boolean(health?.ollama_connected);
  const runningModels = health?.running_models || [];

  return (
    <>
      {isMobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-[290px] shrink-0 flex flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-sidebar)] transition-transform duration-200 ${
          isMobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        {/* Brand Header */}
        <div className="p-4 border-b border-[var(--border-subtle)]">
          <div className="flex items-center justify-between mb-3.5">
            <div className="flex items-center gap-2.5">
              <div className="w-10 h-10 rounded-2xl gradient-brand flex items-center justify-center text-white shadow-lg">
                <Sparkles className="w-5 h-5" />
              </div>
              <div>
                <h1 className="font-bold text-base tracking-tight text-[var(--text-primary)] leading-none">
                  NovaLocal AI
                </h1>
                <span className="inline-flex items-center gap-1 mt-1 text-[11px] font-medium text-emerald-500">
                  <ShieldCheck className="w-3 h-3" />
                  100% Offline • Local
                </span>
              </div>
            </div>
            <button
              type="button"
              onClick={onCloseMobile}
              className="lg:hidden p-1.5 rounded-lg hover:bg-[var(--bg-muted)] text-[var(--text-muted)]"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <button
            type="button"
            onClick={() => {
              onNewChat();
              onCloseMobile?.();
            }}
            className="w-full gradient-brand glow-button text-white font-semibold text-sm py-2.5 px-4 rounded-2xl flex items-center justify-center gap-2 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>New Chat</span>
          </button>

          {/* Search Sessions */}
          <div className="mt-3 relative">
            <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search conversations..."
              className="w-full pl-8 pr-3 py-2 text-xs rounded-xl bg-[var(--bg-elevated)] border border-[var(--border-subtle)] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none focus:border-indigo-500/60"
            />
          </div>
        </div>

        {/* Sessions List */}
        <div className="flex-1 overflow-y-auto px-3 py-3 space-y-1">
          <div className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
            Conversations ({filtered.length})
          </div>

          {filtered.length === 0 ? (
            <div className="px-3 py-6 text-center text-xs text-[var(--text-muted)]">
              {query ? 'No matching chats.' : 'Start a new conversation above.'}
            </div>
          ) : (
            filtered.map((session) => {
              const isActive = session.id === activeSessionId;
              const isEditing = editingId === session.id;

              return (
                <div
                  key={session.id}
                  onClick={() => {
                    if (!isEditing) {
                      onSelectSession(session.id);
                      onCloseMobile?.();
                    }
                  }}
                  className={`group flex items-center gap-2.5 px-3 py-2.5 rounded-2xl cursor-pointer transition-all ${
                    isActive
                      ? 'bg-gradient-to-r from-indigo-500/18 via-violet-500/12 to-cyan-500/10 border border-[var(--border-accent)] shadow-xs'
                      : 'hover:bg-[var(--bg-elevated)] border border-transparent'
                  }`}
                >
                  <MessageSquare
                    className={`w-4 h-4 shrink-0 ${
                      isActive ? 'text-indigo-400' : 'text-[var(--text-muted)]'
                    }`}
                  />

                  <div className="flex-1 min-w-0">
                    {isEditing ? (
                      <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                        <input
                          type="text"
                          value={draftTitle}
                          onChange={(e) => setDraftTitle(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') commitEdit(e, session.id);
                            if (e.key === 'Escape') setEditingId(null);
                          }}
                          autoFocus
                          className="w-full px-2 py-0.5 text-xs rounded bg-[var(--bg-surface)] border border-indigo-500 text-[var(--text-primary)] focus:outline-none"
                        />
                        <button
                          type="button"
                          onClick={(e) => commitEdit(e, session.id)}
                          className="p-1 text-emerald-500 hover:text-emerald-400"
                        >
                          <Check className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ) : (
                      <>
                        <p className="text-sm font-medium truncate text-[var(--text-primary)]">
                          {session.title}
                        </p>
                        <p className="text-[11px] text-[var(--text-muted)] flex items-center gap-2">
                          <span>{session.message_count} msgs</span>
                          {session.file_count > 0 && (
                            <span className="text-cyan-500">• {session.file_count} files</span>
                          )}
                        </p>
                      </>
                    )}
                  </div>

                  {!isEditing && (
                    <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button
                        type="button"
                        onClick={(e) => startEdit(e, session)}
                        className="p-1 rounded-lg hover:bg-[var(--bg-muted)] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                        title="Rename chat"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onDeleteSession(session.id);
                        }}
                        className="p-1 rounded-lg hover:bg-rose-500/15 text-[var(--text-muted)] hover:text-rose-500"
                        title="Delete chat"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* Bottom Status & Controls */}
        <div className="p-3.5 border-t border-[var(--border-subtle)] space-y-2.5 bg-[var(--bg-elevated)]/60">
          <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 space-y-2">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                <span
                  className={`w-2 h-2 rounded-full ${
                    ollamaOnline ? 'bg-emerald-500 shadow-[0_0_8px_#10b981]' : 'bg-rose-500'
                  }`}
                />
                {ollamaOnline ? 'Ollama Ready' : 'Ollama Offline'}
              </span>
              {runningModels.length > 0 && (
                <button
                  type="button"
                  onClick={onUnloadModels}
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-500/15 text-amber-500 hover:bg-amber-500/25 transition-colors cursor-pointer"
                  title="Unload model from RAM"
                >
                  <Zap className="w-3 h-3" />
                  Free RAM
                </button>
              )}
            </div>

            <div className="flex items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
              <Cpu className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
              <span className="truncate font-mono">
                {settings?.chat_model || 'qwen2.5:3b'}
              </span>
            </div>

            {runningModels.length > 0 && (
              <div className="text-[10px] text-emerald-500 font-mono truncate">
                In RAM: {runningModels.join(', ')}
              </div>
            )}
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onToggleTheme}
              className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] hover:border-indigo-400/50 text-xs font-medium text-[var(--text-secondary)] transition-colors cursor-pointer"
            >
              {theme === 'dark' ? (
                <>
                  <Sun className="w-3.5 h-3.5 text-amber-400" />
                  <span>Light</span>
                </>
              ) : (
                <>
                  <Moon className="w-3.5 h-3.5 text-indigo-500" />
                  <span>Dark</span>
                </>
              )}
            </button>

            <button
              type="button"
              onClick={onOpenSettings}
              className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] hover:border-indigo-400/50 text-xs font-medium text-[var(--text-secondary)] transition-colors cursor-pointer"
            >
              <Settings className="w-3.5 h-3.5 text-cyan-500" />
              <span>Models & RAM</span>
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
