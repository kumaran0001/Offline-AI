import { useRef } from 'react';
import {
  Database,
  Eye,
  FileSpreadsheet,
  FileText,
  Image as ImageIcon,
  Plus,
  ScanText,
  Trash2,
  X,
} from 'lucide-react';
import { getImagePreviewUrl } from '../api/client';

function formatBytes(bytes) {
  if (!bytes) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function FileManagerPanel({
  isOpen,
  onClose,
  files,
  isUploading,
  onUploadFiles,
  onDeleteFile,
  onPreviewFile,
  onAttachFile,
  attachedIds,
}) {
  const inputRef = useRef(null);

  if (!isOpen) return null;

  const docs = files.filter((f) => f.file_kind === 'document');
  const images = files.filter((f) => f.file_kind === 'image');

  return (
    <aside className="w-full sm:w-[330px] shrink-0 border-l border-[var(--border-subtle)] bg-[var(--bg-sidebar)] flex flex-col h-full z-20">
      <div className="p-4 border-b border-[var(--border-subtle)] flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-xl bg-cyan-500/15 text-cyan-500 flex items-center justify-center">
            <Database className="w-4 h-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-[var(--text-primary)]">Knowledge & Media</h2>
            <p className="text-[11px] text-[var(--text-muted)]">
              {docs.length} docs • {images.length} images
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1.5 rounded-lg hover:bg-[var(--bg-muted)] text-[var(--text-muted)] cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="p-3 border-b border-[var(--border-subtle)]">
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.txt,.md,.pptx,.xlsx,.csv,.json,.rtf,.jpg,.jpeg,.png,.webp"
          className="hidden"
          onChange={(e) => {
            if (e.target.files?.length) {
              onUploadFiles(Array.from(e.target.files));
              e.target.value = '';
            }
          }}
        />
        <button
          type="button"
          disabled={isUploading}
          onClick={() => inputRef.current?.click()}
          className="w-full py-2.5 px-3 rounded-xl border border-dashed border-indigo-400/50 bg-indigo-500/8 hover:bg-indigo-500/14 text-xs font-semibold text-indigo-400 flex items-center justify-center gap-2 transition-colors cursor-pointer disabled:opacity-50"
        >
          <Plus className="w-4 h-4" />
          <span>{isUploading ? 'Indexing & Extracting...' : 'Upload Documents or Images'}</span>
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-2.5">
        {files.length === 0 ? (
          <div className="text-center py-10 px-4">
            <p className="text-xs font-medium text-[var(--text-secondary)]">No files indexed yet</p>
            <p className="text-[11px] text-[var(--text-muted)] mt-1 leading-relaxed">
              Upload PDF, DOCX, PPTX, XLSX, CSV, JSON, RTF, TXT, MD or JPG/PNG/WEBP images to chat with them offline.
            </p>
          </div>
        ) : (
          files.map((file) => {
            const isAttached = attachedIds.includes(file.id);
            const isSheet = ['.xlsx', '.csv'].includes(file.extension);

            return (
              <div
                key={file.id}
                className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 flex flex-col gap-2 hover:border-indigo-400/40 transition-colors"
              >
                <div className="flex items-start gap-2.5">
                  {file.file_kind === 'image' ? (
                    <img
                      src={getImagePreviewUrl(file.id)}
                      alt={file.filename}
                      className="w-11 h-11 rounded-xl object-cover border border-[var(--border-subtle)] shrink-0"
                    />
                  ) : (
                    <div
                      className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                        isSheet
                          ? 'bg-emerald-500/15 text-emerald-500'
                          : 'bg-indigo-500/15 text-indigo-400'
                      }`}
                    >
                      {isSheet ? (
                        <FileSpreadsheet className="w-5 h-5" />
                      ) : (
                        <FileText className="w-5 h-5" />
                      )}
                    </div>
                  )}

                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-semibold text-[var(--text-primary)] truncate">
                      {file.filename}
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5 mt-1 text-[10px] text-[var(--text-muted)]">
                      <span className="uppercase font-mono px-1.5 py-0.5 rounded bg-[var(--bg-muted)]">
                        {file.extension.replace('.', '')}
                      </span>
                      <span>{formatBytes(file.size_bytes)}</span>
                      {file.file_kind === 'document' && (
                        <span className="text-cyan-500 font-medium">
                          {file.chunk_count} chunks
                        </span>
                      )}
                      {file.file_kind === 'image' && file.width && (
                        <span className="inline-flex items-center gap-0.5 text-fuchsia-400">
                          <ImageIcon className="w-3 h-3" />
                          {file.width}×{file.height}
                        </span>
                      )}
                      {file.ocr_used && (
                        <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-500 font-medium">
                          <ScanText className="w-3 h-3" />
                          OCR
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-1.5 pt-1 border-t border-[var(--border-subtle)]">
                  <button
                    type="button"
                    onClick={() => onAttachFile(file.id)}
                    className={`flex-1 py-1 px-2 rounded-lg text-[11px] font-medium transition-colors cursor-pointer ${
                      isAttached
                        ? 'bg-indigo-500 text-white'
                        : 'bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                    }`}
                  >
                    {isAttached ? 'Attached to Prompt' : 'Attach to Prompt'}
                  </button>

                  <button
                    type="button"
                    onClick={() => onPreviewFile(file)}
                    className="p-1.5 rounded-lg bg-[var(--bg-elevated)] hover:bg-[var(--bg-muted)] text-[var(--text-secondary)] cursor-pointer"
                    title="Preview extracted text / image"
                  >
                    <Eye className="w-3.5 h-3.5" />
                  </button>

                  <button
                    type="button"
                    onClick={() => onDeleteFile(file.id)}
                    className="p-1.5 rounded-lg bg-[var(--bg-elevated)] hover:bg-rose-500/15 text-[var(--text-muted)] hover:text-rose-500 cursor-pointer"
                    title="Delete file & FAISS vectors"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
