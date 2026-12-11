import { useEffect, useRef, useState } from 'react';
import {
  Bot,
  Database,
  FileText,
  Image as ImageIcon,
  Layers,
  Menu,
  Paperclip,
  ScanText,
  Send,
  Sparkles,
  Square,
  UploadCloud,
  X,
} from 'lucide-react';
import { getImagePreviewUrl } from '../api/client';
import MessageBubble from './MessageBubble';

const STARTER_CARDS = [
  {
    title: 'General Local Chat',
    desc: 'Ask coding, writing, or reasoning questions 100% offline.',
    prompt: 'Explain how Retrieval-Augmented Generation (RAG) works in simple terms with a Python example.',
    accent: 'from-indigo-500/20 to-blue-500/10 border-indigo-500/30 text-indigo-400',
    icon: Sparkles,
  },
  {
    title: 'Document Q&A (RAG)',
    desc: 'Upload PDF, DOCX, PPTX, XLSX, CSV, JSON, RTF or TXT/MD.',
    prompt: 'Summarize the key points from my uploaded documents with exact filenames and page references.',
    accent: 'from-cyan-500/20 to-teal-500/10 border-cyan-500/30 text-cyan-400',
    icon: FileText,
  },
  {
    title: 'Image OCR & Vision',
    desc: 'Drop screenshots, charts, diagrams, or photos for Tesseract + VLM.',
    prompt: 'Analyze the attached image, transcribe any visible text, and explain what it shows.',
    accent: 'from-fuchsia-500/20 to-purple-500/10 border-fuchsia-500/30 text-fuchsia-400',
    icon: ImageIcon,
  },
  {
    title: 'Multimodal Synthesis',
    desc: 'Combine documents and images together in one unified answer.',
    prompt: 'Compare the data shown in the attached image against the uploaded documents and highlight differences.',
    accent: 'from-emerald-500/20 to-cyan-500/10 border-emerald-500/30 text-emerald-400',
    icon: Layers,
  },
];

