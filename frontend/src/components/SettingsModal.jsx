import { useState } from 'react';
import {
  AlertCircle,
  Cpu,
  Eye,
  HardDrive,
  Layers,
  Sliders,
  X,
  Zap,
} from 'lucide-react';

function SettingsFormBody({ models, settings, onSave, onUnloadModels, onClose }) {
  const [form, setForm] = useState(() => ({
    chat_model: settings?.chat_model || 'qwen2.5:3b',
    vision_model: settings?.vision_model || 'qwen3-vl:2b-instruct',
    embed_model: settings?.embed_model || 'nomic-embed-text:latest',
    single_model_mode: Boolean(settings?.single_model_mode ?? true),
    num_ctx: Number(settings?.num_ctx || 4096),
    top_k: Number(settings?.top_k || 4),
    temperature: Number(settings?.temperature ?? 0.4),
  }));
  const [saving, setSaving] = useState(false);

  const chatModels = models.filter((m) => !m.is_embedding);
  const visionModels = models.filter((m) => m.supports_vision);
  const embedModels = models.filter((m) => m.is_embedding);

  const selectedVisionModelObj = models.find((m) => m.name === form.vision_model);
  const visionVerified = Boolean(selectedVisionModelObj?.supports_vision);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await onSave(form);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
      <div className="w-full max-w-2xl rounded-3xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] shadow-2xl overflow-hidden animate-message-in">
        <div className="px-6 py-4 border-b border-[var(--border-subtle)] flex items-center justify-between bg-[var(--bg-elevated)]">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl gradient-brand text-white flex items-center justify-center">
              <Sliders className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-[var(--text-primary)]">
                Local Models & RAM Optimization
              </h2>
              <p className="text-xs text-[var(--text-muted)]">
                Configured for 100% offline CPU execution on 8 GB RAM laptops
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-xl hover:bg-[var(--bg-muted)] text-[var(--text-muted)] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-5 max-h-[80vh] overflow-y-auto">
          {/* Model Selection */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-[var(--text-secondary)] mb-1.5">
                General & RAG Chat Model
              </label>
              <select
                value={form.chat_model}
                onChange={(e) => setForm({ ...form, chat_model: e.target.value })}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2.5 text-sm text-[var(--text-primary)] focus:outline-none focus:border-indigo-500"
              >
                {chatModels.map((m) => (
                  <option key={m.name} value={m.name}>
                    {m.name} ({m.parameter_size || '?'} • {m.size_gb} GB)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--text-secondary)] mb-1.5 flex items-center justify-between">
                <span>Vision-Language Model</span>
                {visionVerified ? (
                  <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-500">
                    <Eye className="w-3 h-3" /> Vision Verified
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-500">
                    <AlertCircle className="w-3 h-3" /> OCR Only
                  </span>
                )}
              </label>
              <select
                value={form.vision_model}
                onChange={(e) => setForm({ ...form, vision_model: e.target.value })}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2.5 text-sm text-[var(--text-primary)] focus:outline-none focus:border-indigo-500"
              >
                {(visionModels.length ? visionModels : chatModels).map((m) => (
                  <option key={m.name} value={m.name}>
                    {m.name} ({m.parameter_size || '?'} • {m.size_gb} GB)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--text-secondary)] mb-1.5">
                Local Embedding Model (FAISS)
              </label>
              <select
                value={form.embed_model}
                onChange={(e) => setForm({ ...form, embed_model: e.target.value })}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2.5 text-sm text-[var(--text-primary)] focus:outline-none focus:border-indigo-500"
              >
                {embedModels.map((m) => (
                  <option key={m.name} value={m.name}>
                    {m.name} ({m.size_gb} GB)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--text-secondary)] mb-1.5">
                Context Window (num_ctx)
              </label>
              <select
                value={form.num_ctx}
                onChange={(e) => setForm({ ...form, num_ctx: Number(e.target.value) })}
                className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2.5 text-sm text-[var(--text-primary)] focus:outline-none focus:border-indigo-500"
              >
                <option value={2048}>2048 tokens (Lowest RAM)</option>
                <option value={4096}>4096 tokens (Recommended 8 GB RAM)</option>
                <option value={8192}>8192 tokens (Higher RAM usage)</option>
              </select>
            </div>
          </div>

          {/* RAM Optimization Toggle */}
          <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-4 flex items-center justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="w-9 h-9 rounded-xl bg-amber-500/15 text-amber-500 flex items-center justify-center shrink-0">
                <Zap className="w-4 h-4" />
              </div>
              <div>
                <p className="text-sm font-semibold text-[var(--text-primary)]">
                  Single-Model RAM Saver
                </p>
                <p className="text-xs text-[var(--text-muted)]">
                  Automatically unloads the previous model before loading embeddings, chat, or vision to prevent 8 GB RAM exhaustion.
                </p>
              </div>
            </div>
            <input
              type="checkbox"
              checked={form.single_model_mode}
              onChange={(e) => setForm({ ...form, single_model_mode: e.target.checked })}
              className="w-5 h-5 accent-indigo-500 cursor-pointer"
            />
          </div>

          {/* RAG & Sampling Sliders */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-4">
              <div className="flex items-center justify-between text-xs font-semibold mb-2">
                <span className="flex items-center gap-1.5 text-[var(--text-secondary)]">
                  <Layers className="w-3.5 h-3.5 text-cyan-500" />
                  RAG Retrieved Chunks (Top-K)
                </span>
                <span className="font-mono text-indigo-400">{form.top_k}</span>
              </div>
              <input
                type="range"
                min={3}
                max={5}
                step={1}
                value={form.top_k}
                onChange={(e) => setForm({ ...form, top_k: Number(e.target.value) })}
                className="w-full accent-indigo-500"
              />
            </div>

            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-4">
              <div className="flex items-center justify-between text-xs font-semibold mb-2">
                <span className="flex items-center gap-1.5 text-[var(--text-secondary)]">
                  <Cpu className="w-3.5 h-3.5 text-fuchsia-500" />
                  Temperature
                </span>
                <span className="font-mono text-indigo-400">{form.temperature.toFixed(1)}</span>
              </div>
              <input
                type="range"
                min={0}
                max={1.2}
                step={0.1}
                value={form.temperature}
                onChange={(e) => setForm({ ...form, temperature: Number(e.target.value) })}
                className="w-full accent-indigo-500"
              />
            </div>
          </div>

          {/* Installed Models Inventory */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
              Installed Local Ollama Models ({models.length})
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {models.map((m) => (
                <div
                  key={m.name}
                  className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2 flex items-center justify-between text-xs"
                >
                  <div className="min-w-0">
                    <p className="font-mono font-semibold text-[var(--text-primary)] truncate">
                      {m.name}
                    </p>
                    <p className="text-[11px] text-[var(--text-muted)]">
                      {m.parameter_size || '—'} • {m.quantization || 'GGUF'} • {m.size_gb} GB
                    </p>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    {m.supports_vision && (
                      <span className="px-1.5 py-0.5 rounded bg-fuchsia-500/15 text-fuchsia-400 text-[10px] font-semibold">
                        Vision
                      </span>
                    )}
                    {m.is_embedding && (
                      <span className="px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-400 text-[10px] font-semibold">
                        Embed
                      </span>
                    )}
                    {m.is_loaded && (
                      <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-400 text-[10px] font-semibold">
                        RAM
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-[var(--border-subtle)]">
            <button
              type="button"
              onClick={onUnloadModels}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-amber-500/30 bg-amber-500/10 text-amber-500 hover:bg-amber-500/20 text-xs font-semibold cursor-pointer"
            >
              <HardDrive className="w-3.5 h-3.5" />
              Unload Active RAM Models
            </button>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 rounded-xl border border-[var(--border-subtle)] text-xs font-semibold text-[var(--text-secondary)] hover:bg-[var(--bg-muted)] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="px-5 py-2 rounded-xl gradient-brand glow-button text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
              >
                {saving ? 'Saving...' : 'Save Configuration'}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}

export default function SettingsModal(props) {
  if (!props.isOpen) return null;
  return (
    <SettingsFormBody
      key={`${props.settings?.chat_model}-${props.settings?.vision_model}-${props.isOpen}`}
      {...props}
    />
  );
}
