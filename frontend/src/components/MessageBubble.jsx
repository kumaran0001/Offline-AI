import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  Bot,
  BrainCircuit,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  FileText,
  Image as ImageIcon,
  Sparkles,
  User,
} from 'lucide-react';
import { getImagePreviewUrl } from '../api/client';

function CodeBlock({ inline, className, children, ...props }) {
  const [copied, setCopied] = useState(false);
  const match = /language-(\w+)/.exec(className || '');
  const codeString = String(children).replace(/\n$/, '');

  if (inline) {
    return (
      <code
        className="px-1.5 py-0.5 rounded-md text-[0.86em] font-mono bg-indigo-500/15 text-indigo-400 border border-indigo-500/20"
        {...props}
      >
        {children}
      </code>
    );
  }

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(codeString);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard blocked fallback
    }
  };

  return (
    <div className="my-3 rounded-xl overflow-hidden border border-slate-700/60 bg-[#070b14] shadow-lg">
      <div className="flex items-center justify-between px-3.5 py-2 bg-slate-900/90 border-b border-slate-800 text-xs text-slate-300">
        <span className="font-mono uppercase tracking-wider text-[11px] text-cyan-400">
          {match ? match[1] : 'code'}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 px-2 py-1 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-200 transition-colors cursor-pointer"
        >
          {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>
      <pre className="p-3.5 overflow-x-auto text-[13px] leading-relaxed font-mono text-slate-100">
        <code className={className} {...props}>
          {children}
        </code>
      </pre>
    </div>
  );
}

export default function MessageBubble({
  message,
  filesMap,
  isStreaming = false,
  streamingThinking = '',
  onPreviewFile,
}) {
  const isUser = message.role === 'user';
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [thinkingOpen, setThinkingOpen] = useState(false);

  const attachedFiles = (message.attached_file_ids || [])
    .map((id) => filesMap[id])
    .filter(Boolean);

  const sources = message.sources || [];
  const hasThinking = Boolean(streamingThinking);

  if (isUser) {
    return (
      <div className="flex justify-end gap-3 animate-message-in">
        <div className="max-w-[82%] sm:max-w-[74%] flex flex-col items-end gap-2">
          {attachedFiles.length > 0 && (
            <div className="flex flex-wrap justify-end gap-2">
              {attachedFiles.map((file) =>
                file.file_kind === 'image' ? (
                  <button
                    key={file.id}
                    type="button"
                    onClick={() => onPreviewFile?.(file)}
                    className="group relative rounded-2xl overflow-hidden border border-indigo-400/40 shadow-md hover:scale-[1.02] transition-transform cursor-pointer"
                  >
                    <img
                      src={getImagePreviewUrl(file.id)}
                      alt={file.filename}
                      className="w-36 h-28 object-cover"
                    />
                    <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/80 to-transparent px-2 py-1 text-[11px] text-white truncate">
                      {file.filename}
                    </div>
                  </button>
                ) : (
                  <button
                    key={file.id}
                    type="button"
                    onClick={() => onPreviewFile?.(file)}
                    className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-medium bg-[var(--bg-surface)] border border-[var(--border-subtle)] text-[var(--text-primary)] hover:border-indigo-400/60 transition-colors shadow-sm cursor-pointer"
                  >
                    <FileText className="w-3.5 h-3.5 text-cyan-500" />
                    <span className="max-w-[180px] truncate">{file.filename}</span>
                  </button>
                )
              )}
            </div>
          )}

          <div className="user-bubble-gradient text-white rounded-3xl rounded-tr-md px-5 py-3.5 text-[15px] leading-relaxed whitespace-pre-wrap">
            {message.content}
          </div>
        </div>

        <div className="w-9 h-9 rounded-2xl gradient-brand flex items-center justify-center text-white shadow-md shrink-0 mt-0.5">
          <User className="w-4 h-4" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex justify-start gap-3 animate-message-in">
      <div className="w-9 h-9 rounded-2xl bg-gradient-to-br from-cyan-500 via-indigo-500 to-fuchsia-500 flex items-center justify-center text-white shadow-md shrink-0 mt-0.5">
        <Bot className="w-4 h-4" />
      </div>

      <div className="max-w-[86%] sm:max-w-[78%] flex flex-col gap-2">
        <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
          <span className="font-semibold text-[var(--text-secondary)]">NovaLocal</span>
          {message.model_used && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-indigo-500/12 text-indigo-400 border border-indigo-500/20 font-mono text-[11px]">
              <Sparkles className="w-3 h-3" />
              {message.model_used}
            </span>
          )}
        </div>

        {hasThinking && (
          <div className="rounded-2xl border border-violet-500/25 bg-violet-500/8 px-3.5 py-2 text-xs">
            <button
              type="button"
              onClick={() => setThinkingOpen((v) => !v)}
              className="flex items-center gap-2 font-medium text-violet-400 cursor-pointer"
            >
              <BrainCircuit className="w-3.5 h-3.5" />
              <span>Model Reasoning</span>
              {thinkingOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            </button>
            {thinkingOpen && (
              <p className="mt-2 whitespace-pre-wrap text-[var(--text-secondary)] leading-relaxed">
                {streamingThinking}
              </p>
            )}
          </div>
        )}

        <div className="rounded-3xl rounded-tl-md bg-[var(--bubble-assistant)] border border-[var(--border-subtle)] px-5 py-4 shadow-sm text-[15px] text-[var(--text-primary)]">
          <div className="markdown-body">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                code: CodeBlock,
              }}
            >
              {message.content || (isStreaming ? '' : '_No response text._')}
            </ReactMarkdown>
            {isStreaming && <span className="streaming-cursor" />}
          </div>
        </div>

        {sources.length > 0 && (
          <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3.5 py-2.5 text-xs">
            <button
              type="button"
              onClick={() => setSourcesOpen((v) => !v)}
              className="w-full flex items-center justify-between text-[var(--text-secondary)] hover:text-[var(--text-primary)] font-medium cursor-pointer"
            >
              <span className="inline-flex items-center gap-2">
                <FileText className="w-3.5 h-3.5 text-cyan-500" />
                <span>Sources & References ({sources.length})</span>
              </span>
              {sourcesOpen ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>

            {sourcesOpen && (
              <div className="mt-2.5 grid grid-cols-1 sm:grid-cols-2 gap-2">
                {sources.map((src, idx) => (
                  <div
                    key={`${src.file_id}-${idx}`}
                    className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2.5 flex flex-col gap-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--text-primary)] truncate">
                        {src.file_type === 'image' ? (
                          <ImageIcon className="w-3.5 h-3.5 text-fuchsia-500 shrink-0" />
                        ) : (
                          <FileText className="w-3.5 h-3.5 text-cyan-500 shrink-0" />
                        )}
                        <span className="truncate">{src.filename}</span>
                      </span>
                      <div className="flex items-center gap-1 shrink-0">
                        {src.page && (
                          <span className="px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-500 font-medium text-[10px]">
                            p.{src.page}
                          </span>
                        )}
                        {typeof src.score === 'number' && (
                          <span className="px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-400 font-mono text-[10px]">
                            {(src.score * 100).toFixed(0)}%
                          </span>
                        )}
                      </div>
                    </div>
                    {src.excerpt && (
                      <p className="text-[11px] text-[var(--text-muted)] line-clamp-2 leading-snug">
                        {src.excerpt}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