export default function ChatArea({
  activeSession,
  messages,
  files,
  filesMap,
  attachedIds,
  onToggleAttach,
  onUploadFiles,
  isUploading,
  isStreaming,
  streamingContent,
  streamingThinking,
  streamingModel,
  streamingStatus,
  streamingSources,
  useRag,
  onToggleRag,
  onSendMessage,
  onStopStreaming,
  onOpenMobileSidebar,
  isFilesPanelOpen,
  onToggleFilesPanel,
  onPreviewFile,
  health,
  settings,
}) {
  const [input, setInput] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef(null);
  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingContent, isStreaming]);

  const handleDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (e.dataTransfer?.files?.length) {
      await onUploadFiles(Array.from(e.dataTransfer.files), true);
    }
  };

  const handleSubmit = (e) => {
    e?.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isStreaming) return;
    onSendMessage(trimmed);
    setInput('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const attachedFiles = attachedIds.map((id) => filesMap[id]).filter(Boolean);

  return (
    <main
      className="flex-1 flex flex-col min-w-0 h-full relative app-ambient-bg"
      onDragOver={(e) => {
        e.preventDefault();
        setIsDragging(true);
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) {
          setIsDragging(false);
        }
      }}
      onDrop={handleDrop}
    >
      {/* Drag & Drop Overlay */}
      {isDragging && (
        <div className="absolute inset-0 z-40 bg-indigo-950/75 backdrop-blur-md border-2 border-dashed border-cyan-400 m-3 rounded-3xl flex flex-col items-center justify-center text-white pointer-events-none animate-message-in">
          <div className="w-16 h-16 rounded-3xl gradient-brand flex items-center justify-center mb-4 shadow-2xl">
            <UploadCloud className="w-8 h-8" />
          </div>
          <p className="text-xl font-bold">Drop Documents or Images Here</p>
          <p className="text-sm text-cyan-200 mt-1">
            PDF, DOCX, PPTX, XLSX, CSV, JSON, RTF, TXT, MD, JPG, PNG, WEBP
          </p>
        </div>
      )}

      {/* Top Navigation Bar */}
      <header className="h-16 px-4 sm:px-6 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/80 backdrop-blur-md flex items-center justify-between gap-3 shrink-0">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onOpenMobileSidebar}
            className="lg:hidden p-2 rounded-xl hover:bg-[var(--bg-muted)] text-[var(--text-secondary)]"
          >
            <Menu className="w-5 h-5" />
          </button>
          <div className="min-w-0">
            <h2 className="text-sm sm:text-base font-bold text-[var(--text-primary)] truncate">
              {activeSession?.title || 'New Chat'}
            </h2>
            <div className="flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
              <span className="font-mono">{settings?.chat_model || 'qwen2.5:3b'}</span>
              <span>•</span>
              <span className="font-mono text-fuchsia-400">
                Vision: {settings?.vision_model || 'qwen3-vl:2b-instruct'}
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onToggleRag}
            className={`hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
              useRag
                ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-500'
                : 'bg-[var(--bg-elevated)] border-[var(--border-subtle)] text-[var(--text-muted)]'
            }`}
            title="Toggle FAISS Document Retrieval"
          >
            <Database className="w-3.5 h-3.5" />
            <span>RAG {useRag ? 'ON' : 'OFF'}</span>
          </button>

          <button
            type="button"
            onClick={onToggleFilesPanel}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
              isFilesPanelOpen
                ? 'bg-indigo-500 text-white border-indigo-500'
                : 'bg-[var(--bg-elevated)] border-[var(--border-subtle)] text-[var(--text-secondary)] hover:border-indigo-400/50'
            }`}
          >
            <Paperclip className="w-3.5 h-3.5" />
            <span>Files ({files.length})</span>
          </button>
        </div>
      </header>

      {/* Message Feed or Welcome Screen */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-6">
        <div className="max-w-4xl mx-auto space-y-6">
          {messages.length === 0 && !isStreaming ? (
            <div className="py-6 sm:py-10 flex flex-col items-center text-center animate-message-in">
              <div className="w-16 h-16 rounded-3xl gradient-brand flex items-center justify-center text-white shadow-2xl mb-5">
                <Bot className="w-8 h-8" />
              </div>
              <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
                Your <span className="gradient-brand-text">100% Offline</span> Multimodal AI
              </h2>
              <p className="mt-2.5 max-w-xl text-sm text-[var(--text-secondary)] leading-relaxed">
                Chat locally with Ollama, search multi-format documents via FAISS vector RAG, and analyze screenshots or photos with Tesseract OCR + local Vision AI.
              </p>

              {/* System Readiness Pills */}
              <div className="mt-5 flex flex-wrap items-center justify-center gap-2 text-xs">
                <span
                  className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border ${
                    health?.ollama_connected
                      ? 'bg-emerald-500/12 border-emerald-500/30 text-emerald-500'
                      : 'bg-rose-500/12 border-rose-500/30 text-rose-500'
                  }`}
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  Ollama: {health?.ollama_connected ? 'Connected' : 'Disconnected'}
                </span>
                <span
                  className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border ${
                    health?.tesseract_available
                      ? 'bg-amber-500/12 border-amber-500/30 text-amber-500'
                      : 'bg-slate-500/12 border-slate-500/30 text-slate-400'
                  }`}
                >
                  <ScanText className="w-3.5 h-3.5" />
                  Tesseract OCR: {health?.tesseract_available ? 'Ready' : 'Missing'}
                </span>
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border bg-cyan-500/12 border-cyan-500/30 text-cyan-500">
                  <Database className="w-3.5 h-3.5" />
                  FAISS Vectors: {health?.faiss_vectors ?? 0}
                </span>
              </div>

              {/* Starter Cards */}
              <div className="mt-8 grid grid-cols-1 sm:grid-cols-2 gap-3.5 w-full text-left">
                {STARTER_CARDS.map((card) => {
                  const Icon = card.icon;
                  return (
                    <button
                      key={card.title}
                      type="button"
                      onClick={() => {
                        setInput(card.prompt);
                        textareaRef.current?.focus();
                      }}
                      className={`group rounded-2xl border bg-gradient-to-br p-4 transition-all hover:-translate-y-0.5 hover:shadow-lg cursor-pointer ${card.accent}`}
                    >
                      <div className="flex items-center gap-2.5 font-bold text-sm text-[var(--text-primary)]">
                        <Icon className="w-4 h-4 shrink-0" />
                        <span>{card.title}</span>
                      </div>
                      <p className="mt-1.5 text-xs text-[var(--text-secondary)] leading-relaxed">
                        {card.desc}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>
          ) : (
            <>
              {messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  filesMap={filesMap}
                  onPreviewFile={onPreviewFile}
                />
              ))}

              {isStreaming && (
                <MessageBubble
                  message={{
                    id: 'streaming-live',
                    role: 'assistant',
                    content: streamingContent,
                    model_used: streamingModel,
                    sources: streamingSources,
                  }}
                  filesMap={filesMap}
                  isStreaming
                  streamingThinking={streamingThinking}
                  onPreviewFile={onPreviewFile}
                />
              )}
            </>
          )}
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Composer Area */}
      <div className="px-4 sm:px-6 pb-5 pt-2 shrink-0">
        <div className="max-w-4xl mx-auto">
          {isStreaming && streamingStatus && (
            <div className="mb-2 flex items-center gap-2 text-xs text-cyan-500 font-medium px-2">
              <span className="w-2 h-2 rounded-full bg-cyan-500 animate-ping" />
              <span>{streamingStatus}</span>
            </div>
          )}

          {/* Attached Files Strip */}
          {attachedFiles.length > 0 && (
            <div className="mb-2.5 flex flex-wrap gap-2 px-1">
              {attachedFiles.map((file) => (
                <div
                  key={file.id}
                  className="inline-flex items-center gap-2 pl-2 pr-1.5 py-1 rounded-xl border border-indigo-400/40 bg-[var(--bg-surface)] shadow-xs text-xs"
                >
                  {file.file_kind === 'image' ? (
                    <img
                      src={getImagePreviewUrl(file.id)}
                      alt={file.filename}
                      className="w-6 h-6 rounded-lg object-cover"
                    />
                  ) : (
                    <FileText className="w-4 h-4 text-cyan-500" />
                  )}
                  <span className="max-w-[160px] truncate font-medium text-[var(--text-primary)]">
                    {file.filename}
                  </span>
                  <button
                    type="button"
                    onClick={() => onToggleAttach(file.id)}
                    className="p-0.5 rounded-md hover:bg-rose-500/15 text-[var(--text-muted)] hover:text-rose-500 cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="rounded-3xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] shadow-xl focus-within:border-indigo-500/60 transition-colors p-2.5 flex items-end gap-2"
          >
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.docx,.txt,.md,.pptx,.xlsx,.csv,.json,.rtf,.jpg,.jpeg,.png,.webp"
              className="hidden"
              onChange={(e) => {
                if (e.target.files?.length) {
                  onUploadFiles(Array.from(e.target.files), true);
                  e.target.value = '';
                }
              }}
            />

            <button
              type="button"
              disabled={isUploading || isStreaming}
              onClick={() => fileInputRef.current?.click()}
              className="p-3 rounded-2xl bg-[var(--bg-elevated)] hover:bg-[var(--bg-muted)] text-[var(--text-secondary)] hover:text-indigo-400 transition-colors shrink-0 cursor-pointer disabled:opacity-50"
              title="Upload documents or images"
            >
              <Paperclip className="w-5 h-5" />
            </button>

            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(e) => {
                setInput(e.target.value);
                e.target.style.height = 'auto';
                e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
              }}
              onKeyDown={handleKeyDown}
              placeholder={
                isUploading
                  ? 'Processing & indexing uploaded files...'
                  : 'Ask anything, or drop PDFs, spreadsheets, and images here...'
              }
              className="flex-1 resize-none bg-transparent py-2.5 px-1 text-[15px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none max-h-40"
            />

            {isStreaming ? (
              <button
                type="button"
                onClick={onStopStreaming}
                className="p-3 rounded-2xl bg-rose-500 hover:bg-rose-600 text-white shadow-md transition-colors shrink-0 cursor-pointer"
                title="Stop generating"
              >
                <Square className="w-5 h-5 fill-current" />
              </button>
            ) : (
              <button
                type="submit"
                disabled={!input.trim() || isUploading}
                className="p-3 rounded-2xl gradient-brand glow-button text-white shrink-0 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                title="Send message"
              >
                <Send className="w-5 h-5" />
              </button>
            )}
          </form>

          <p className="mt-2 text-center text-[11px] text-[var(--text-muted)]">
            All prompts, documents, OCR, FAISS vectors & images stay 100% locally on your Windows PC.
          </p>
        </div>
      </div>
    </main>
  );
}
